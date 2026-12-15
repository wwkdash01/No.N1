"""Opt-in Work API and SDK check for an isolated, question-producing runtime."""
import argparse
import asyncio
import json
from pathlib import Path
import secrets
import sys
import tempfile
from urllib.parse import urlsplit

import httpx
from dios_sdk import TaskClient
from dios_sdk.tasks import ApiError

from dios_workforce.cli import Client, load
from dios_workforce.organization import Organization
from dios_workforce.registry import Registry, principal
from dios_workforce.service import create_app

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'applications/workforce-registry/tests'))
from test_registry import sample


async def qualify(settings,root):
    origin = urlsplit(settings['base_url'])
    assert origin.hostname=='127.0.0.1' and origin.scheme=='http'
    employee = root/'employee'
    employee.write_text(settings['token'])
    employee.chmod(0o600)
    account = dict(base_url=settings['base_url'],token_file=str(employee))
    runtime = Client(account)
    profile = next(p for p in await runtime.profiles() if p['id']=='review')
    identity = principal(await runtime.identity())
    registry = Registry(root/'state')
    try:
        org = Organization(registry)
        dep = org.save_department(dict(name='Test',parent_id=None,leader_id=None,active=True,
                                       expected_version=0),'owner')['id']
        registry.template('assistant',1,sample(profile['profile_digest']))
        registry.revise('employee','assistant',1,{},expected_version=0,identity=identity)
        await registry.publish('employee',runtime,expected_version=1)
        with registry.db:
            registry.db.execute('INSERT INTO non1_assignments VALUES (?,?,?,?)',('employee',dep,'','runtime'))
    finally:
        registry.close()
    operator = root/'operator'
    operator.write_text(secrets.token_hex(32))
    operator.chmod(0o600)
    config = dict(state_dir=str(root/'state'),organization='Example',accounts={'runtime':account},
                  operators=[dict(id='owner',role='admin',token_file=str(operator))],templates={})
    headers = {'Authorization':'Bearer '+operator.read_text()}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(config)),
                                 base_url='http://test',headers=headers) as api:
        async def call(path,body=None):
            res = await api.request('POST' if body else 'GET','/api/v1'+path,json=body)
            assert res.status_code==200,(res.status_code,res.json().get('error'))
            return res.json()

        row = (await call('/work-items',dict(key=secrets.token_hex(12),title='Review',goal='review',
            department_id=dep,work_type='review',sample='first-item',completion='manual')))['work_item']
        path = '/work-items/'+row['id']
        row = (await call(path+'/assign',dict(expected_version=row['version'],employee='employee')))['work_item']
        row = (await call(path+'/dispatch',dict(expected_version=row['version'])))['work_item']
        async def wait_for(status,state):
            async with asyncio.timeout(30):
                while True:
                    result = await call('/questions?status='+status+'&work_id='+row['id'])
                    if result['items'] and result['items'][0]['runtime_state']==state:
                        return result['items'][0]
                    await asyncio.sleep(.2)

        q = await wait_for('open','waiting_input')
        assert q['can_reply'] and q['round_number']==1
        other = TaskClient(settings['base_url'],settings['other_token'],required_contract='1')
        try:
            await asyncio.to_thread(other.pending_question,row['run_id'])
        except ApiError as exc:
            denied = exc.status
            assert denied in (403,404)
        else:
            raise AssertionError('Other employee read the question')
        target = path+'/questions/'+q['question_id']+'/reply'
        body = dict(key='reply-one',round_number=1,expected_version=q['work_version'],answer='Two')
        receipt = await call(target,body)
        assert receipt==await call(target,body)
        latest = await wait_for('answered','succeeded')
        assert latest['receipt_id']==receipt['receipt_id']
        detail = await call(path)
        assert detail['work_item']['run_id']==row['run_id'] and len(detail['rounds'])==1
        assert sum(e['kind']=='question_answered' for e in detail['events'])==1
        refresh = await api.post('/api/v1'+path+'/refresh',json=dict(expected_version=receipt['work_version']))
        if refresh.status_code==200:
            result = refresh.json()['work_item']['state']
            assert result=='awaiting_confirmation'
        else:
            result = refresh.json()['error']
            assert result=='RESULT_EVIDENCE_REQUIRED'
        return dict(registry='ASGI',runtime='loopback HTTP',executor='synthetic',initial=q['runtime_state'],
                    receipt=receipt['runtime_state'],progress=latest['runtime_state'],refresh=result,
                    other_employee_status=denied,same_run=True,rounds=1,replay_equal=True,reply_events=1)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--settings',required=True,type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(asyncio.run(qualify(json.loads(load(args.settings,private=True)),Path(directory))),indent=2))
