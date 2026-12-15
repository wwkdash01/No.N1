"""Check application restarts with a drained synthetic runtime. No live upgrades."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sys

from fastapi.staticfiles import StaticFiles
import httpx
import uvicorn

from dios_workforce.registry import RegistryError, validate
from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'applications/workforce-registry/tests'))
from test_work_api import Runtime, WorkApiTests, fixtures


class Archive(Runtime):
    async def artifact(self,run,id):
        assert run in {x['id'] for x in self.runs.values()} and id=='result'
        return ('Verified result '+run).encode()

    async def get(self,id):
        data = await super().get(id)
        blob = await self.artifact(id,'result')
        data['artifacts'][0].update(size=len(blob),digest=hashlib.sha256(blob).hexdigest())
        return data


async def visit(args, fixture, stage, runtime, pending, retired):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        base = f'http://127.0.0.1:{sock.getsockname()[1]}'
        config = dict(fixture.config,allowed_origins=[base])
        app = create_app(config,client_factory=lambda _:runtime)
        app.mount('/', StaticFiles(directory=args.dist,html=True))
        server = uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning'))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError('Test server unavailable')
                await asyncio.sleep(.05)
            statuses = {}
            async with httpx.AsyncClient(base_url=base,trust_env=False) as client:
                async def deny(name,token,status,code=None):
                    response = await client.post('/api/v1/work-items/'+pending['id']+'/confirm',
                        headers={'Authorization':'Bearer '+token},
                        json=dict(expected_version=pending['version'],decision='accept',note='Access check'))
                    assert response.status_code==status, (name,response.status_code)
                    if code:
                        assert response.json()['error']==code
                    statuses[name] = dict(status=status,error=response.json().get('error'))
                def credential(name):
                    return (fixture.path/(name+'.token')).read_text()
                await deny('reader',credential('reader'),403)
                await deny('other_department',credential('scoped'),403)
                if retired:
                    await deny('retired_operator',retired,401)
                    original = runtime.owner
                    runtime.owner = dict(original,subject='other')
                    try:
                        await deny('different_principal',credential('admin'),409,'EMPLOYEE_IDENTITY_MISMATCH')
                    finally:
                        runtime.owner = original
            process = await asyncio.create_subprocess_exec(
                'node',str(ROOT/'frontend/tests/work-continuity.browser.mjs'),
                env=dict(os.environ,NON1_BASE_URL=base,NON1_PRIVATE=str(fixture.path),
                         NON1_OUTPUT=str(args.output),NON1_PHASE=stage))
            if await process.wait():
                raise RuntimeError('Browser check failed')
        finally:
            server.should_exit = True
            await task
        return statuses


async def qualify(args):
    f = WorkApiTests()
    await f.asyncSetUp()
    try:
        for operator in f.config['operators']:
            Path(operator['token_file']).write_text(secrets.token_hex(32))
        f.runtime = Archive()
        completed = await f.running()
        f.runtime.state = 'succeeded'
        completed = await f.action(completed,'refresh')
        pending = await f.create('manual',key='review')
        pending = await f.action(pending,'assign',employee='employee')
        pending = await f.action(pending,'dispatch')
        pending = await f.action(pending,'refresh')
        assert (completed['state'],pending['state'])==('confirmed','awaiting_confirmation')
        original = f.runtime
        replacement = Archive()
        replacement.runs = dict(original.runs)
        replacement.state = 'succeeded'
        assert len(original.requests)==2
        report = dict(runtime='synthetic',before_submissions=2,phases={})
        retired = None
        baseline = None
        for stage,runtime in [('before',original),('replacement',replacement),('return',original)]:
            if stage=='replacement':
                token = f.path/'admin.token'
                retired = token.read_text()
                token.write_text(secrets.token_hex(32))
                incompatible = Runtime()
                incompatible.mode = 'unsupported'
                try:
                    await validate(fixtures.sample(),incompatible,fixtures.IDENTITY)
                except RegistryError as error:
                    assert str(error)=='E2AG_REQUIRED'
                    report['unsupported_preflight'] = str(error)
                else:
                    raise AssertionError('Incompatible profile accepted')
            for row in (completed,pending):
                assert (await runtime.get(row['run_id']))['state']=='succeeded'
            checks = await visit(args,f,stage,runtime,pending,retired)
            current = json.loads((args.output/(stage+'.json')).read_text())
            if baseline is not None:
                assert current==baseline, stage
            else:
                baseline=current
            assert len(original.requests)==2 and not replacement.requests
            report['phases'][stage]=dict(terminal_runs=2,new_submissions=0,denials=checks)
        (args.output/'checks.json').write_text(json.dumps(report,indent=2)+'\n')
    finally:
        await f.asyncTearDown()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    asyncio.run(qualify(args))
