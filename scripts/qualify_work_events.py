"""Read two rounds of work events from Chrome under changing department scope."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket
import sys

import httpx
from fastapi.staticfiles import StaticFiles
import uvicorn

from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'applications/workforce-registry/tests'))
from test_work_api import WorkApiTests


async def qualify(args,sock):
    f = WorkApiTests()
    await f.asyncSetUp()
    try:
        f.config['operators'].append(dict(id='reviewer',role='admin',token_file=str(f.path/'reviewer.token')))
        for operator in f.config['operators']:
            path=Path(operator['token_file'])
            path.write_text(secrets.token_hex(32))
            path.chmod(0o600)
        base=f'http://127.0.0.1:{sock.getsockname()[1]}'
        app=create_app(dict(f.config,allowed_origins=[base]),client_factory=lambda _:f.runtime)
        # Synthetic directory change between opening the work and reading events.
        @app.middleware('http')
        async def change_scope(request,call_next):
            if (f.path/'revoke').exists():
                f.config['operators'][0]['department_ids']=[f.other]
            return await call_next(request)

        row=await f.running('manual')
        f.runtime.state='succeeded'
        row=await f.action(row,'refresh')
        path='/work-items/'+row['id']
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                                   base_url=base) as reviewer:
            response=await reviewer.post('/api/v1'+path+'/confirm',headers={
                'Authorization':'Bearer '+(f.path/'reviewer.token').read_text()},
                json=dict(expected_version=row['version'],decision='reject',note='补充资料'))
            assert response.status_code==200
            row=response.json()['work_item']
        row=await f.action(row,'rework',goal='补充出处',key='revision')
        row=await f.action(row,'dispatch')
        row=await f.action(row,'refresh')
        row=await f.action(row,'confirm',decision='accept',note='复核通过')
        app.mount('/',StaticFiles(directory=args.dist,html=True))
        server=uvicorn.Server(uvicorn.Config(app,access_log=False,log_level='warning'))
        task=asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError('Server not started')
                await asyncio.sleep(.05)
            process=await asyncio.create_subprocess_exec(
                'node',str(ROOT/'frontend/tests/work-events.browser.mjs'),
                env=dict(os.environ,NON1_BASE_URL=base,NON1_PRIVATE=str(f.path),NON1_WORK_ID=row['id'],
                         NON1_OUTPUT=str(args.output)))
            if await process.wait():
                raise RuntimeError('Browser check failed')
        finally:
            server.should_exit=True
            await task
        assert len(f.runtime.requests)==2
        (args.output/'checks.json').write_text(json.dumps(dict(submissions=2,extra_submissions=0))+'\n')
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
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        asyncio.run(qualify(args,sock))
