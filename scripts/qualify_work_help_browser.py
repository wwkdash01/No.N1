"""Exercise questions and intervention history in Chrome against synthetic runs."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket
import sys

from fastapi.staticfiles import StaticFiles
import uvicorn

from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'applications/workforce-registry/tests'))
from test_intervention_api import InterventionApiTests
from test_questions import Runtime


class BrowserRuntime(Runtime):
    async def reply(self,*args,**kwargs):
        result = await super().reply(*args,**kwargs)
        self.accepted = True
        return result

    async def pending_question(self, run_id):
        if getattr(self,"accepted",False) and not self.cancelled:
            self.state = 'queued'
        return await super().pending_question(run_id)

    async def cancel(self, run_id, **kwargs):
        receipt = await super().cancel(run_id, **kwargs)
        self.state = 'cancelled'
        return receipt


async def qualify(args,sock):
    fixture = InterventionApiTests()
    await fixture.asyncSetUp()
    try:
        fixture.runtime = BrowserRuntime()
        row,_ = await fixture.pending()
        base = f'http://127.0.0.1:{sock.getsockname()[1]}'
        for operator in fixture.config['operators']:
            Path(operator['token_file']).write_text(secrets.token_hex(32))
        app = create_app(dict(fixture.config,allowed_origins=[base]),client_factory=lambda _:fixture.runtime)
        app.mount('/', StaticFiles(directory=args.dist, html=True))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level='warning'))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError('Test server unavailable')
                await asyncio.sleep(.05)
            process = await asyncio.create_subprocess_exec(
                'node', str(ROOT/'frontend/tests/work-help.browser.mjs'),
                env=dict(os.environ,NON1_BASE_URL=base,NON1_HELP_OUTPUT=str(args.output),
                         NON1_HELP_PRIVATE=str(fixture.path),NON1_WORK_ID=row['id']))
            if await process.wait():
                raise RuntimeError('Browser check failed')
        finally:
            server.should_exit = True
            await task
        totals = dict(replies=len(fixture.runtime.receipts),cancellations=fixture.runtime.cancel_calls,
                      runs=len(fixture.runtime.runs))
        assert totals==dict(replies=1,cancellations=1,runs=2)
        (args.output/'totals.json').write_text(json.dumps(totals,indent=2)+'\n')
    finally:
        await fixture.asyncTearDown()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--dist',type=Path,default=ROOT/'frontend/dist')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        asyncio.run(qualify(args,sock))
