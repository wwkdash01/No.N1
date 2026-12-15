// Opt-in test that creates employees and work on an isolated installation.
// See docs/qualification/work-review.md for the account and fixture mapping.
import assert from 'node:assert/strict';
import {createHash,randomUUID} from 'node:crypto';
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {setTimeout as pause} from 'node:timers/promises';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const base=new URL(process.env.NON1_BASE_URL);
assert(!base.username&&!base.password&&!base.search&&!base.hash&&base.pathname==='/');
assert(base.protocol==='https:'||(base.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(base.hostname)));
const config=JSON.parse(readFileSync(process.env.NON1_REVIEW_CONFIG,'utf8'));
const {adminFile,readerFile,departmentId,workType,sample}=config;
assert(adminFile&&readerFile&&departmentId&&workType&&sample);
const admin=readFileSync(adminFile,'utf8').trim(), reader=readFileSync(readerFile,'utf8').trim();
if(!admin||!reader||admin===reader)throw Error('Two distinct operator credentials required');
const output=process.env.NON1_REVIEW_OUTPUT;
if(output)mkdirSync(output,{recursive:true,mode:0o700});
const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined,headless:true});
const trace=[];
const title=config.title||'资料核验 '+randomUUID().slice(0,8);
const goal=config.goal||'请核对资料并提交有出处的结论。';
const maxWait=config.timeoutMs??120000;
const field=(page,name)=>page.locator(`dialog [name="${name}"]`);
const button=(page,name)=>page.getByRole('button',{name,exact:true}).first();
const click=(page,name)=>button(page,name).click();
const text=(page,name)=>page.getByText(name,{exact:true}).first().click();
const dialog=page=>page.locator('dialog[open]');
const ready=page=>page.locator('dialog[open][aria-busy="false"]').waitFor();
async function capture(page,name){
 if(output&&config.screenshots)await page.screenshot({path:join(output,name+'.png')});
}

async function response(page,method,path,send,status=200){
 const [res]=await Promise.all([
  page.waitForResponse(r=>r.request().method()===method&&new URL(r.url()).pathname==='/api/v1'+path),
  send(),
 ]);
 const json=await res.json();
 assert.equal(res.status(),status,`${method} ${path}: ${res.status()} ${json.error||''}`);
 const row=json.work_item;
 if(row)trace.push({method,path,status,id:row.id,employee:row.employee,state:row.status,round:row.round_number,version:row.version,
  run:row.run_id,read_only:row.read_only,decision:row.decision?.decision,actor:row.decision?.actor});
 else trace.push({method,path,status,error:json.error,run:json.run_id,state:json.state});
 return json;
}

async function login(value){
 const p=await browser.newPage({locale:'zh-CN',viewport:{width:1440,height:1080}});
 p.setDefaultTimeout(15000);
 await p.goto(base.href);
 if(new URL(p.url()).origin!==base.origin)throw Error('Unexpected login origin');
 const password=p.locator('input[type=password]');
 await password.fill(value);
 const state=await response(p,'GET','/state',()=>password.press('Enter'));
 await button(p,'退出').waitFor();
 return {p,state};
}

async function provision(p){
 const {templateId,account,employeeName,jobId}=config;
 assert(templateId&&account&&employeeName);
 await click(p,'员工管理');await text(p,'数字员工');
 await click(p,'新建数字员工');
 await field(p,'name').fill(employeeName);
 await field(p,'responsibilities').fill(goal);
 if(jobId)await p.getByLabel('任职岗位').selectOption(jobId);
 await field(p,'department_id').selectOption(departmentId);
 await response(p,'POST','/employee-drafts',()=>click(p,'确认'));
 const card=p.locator('.employee-grid article').filter({has:p.getByRole('heading',{name:employeeName,exact:true})});
 await button(card,'配置执行能力').click();
 await field(p,'template').selectOption(templateId);
 await field(p,'account').selectOption(account);
 const employee=await response(p,'POST','/employees',()=>click(p,'确认'));
 const path='/employees/'+employee.id;
 await button(card,'试运行').click();
 await field(p,'work_type').selectOption(workType);
 await field(p,'sample').selectOption(sample);
 await field(p,'goal').fill(goal);
 const receipt=await response(p,'POST',path+'/trial',()=>click(p,'提交试运行'));
 await ready(p);
 const until=Date.now()+maxWait;
 while(true){
  const run=await response(p,'GET',path+'/runs/'+receipt.run_id,()=>click(p,'查询状态与成果'));
  if(run.state==='succeeded')break;
  if(['failed','cancelled','canceled'].includes(run.state)||Date.now()>until)throw Error('Trial did not succeed');
  await pause(1500);
 }
 await ready(p);
 await capture(p,'trial');
 await click(p,'关闭');
 const published=await response(p,'POST',path+'/publish',()=>button(card,'启用').click());
 assert.equal(published.state,'active');
 return employee.id;
}

async function workList(p){
 await click(p,'工作与成果');
 await text(p,'工作列表');
 await p.locator('.work-filters').waitFor();
}

async function openOther(value,path){
 const {p}=await login(value);
 await workList(p);
 await p.locator('.work-filters input[name=q]').fill(title);
 await click(p,'查询');
 const item=await response(p,'GET',path,()=>click(p,title));
 await ready(p);
 return {p,row:item.work_item};
}

async function download(p,path,round){
 const history=dialog(p).locator('.work-history article').nth(round.round_number-1);
 assert(round.evidence.artifacts.length>0);
 for(const ref of round.evidence.artifacts){
  const route=path+'/rounds/'+round.round_number+'/artifacts/'+encodeURIComponent(ref.id);
  const [file,res]=await Promise.all([p.waitForEvent('download'),
   p.waitForResponse(r=>new URL(r.url()).pathname==='/api/v1'+route),
   button(history,'下载成果 · '+ref.id).click()]);
  assert.equal(res.status(),200);
  const bytes=readFileSync(await file.path());
  assert.equal(bytes.length,ref.size);
  assert.equal(createHash('sha256').update(bytes).digest('hex'),ref.digest);
  await file.delete();
  trace.push({method:'GET',path:route,status:200,size:bytes.length,sha256:ref.digest});
 }
}

async function run(){
 const {p,state}=await login(admin);
 assert(state.access.write_department_ids===null||state.access.write_department_ids.includes(departmentId));
 const employee=config.employeeId||await provision(p);
 await workList(p);
 await click(p,'新建工作');
 for(const [key,value] of Object.entries({title,goal,work_type:workType,sample}))await field(p,key).fill(value);
 await field(p,'department_id').selectOption(departmentId);
 await field(p,'completion').selectOption('manual');
 const created=await response(p,'POST','/work-items',()=>click(p,'创建'));
 let row=created.work_item;
 const path='/work-items/'+row.id;
 assert.equal(row.status,'draft');
 async function action(op,label){
  const old=row;
  const result=await response(p,'POST',path+'/'+op,()=>click(p,label));
  row=result.work_item;
  assert.equal(row.id,old.id);
  assert(row.version>=old.version);
  await ready(p);
  return result;
 }
 await field(p,'employee').selectOption(employee);
 await action('assign','保存分派');
 assert.equal(row.employee,employee);
 const runs=[];
 for(const n of [1,2]){
  assert.equal(row.status,'assigned');
  assert.equal(row.round_number,n);
  assert.equal(row.run_id,null);
  await capture(p,'assigned-'+n);
  await action('dispatch','开始执行');
  assert(row.run_id&&!runs.includes(row.run_id));
  runs.push(row.run_id);
  const until=Date.now()+maxWait;
  while(row.status==='in_progress'){
   if(Date.now()>until)throw Error('Timed out observing work');
   await action('refresh','更新执行状态');
   if(row.status==='in_progress')await pause(1500);
  }
  assert.equal(row.status,'awaiting_review');
  assert.equal(row.evidence.run_id,runs[n-1]);
  const other=await openOther(reader,path);
  assert(other.row.read_only);
  assert.equal(await dialog(other.p).locator('.work-review,.work-operations').count(),0);
  await capture(other.p,'reader-'+n);
  await other.p.close();
  const stale=n===1?await openOther(admin,path):null;
  await click(p,'前往本轮验收');
  assert.equal(await field(p,'decision').inputValue(),'');
  assert.equal(await field(p,'note').inputValue(),'');
  await field(p,'decision').selectOption(n===1?'reject':'accept');
  await field(p,'note').fill(n===1?'请补充资料出处。':'已经核对来源。');
  await capture(p,'decision-'+n);
  const result=await action('confirm','提交验收决定');
  assert.equal(row.round_number,n);
  assert.equal(row.decision.actor,state.actor);
  assert.equal(row.decision.decision,n===1?'reject':'accept');
  if(n===1){
   assert.equal(row.status,'changes_requested');
   await field(stale.p,'decision').selectOption('accept');
   await field(stale.p,'note').fill('旧版决定');
   const error=await response(stale.p,'POST',path+'/confirm',()=>click(stale.p,'提交验收决定'),409);
   assert.equal(error.error,'DECISION_CONFLICT');
   await dialog(stale.p).locator('[name=goal]').waitFor();
   await ready(stale.p);
   await capture(stale.p,'conflict');
   await stale.p.close();
   await click(p,'填写返工目标');
   await field(p,'goal').fill(config.revisedGoal||'请补充每项结论的资料出处。');
   await capture(p,'rework');
   await action('rework','创建返工轮次');
  }else{
   assert.equal(row.status,'completed');
   assert.deepEqual(result.rounds.map(r=>r.run_id),runs);
   assert.deepEqual(result.rounds.map(r=>r.decision.decision),['reject','accept']);
   await click(p,'关闭');
   const reopened=await response(p,'GET',path,()=>click(p,title));
   assert.equal(reopened.work_item.version,row.version);
   await ready(p);
   for(const round of reopened.rounds)await download(p,path,round);
   await capture(p,'completed');
  }
 }
}
try{
 await run();
 console.log('Two manual rounds and artifact checks passed.');
}finally{
 if(output)writeFileSync(join(output,'browser.json'),JSON.stringify(trace,null,2)+'\n');
 await browser.close();
}
