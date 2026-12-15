import test from 'node:test';
import assert from 'node:assert/strict';
import {eventContext} from '../src/apps/workforce/workEvents.ts';

const rounds=[{round_number:1,run_id:'old'},{round_number:2,run_id:'current'}];
const view=(kind,details,manage=true)=>eventContext({kind,details},rounds,manage,'creator');

test('link the recorded round and the source round of older approval observations',()=>{
 assert.deepEqual(view('application.dispatched',{round_number:2,actor:'writer'}),{round:2,run:'current',actor:'writer'});
 assert.deepEqual(view('approval_observed',{round_number:2,source_round:1,snapshot:{approver:'private'}}),{round:1,run:'old',actor:null});
 assert.deepEqual(view('observed',{round_number:1,run_id:'current'}),{round:1,run:null,actor:null});
 assert.deepEqual(view('legacy',{}),{round:null,run:null,actor:null});
});

test('allow only explicit application identities for managers',()=>{
 assert.equal(view('created',{round_number:1}).actor,'creator');
 assert.equal(view('human_decision',{round_number:1,actor:'reviewer'}).actor,'reviewer');
 assert.equal(view('question_answered',{round_number:2,operator:'writer'}).actor,'writer');
 for(const kind of ['created','human_decision','application.assigned','takeover_requested']){
  assert.equal(view(kind,{actor:'writer',operator:'writer'},false).actor,null);
 }
 for(const actor of [' ',null,{subject:'private'},['principal']]){
  assert.equal(view('human_decision',{actor}).actor,null);
 }
 assert.equal(view('completion_condition_met',{actor:'completion-policy'}).actor,null);
 assert.equal(view('future_event',{actor:'internal'}).actor,null);
});
