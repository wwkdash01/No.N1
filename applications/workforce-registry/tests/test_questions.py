"""Question transport contract with synthetic SDK responses."""
import asyncio
import json
import time
import unittest
from unittest.mock import patch

from dios_sdk.tasks import ApiError
from dios_workforce.registry import Registry
import test_intervention_api as hil


class Runtime(hil.Runtime):
    def __init__(self):
        super().__init__()
        self.question = dict(id='q1', text='请确认数量', version=3, call_id='ask', expires_at=time.time()+300)
        self.state = 'waiting_input'
        self.receipts = {}
        self.reply_allowed = True
        self.lose = self.denied = self.bad_receipt = False
        self.delay = self.active = self.peak = 0

    async def identity(self):
        data = await super().identity()
        if self.reply_allowed:
            data['profiles']['review'].append('run.reply')
        return data

    async def pending_question(self, run_id):
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(self.delay)
            return dict(run_id=run_id, version=7, state=self.state, question=self.question)
        finally:
            self.active -= 1

    async def reply(self, run_id, question_id, answer, *, expected_version, idempotency_key, operator):
        if self.denied:
            raise ApiError('FORBIDDEN',403)
        if idempotency_key not in self.receipts:
            assert self.question and expected_version == self.question['version']
            self.receipts[idempotency_key] = dict(question_id=question_id, operator=operator,
                                                  idempotency_key=idempotency_key)
            self.question = None
        if self.lose:
            self.lose = False
            raise TimeoutError()
        receipt = self.receipts[idempotency_key]
        if self.bad_receipt:
            receipt = dict(receipt, operator='other')
        return dict(await self.pending_question(run_id), receipt=receipt)


class Questions(unittest.IsolatedAsyncioTestCase):
    req = hil.InterventionApiTests.req
    create = hil.InterventionApiTests.create
    action = hil.InterventionApiTests.action
    running = hil.InterventionApiTests.running
    restart = hil.InterventionApiTests.restart
    asyncTearDown = hil.InterventionApiTests.asyncTearDown

    async def asyncSetUp(self):
        await hil.InterventionApiTests.asyncSetUp(self)
        self.runtime = Runtime()
        self.row = row = await self.running('manual')
        self.url = '/work-items/'+row['id']
        self.path_reply = self.url+'/questions/q1/reply'
        self.body = dict(key='one',expected_version=row['version'],round_number=1,answer='保密答复')

    async def test_receipt_recovery_same_round_then_verify_result(self):
        item, = (await self.req('GET','/questions?work_id='+self.row['id']))['items']
        self.assertEqual((item['prompt'],item['can_reply']),('请确认数量',True))
        self.runtime.lose = True
        await self.req('POST',self.path_reply,self.body,status=503)
        await self.restart()
        item, = (await self.req('GET','/questions'))['items']
        self.assertEqual(item['status'],'unconfirmed')
        self.assertEqual(item['expected_version'],self.row['version'])
        self.runtime.bad_receipt = True
        await self.req('POST',self.path_reply,self.body,status=409)
        self.runtime.bad_receipt = False
        receipt = await self.req('POST',self.path_reply,self.body)
        self.assertEqual(receipt['work_version'],self.row['version']+1)
        self.assertEqual(receipt['runtime_state'],'waiting_input')
        self.assertEqual(receipt,await self.req('POST',self.path_reply,self.body))
        self.assertEqual(len(self.runtime.receipts),1)
        self.assertEqual((await self.req('GET','/questions'))['total'],0)
        self.runtime.state = 'queued'
        history = await self.req('GET','/questions?status=answered')
        self.assertEqual(history['items'][0]['runtime_state'],'queued')
        self.assertEqual(history['items'][0]['receipt_id'],receipt['receipt_id'])
        self.runtime.state = 'succeeded'
        row = (await self.req('GET',self.url))['work_item']
        row = await self.action(row,'refresh')
        self.assertEqual((row['state'],row['run_id']),('awaiting_confirmation',self.row['run_id']))
        detail = await self.req('GET',self.url)
        self.assertEqual([e['kind'] for e in detail['events']].count('question_answered'),1)
        self.assertNotIn(self.body['answer'],json.dumps([history,detail],ensure_ascii=False))
        row = await self.action(row,'confirm',decision='reject',note='补充范围')
        await self.action(row,'rework',goal='补充范围',key='again')
        await self.req('POST',self.path_reply,self.body,status=409)

    async def test_scope_version_identity_and_conflicts(self):
        self.assertEqual((await self.req('GET','/questions',who='scoped'))['total'],0)
        await self.req('GET','/questions?work_id='+self.row['id'],who='scoped',status=403)
        self.assertFalse((await self.req('GET','/questions',who='reader'))['items'][0]['can_reply'])
        for who in ('reader','scoped'):
            await self.req('POST',self.path_reply,self.body,who,status=403)
        await self.req('POST',self.path_reply,dict(self.body,operator='other'),status=422)
        for delta in (dict(expected_version=1),dict(round_number=2)):
            await self.req('POST',self.path_reply,dict(self.body,**delta),status=409)
        self.runtime.denied = True
        await self.req('POST',self.path_reply,self.body,status=403)
        self.runtime.denied = False
        await self.req('POST',self.path_reply,self.body)
        for delta in (dict(answer='另一个'),dict(key='new')):
            await self.req('POST',self.path_reply,dict(self.body,**delta),status=409)
        self.runtime.owner.update(subject='other')
        await self.req('POST',self.path_reply,self.body,status=409)

    async def test_stale_question_and_disabled_employee(self):
        await self.req('GET','/questions')
        self.runtime.question['expires_at'] = time.time()-1
        await self.req('POST',self.path_reply,self.body,status=409)
        self.runtime.question.update(id='q2',expires_at=time.time()+200)
        await self.req('POST',self.path_reply,self.body,status=409)
        await self.req('GET','/questions')
        r = Registry(self.path/'state')
        with r.db:
            r.db.execute("UPDATE employees SET state='disabled'")
        r.close()
        await self.req('POST',self.path_reply.replace('q1','q2'),self.body,status=409)
        self.assertEqual((await self.req('GET','/questions'))['total'],0)
        self.assertFalse(self.runtime.receipts)

    async def test_limited_parallelism_paging_and_deadline(self):
        for i in range(5):
            row = await self.create(key='extra'+str(i))
            row = await self.action(row,'assign',employee='employee')
            await self.action(row,'dispatch')
        self.runtime.delay = .02
        result = await self.req('GET','/questions?limit=2&offset=3')
        self.assertEqual((result['total'],len(result['items'])),(6,2))
        self.assertTrue(1 < self.runtime.peak <= 4)
        with patch('dios_workforce.questions.TIMEOUT',.005):
            await self.req('GET','/questions',status=503)
        self.assertEqual(self.runtime.active,0)

    async def test_different_writer_cannot_claim_receipt(self):
        token = self.path/'second.token'
        token.write_text('second'+'x'*40)
        token.chmod(0o600)
        self.config['operators'].append(dict(id='second',role='admin',token_file=str(token)))
        await self.restart()
        await self.req('GET','/questions')
        self.runtime.lose = True
        await self.req('POST',self.path_reply,self.body,status=503)
        other, = (await self.req('GET','/questions',who='second'))['items']
        self.assertFalse(other['can_reply'])
        self.assertNotIn('key',other)
        await self.req('POST',self.path_reply,self.body,'second',409)
        await self.req('POST',self.path_reply,self.body)
        await self.req('POST',self.path_reply,self.body,'second',409)
        self.assertEqual(len(self.runtime.receipts),1)

    async def test_access_revoked_during_query(self):
        entered,release = asyncio.Event(),asyncio.Event()
        read = self.runtime.pending_question
        async def paused(run_id):
            entered.set()
            await release.wait()
            return await read(run_id)
        self.runtime.pending_question = paused
        task = asyncio.create_task(self.req('GET','/questions',status=409))
        await asyncio.wait_for(entered.wait(),2)
        try:
            await asyncio.wait_for(self.req('GET',self.url),2)
            self.config['operators'][0]['department_ids'] = [self.other]
        finally:
            release.set()
        self.assertEqual((await task)['error'],'QUESTION_SCOPE_CHANGED')

    async def test_lost_receipt_with_next_question_in_same_run(self):
        await self.req('GET','/questions')
        self.runtime.lose = True
        await self.req('POST',self.path_reply,self.body,status=503)
        self.runtime.question = dict(id='q2',text='第二问',version=1,expires_at=time.time()+60)
        pending = await self.req('GET','/questions')
        self.assertEqual(pending['total'],2)
        receipt = await self.req('POST',self.path_reply,self.body)
        item, = (await self.req('GET','/questions'))['items']
        self.assertEqual(item['question_id'],'q2')
        path = self.path_reply.replace('q1','q2')
        second = dict(self.body,expected_version=receipt['work_version'])
        await self.req('POST',path,second,status=409)
        result = await self.req('POST',path,dict(second,key='second'))
        self.assertNotEqual(receipt['receipt_id'],result['receipt_id'])
        self.assertEqual(len(self.runtime.receipts),2)
        self.assertEqual(len(self.runtime.runs),1)

    async def test_profile_without_reply_is_observation_only(self):
        self.runtime.reply_allowed = False
        item, = (await self.req('GET','/questions'))['items']
        self.assertFalse(item['can_reply'])
        await self.req('POST',self.path_reply,self.body,status=403)
        self.assertFalse(self.runtime.receipts)
