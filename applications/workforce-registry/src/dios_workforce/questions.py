"""Observe employee questions and reconcile replies without starting another run."""
import asyncio
import json
import time
from typing import Literal

from dios_sdk.tasks import ApiError
from fastapi import Depends, Query, Request
from pydantic import Field

from .access import AccessDenied
from .registry import RegistryError, check, digest, encoded, principal
from .work_api import Board, Version

TIMEOUT = 10


class Reply(Version):
    key: str = Field(min_length=1,max_length=120)
    round_number: int = Field(ge=1)
    answer: str = Field(min_length=1,max_length=4000)


def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS work_questions (
        work_id TEXT, round_number INTEGER, question_id TEXT, run_id TEXT NOT NULL,
        question_version INTEGER NOT NULL, prompt TEXT NOT NULL, expires_at REAL,
        operator TEXT, request_digest TEXT, request_key TEXT, request_version INTEGER, receipt TEXT,
        PRIMARY KEY(work_id,round_number,question_id), UNIQUE(work_id,request_key))""")
    db.commit()


def binding(b,row):
    employee = row['employee']
    b.access.require_employee(b.o,employee)
    assignment = b.o.eligible(employee)
    record = b.r.get(employee)
    check(record['state']=='active','EMPLOYEE_NOT_ACTIVE')
    check(b.metadata(row['id'])['department_id']==assignment['department_id'],'WORK_DEPARTMENT_MISMATCH')
    definition = b.r.revision(employee,row['employee_revision'])
    profile = definition['bindings'][row['specification']['kind']]['profile_id']
    return (row['version'],row['run_id'],row['round_number'],assignment['account'],record['identity'],profile)


def targets(b,work_id):
    if work_id:
        b.get(work_id)
    result = {}
    for record in b.r.db.execute("""SELECT id FROM work_items JOIN non1_work_metadata ON id=work_id
            WHERE state='running' AND reviewer='null' AND (? IS NULL OR id=?) ORDER BY id""",(work_id,work_id)):
        row = b.work.get(record[0])
        if b.visible(row):
            try:
                result[row['id']] = binding(b,row)
            except (AccessDenied,RegistryError):
                if work_id:
                    raise
    return result


async def authority(c,identity,profile):
    data = await c.identity()
    check(principal(data)==json.loads(identity),'EMPLOYEE_IDENTITY_MISMATCH')
    actions = data['profiles'].get(profile,[])
    if 'run.read' not in actions:
        raise AccessDenied('QUESTION_READ_DENIED')
    return 'run.reply' in actions


async def observe(c,run_id,identity,profile):
    permitted = await authority(c,identity,profile)
    data = await c.pending_question(run_id)
    check(data.get('run_id')==run_id and 'question' in data and data.get('state'),'QUESTION_RUN_MISMATCH')
    data = dict(data,permitted=permitted)
    q = data['question']
    if q is not None:
        check(data['state']=='waiting_input' and q.get('id') and q.get('text') and
              isinstance(q.get('version'),int) and q['version']>0,'INVALID_QUESTION')
        if q.get('expires_at') is not None and q['expires_at']<=time.time():
            return dict(data,question=None)
    return data


def remember(db,id,round_number,run_id,q):
    db.execute("""INSERT INTO work_questions
        (work_id,round_number,question_id,run_id,question_version,prompt,expires_at)
        VALUES (?,?,?,?,?,?,?) ON CONFLICT(work_id,round_number,question_id) DO NOTHING""",
        (id,round_number,q['id'],run_id,q['version'],q['text'],q.get('expires_at')))


def listing(b,observed,who,work_id,status):
    items = []
    for record in b.r.db.execute("""SELECT * FROM work_questions WHERE (? IS NULL OR work_id=?)
            ORDER BY receipt IS NOT NULL, rowid DESC""",(work_id,work_id)):
        id = record['work_id']
        row = b.work.get(id)
        if not b.visible(row):
            continue
        try:
            b.access.require_employee(b.o,row['employee'])
        except AccessDenied:
            continue
        live = observed.get(id,{})
        same = row['round_number']==record['round_number'] and row['run_id']==record['run_id']
        receipt = json.loads(record['receipt']) if record['receipt'] else {}
        current = live.get('question') or {}
        if receipt:
            kind = 'answered'
        elif not same or not live:
            continue
        elif record['request_digest']:
            kind = 'unconfirmed'
        elif record['question_id']==current.get('id') and record['question_version']==current['version']:
            kind = 'open'
        else:
            continue
        if status!='all' and (status=='answered')!=bool(receipt):
            continue
        writable = not receipt and live['permitted'] and not b.view(row)['read_only'] and record['operator'] in (None,who)
        item = dict(work_id=id,round_number=record['round_number'],work_version=row['version'],
                    question_id=record['question_id'],status=kind,can_reply=writable,
                    prompt=record['prompt'],expires_at=record['expires_at'],
                    runtime_state=live.get('state') if same else None)
        if receipt:
            item['receipt_id'] = receipt['receipt_id']
        if writable and kind=='unconfirmed':
            item['key'] = record['request_key']
            item['expected_version'] = record['request_version']
        items.append(item)
    return items


def install(router,state,actor,client):
    slots = asyncio.Semaphore(4)

    async def fetch(target):
        _,run_id,_,account,identity,profile = target
        async with slots:
            return await observe(client(account),run_id,identity,profile)

    @router.get('/questions')
    async def questions(request:Request,work_id:str|None=None,status:Literal['open','answered','all']='open',
                        offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),who=Depends(actor)):
        async with state(who) as args:
            snapshot = targets(Board(*args),work_id)
        # Release the registry lock for remote reads. Discard changes to scope,
        # publication or work instead of merging two different snapshots.
        async with asyncio.timeout(TIMEOUT):
            results = await asyncio.gather(*(fetch(t) for t in snapshot.values()),return_exceptions=True)
        check(await actor(request)==who,'QUESTION_SCOPE_CHANGED')
        async with state(who) as args:
            b = Board(*args)
            check(snapshot==targets(b,work_id),'QUESTION_SCOPE_CHANGED')
            initialize(b.r.db)
            observed = dict(zip(snapshot,results))
            with b.r.db:
                for id,result in observed.items():
                    if isinstance(result,BaseException):
                        raise result
                    if result['question']:
                        remember(b.r.db,id,snapshot[id][2],snapshot[id][1],result['question'])
            items = listing(b,observed,who,work_id,status)
            return dict(items=items[offset:offset+limit],total=len(items),offset=offset,limit=limit)

    @router.post('/work-items/{id}/questions/{question_id}/reply')
    async def reply(id:str,question_id:str,value:Reply,who=Depends(actor)):
        async with state(who) as args, asyncio.timeout(TIMEOUT):
            b = Board(*args)
            db = b.r.db
            initialize(db)
            row = b.get(id,True)
            check(row['round_number']==value.round_number and row['run_id'],'QUESTION_ROUND_CHANGED')
            version,run_id,number,account,identity,profile = binding(b,row)
            c = client(account)
            key = (id,number,question_id)
            record = db.execute('SELECT * FROM work_questions WHERE work_id=? AND round_number=? AND question_id=?',key).fetchone()
            check(record and record['run_id']==run_id,'QUESTION_NOT_CURRENT')
            request = digest([key,run_id,who,value.model_dump()])
            if record['request_digest']:
                check(record['request_digest']==request,'QUESTION_REPLY_CONFLICT')
                if not await authority(c,identity,profile):
                    raise AccessDenied('QUESTION_REPLY_DENIED')
                if record['receipt']:
                    return json.loads(record['receipt'])
            check(row['state']=='running','QUESTION_ROUND_NOT_ACTIVE')
            if not record['request_digest']:
                check(version==value.expected_version,'WORK_ITEM_VERSION_CONFLICT')
                check(not db.execute('SELECT 1 FROM work_questions WHERE work_id=? AND request_key=?',
                                     (id,value.key)).fetchone(),'QUESTION_REPLY_CONFLICT')
                observation = await observe(c,run_id,identity,profile)
                if not observation['permitted']:
                    raise AccessDenied('QUESTION_REPLY_DENIED')
                q = observation['question']
                check(q and (q['id'],q['version'],q['text'])==(question_id,record['question_version'],record['prompt']),
                      'QUESTION_NOT_CURRENT')
                # An ambiguous transport failure must survive restart without storing the answer.
                with db:
                    db.execute("""UPDATE work_questions SET operator=?,request_digest=?,request_key=?,request_version=?
                        WHERE work_id=? AND round_number=? AND question_id=?""",(who,request,value.key,version,*key))
            upstream_key = 'reply-'+digest([key,run_id,value.key])
            try:
                result = await c.reply(run_id,question_id,value.answer,expected_version=record['question_version'],
                                       idempotency_key=upstream_key,operator=str(who))
            except ApiError as exc:
                if exc.status in (403,404,409) and not record['request_digest']:
                    with db:
                        db.execute("""UPDATE work_questions SET operator=NULL,request_digest=NULL,request_key=NULL,request_version=NULL
                            WHERE work_id=? AND round_number=? AND question_id=?""",key)
                if exc.status in (403,404):
                    raise AccessDenied('QUESTION_REPLY_DENIED') from exc
                if exc.status==409:
                    raise RegistryError('QUESTION_REPLY_CONFLICT') from exc
                raise
            fact = result.get('receipt') or {}
            # A replay may already see the next question on this same run.
            pending = result.get('question',False)
            check(result.get('run_id')==run_id and fact.get('question_id')==question_id and
                  fact.get('idempotency_key')==upstream_key and fact.get('operator')==who and
                  result.get('state') and (pending is None or (isinstance(pending,dict) and
                  pending.get('id') and pending['id']!=question_id)),'QUESTION_RECEIPT_MISMATCH')
            receipt = dict(work_id=id,round_number=number,question_id=question_id,status='answered',
                           receipt_id=upstream_key,work_version=version+1,runtime_state=result['state'])
            with db:
                db.execute('UPDATE work_items SET version=version+1 WHERE id=?',(id,))
                db.execute('UPDATE work_questions SET receipt=? WHERE work_id=? AND round_number=? AND question_id=?',
                           (encoded(receipt),*key))
                b.work.event(id,'question_answered',dict(operator=who,**receipt))
                b.o.audit(who,'work.question-replied',id,receipt)
            return receipt
