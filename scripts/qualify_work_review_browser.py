"""Opt-in Chrome path through No.N+1, with disposable SDK-shaped execution."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import tempfile

from fastapi.staticfiles import StaticFiles
import httpx
import uvicorn

from dios_workforce.organization import Organization
from dios_workforce.registry import Registry
from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'applications/workforce-registry/tests'))
import test_registry
from test_work_api import Runtime


class ResultRuntime(Runtime):
    async def inputs(self):
        return [dict(id='first-item', name='示例资料')]

    async def artifact(self, run, id):
        return json.dumps({'summary': '已核对来源', 'execution': run}, ensure_ascii=False).encode()

    async def get(self, id):
        self.state = 'succeeded'
        self.blob = await self.artifact(id, 'result')
        return await super().get(id)


async def qualify(args, private, sock):
    runtime = ResultRuntime()
    root = private / 'state'
    registry = Registry(root)
    try:
        department = Organization(registry).save_department(
            dict(name='研发部', parent_id=None, leader_id=None, active=True, expected_version=0), 'admin')
    finally:
        registry.close()
    base = f'http://127.0.0.1:{sock.getsockname()[1]}'
    operators = []
    mapping = dict(departmentId=department['id'], templateId='assistant', account='staff',
                   employeeName='资料专员', workType='review', sample='first-item', screenshots=True)
    for role in ('admin', 'reader'):
        path = private / role
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
        operators.append(dict(id=role, role=role, token_file=str(path)))
        mapping[role + 'File'] = str(path)
    config = dict(state_dir=str(root), organization='示例企业', operators=operators, accounts={'staff': {}},
                  templates={'assistant': test_registry.sample()}, allowed_origins=[base])
    app = create_app(config, client_factory=lambda _: runtime)
    recording = True
    counts = []
    writes = []

    @app.middleware('http')
    async def record(request, call_next):
        path = request.url.path
        tracked = recording and request.method == 'POST' and path.startswith('/api/v1/work-items/')
        if tracked:
            body = await request.json()
        res = await call_next(request)
        if tracked and res.status_code == 200:
            writes.append((path, body))
            counts.append(dict(action=path.rsplit('/', 1)[1], work_runs=sum(
                not key.startswith('trial-') for key in runtime.runs)))
        return res

    app.mount('/', StaticFiles(directory=args.dist, html=True))
    server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level='warning'))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started:
            if task.done():
                await task
                raise RuntimeError('Test server unavailable')
            await asyncio.sleep(0.05)
        settings = private / 'mapping.json'
        settings.write_text(json.dumps(mapping))
        process = await asyncio.create_subprocess_exec(
            'node', str(ROOT / 'frontend/tests/work-review.browser.mjs'),
            env=dict(os.environ, NON1_BASE_URL=base, NON1_REVIEW_CONFIG=str(settings),
                     NON1_REVIEW_OUTPUT=str(args.output)))
        if await process.wait():
            raise RuntimeError('Browser check failed')
    finally:
        server.should_exit = True
        await task
    recording = False
    assert [x['work_runs'] for x in counts] == [0, 1, 1, 1, 1, 2, 2, 2]
    assert len(runtime.requests) == 3  # one trial and two explicit dispatches
    # Use the same authenticated application after browser completion to check replay and refusal.
    results = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=base) as client:
        async def check(role, path, body, status):
            headers = {'Authorization': 'Bearer ' + (private / role).read_text()}
            result = await client.post(path, headers=headers, json=body)
            assert result.status_code == status, (path, result.status_code)
            results.append(dict(role=role, action=path.rsplit('/', 1)[1], status=status,
                                error=result.json().get('error')))
            return result.json()

        for path, body in list(writes):
            if path.endswith(('/confirm', '/rework', '/dispatch')):
                await check('reader', path, body, 403)
        path, body = next((p, b) for p, b in writes if p.endswith('/refresh'))
        stale = await check('admin', path, body, 409)
        assert stale['error'] == 'WORK_ITEM_VERSION_CONFLICT'
        path, body = writes[-1]
        after = await check('admin', path, body, 200)
        assert len([x for x in after['events'] if x['kind'] == 'human_decision']) == 2
        await check('admin', path, dict(body, note='变更意见'), 409)
        path, body = next((p, b) for p, b in writes if p.endswith('/rework'))
        replay = await check('admin', path, body, 200)
        assert len(replay['rounds']) == 2 and replay['work_item']['status'] == 'completed'
        await check('admin', path, dict(body, goal='不同目标'), 409)
        assert len(runtime.requests) == 3
    report = dict(runtime='synthetic', browser=counts, api_checks=results)
    (args.output / 'checks.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as directory, socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        asyncio.run(qualify(args, Path(directory), sock))
