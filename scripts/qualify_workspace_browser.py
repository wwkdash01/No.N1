"""Browser checks for spaces, documents and work citations against an isolated SDK fixture."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sys

from dios_sdk import WorkloadError
from fastapi.staticfiles import StaticFiles
import uvicorn

from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'applications/workforce-registry/tests'))
from test_work_api import Runtime, WorkApiTests


class Library(Runtime):
    def __init__(self,root):
        super().__init__()
        self.root = root
        self.files = {('document',1):'示例资料中的校验规则'.encode()}
        self.receipts = {}
        self.item = dict(source_id='source',source_revision=1,object_ref=dict(kind='file',id='document',version=1),
                         descriptor=dict(digest='sample'),provenance=dict(locator='line 1'),text='校验规则要求复核摘要')
        self.blob = '核对摘要，依据 source v1。'.encode()

    def allowed(self):
        if (self.root/'denied').exists():
            raise WorkloadError('OBJECT_ACCESS_DENIED')

    async def object_version(self,kind,id,version):
        self.allowed()
        data = self.files[id,version]
        return dict(ref=dict(kind=kind,id=id,version=version),descriptor=dict(size=len(data),
                    digest='sha256:'+hashlib.sha256(data).hexdigest(),media_type='text/plain'))

    async def publish_file(self,data,**opts):
        key = opts['idempotency_key']
        if key not in self.receipts:
            id = opts.get('object_id','upload')
            version = opts.get('expected_version',0)+1
            assert (id,version) not in self.files
            self.files[id,version] = data
            self.receipts[key] = await self.object_version('file',id,version)
        return self.receipts[key]

    async def download_object(self,kind,id,version):
        self.allowed()
        if (kind,id,version)==('artifact','receipt',1):
            hit = await self.search_knowledge('校验')
            return json.dumps(dict(content=[dict(type='text',text=json.dumps(hit))])).encode()
        return self.files[id,version]

    async def knowledge_source(self,id):
        self.allowed()
        return dict(revision=1,object_ref=self.item['object_ref'])

    async def knowledge_capabilities(self):
        return dict(contract='dios.knowledge/v1')

    async def search_knowledge(self,query,limit=20):
        self.allowed()
        return dict(contract='dios.knowledge/v1',items=[self.item])

    async def tools(self,run):
        return dict(items=[await self.tool(run,'search-1')],at_limit=False)

    async def tool(self,run,id):
        return dict(id=id,run_id=run,attempt_id='attempt-1',session_id='session-1',state='succeeded',
                    permission=dict(action='knowledge.search'),result_object_ref=dict(kind='artifact',id='receipt',version=1))


async def qualify(args,sock):
    fixture = WorkApiTests()
    await fixture.asyncSetUp()
    try:
        runtime = fixture.runtime = Library(fixture.path)
        for operator in fixture.config['operators']:
            Path(operator['token_file']).write_text(secrets.token_hex(32))
        row = await fixture.running()
        runtime.state = 'succeeded'
        row = await fixture.action(row,'refresh')
        base = f'http://127.0.0.1:{sock.getsockname()[1]}'
        app = create_app(dict(fixture.config,allowed_origins=[base]),client_factory=lambda _:runtime)
        app.mount('/',StaticFiles(directory=args.dist,html=True))
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError('Test server unavailable')
                await asyncio.sleep(.05)
            process=await asyncio.create_subprocess_exec('node',str(ROOT/'frontend/tests/workspace.browser.mjs'),
                env=dict(os.environ,NON1_BASE_URL=base,NON1_PRIVATE=str(fixture.path),NON1_OUTPUT=str(args.output),
                         NON1_WORK_ID=row['id'],NON1_DEPARTMENT=fixture.dep))
            if await process.wait():
                raise RuntimeError('Browser check failed')
        finally:
            server.should_exit=True
            await task
        assert len(runtime.receipts)==2 and len(runtime.runs)==1
        spaces = (await fixture.req('GET','/spaces'))['items']
        assert len(spaces)==1
        links = (await fixture.req('GET','/spaces/'+spaces[0]['id']))['links']
        assert sorted(x['kind'] for x in links)==['object','object','object','work']
        items = (await fixture.req('GET','/work-items/'+row['id']+'/knowledge'))['items']
        assert len(items)==1 and items[0]['state']=='available'
        report=dict(runtime='synthetic',versions=len(runtime.receipts),runs=len(runtime.runs),
                    saved_links=len(links),citations=len(items))
        (args.output/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
    finally:
        await fixture.asyncTearDown()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        asyncio.run(qualify(args,sock))
