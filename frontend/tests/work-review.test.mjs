import test from 'node:test';
import assert from 'node:assert/strict';
import {reviewStep,reviewRequest} from '../src/apps/workforce/workReview.ts';

const work={state:'awaiting_confirmation',round_number:1,version:8,read_only:false,
 metadata:{completion:'manual'},run_id:'run-1',evidence:{run_id:'run-1',artifacts:[{id:'result'}]},decision:null};
const returned={...work,state:'needs_revision',version:9,decision:{decision:'reject'}};

test('manual review requires a writable work item and verified artifacts for this run',()=>{
 assert.equal(reviewStep(work),'confirm');
 for(const patch of [{read_only:true},{metadata:null},{metadata:{completion:'result'}},{state:'running'},
  {state:'human_owned'},{decision:{decision:'accept'}},{run_id:'other'},{evidence:null},{evidence:{run_id:'run-1',artifacts:[]}}]){
  assert.equal(reviewStep({...work,...patch}),null);
 }
});

test('approval and return require an explicit choice and a nonempty note',()=>{
 for(const choice of ['accept','reject']){
  assert.deepEqual(reviewRequest(work,choice,'  Checked  '),{action:'confirm',body:{decision:choice,note:'Checked'}});
 }
 for(const [choice,note] of [['','note'],['other','note'],['accept','  '],['reject','x'.repeat(4001)]]){
  assert.equal(reviewRequest(work,choice,note),null);
 }
 assert.equal(reviewRequest({...work,read_only:true},'accept','yes'),null);
});

test('a returned round creates a stable rework intent without dispatch or retry',()=>{
 assert.equal(reviewStep(returned),'rework');
 const request=reviewRequest(returned,'rework',' Add a source ');
 assert.deepEqual(request,{action:'rework',body:{key:'rework-2-v9',goal:'Add a source'}});
 assert.deepEqual(reviewRequest(returned,'rework','Add a source'),request);
 assert.notEqual(reviewRequest({...returned,round_number:2,version:14},'rework','Add a source').body.key,request.body.key);
 for(const patch of [{state:'execution_failed'},{state:'bound'},{decision:null},{decision:{decision:'accept'}},{read_only:true}]){
  assert.equal(reviewStep({...returned,...patch}),null);
 }
 for(const goal of [' ','x'.repeat(8001)])assert.equal(reviewRequest(returned,'rework',goal),null);
 assert.equal(reviewRequest(returned,'accept','yes'),null);
});
