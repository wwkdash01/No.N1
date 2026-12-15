// Check the authorized, visible event timeline independent of the initial work response.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const {NON1_BASE_URL:base,NON1_OUTPUT:output,NON1_PRIVATE:privateDir,NON1_WORK_ID:id}=process.env;
assert.equal(new URL(base).hostname,'127.0.0.1');
const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const path='/api/v1/work-items/'+id;
const trace=[];
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first();
async function inspect(role){
 const p=await browser.newPage({locale:'zh-CN',viewport:{width:1440,height:1080}});
 p.setDefaultTimeout(7000);
 await p.goto(base);
 assert.equal(new URL(p.url()).origin,base);
 const token=readFileSync(join(privateDir,role+'.token'),'utf8').trim();
 const password=p.locator('input[type=password]');
 await password.fill(token);
 await password.press('Enter');
 await button(p,'工作与成果').click();
 await p.getByText('工作列表',{exact:true}).first().click();
 if(role==='scoped'){
  await p.getByText('暂无工作',{exact:true}).waitFor();
  const result=await p.request.get(base+path,{headers:{Authorization:'Bearer '+token}});
  assert.equal(result.status(),403);
  trace.push({role,status:result.status(),visible:0});
  return;
 }
 await button(p,'资料分析').click();
 const events=()=>p.getByRole('tab',{name:/事件记录/}).click();
 const [result]=await Promise.all([p.waitForResponse(r=>new URL(r.url()).pathname===path&&r.request().method()==='GET'&&r.status()===200),events()]);
 const data=await result.json();
 const timeline=p.locator('.work-events');
 await timeline.getByText(id,{exact:true}).waitFor();
 assert.equal(await timeline.locator('article').count(),data.events.length);
 for(const [n,actor] of [[1,'reviewer'],[2,'admin']]){
  const run=data.rounds[n-1].run_id;
  const decision=timeline.locator('article').filter({hasText:'human_decision'}).filter({hasText:'第'+n+'轮'});
  const text=await decision.innerText();
  assert(text.includes(run));
  if(role==='admin')assert(text.includes('操作人 '+actor));
  else assert(!(await timeline.innerText()).includes('操作人'));
  trace.push({role,round:n,run,actor:role==='admin'?actor:null});
 }
 const last=timeline.locator('article').last();
 await last.scrollIntoViewIfNeeded();
 await p.screenshot({path:join(output,role+'.png')});
 if(role==='admin'){
  await p.getByRole('tab',{name:'工作与成果',exact:true}).click();
  writeFileSync(join(privateDir,'revoke'),'change');
  const [denial]=await Promise.all([p.waitForResponse(r=>new URL(r.url()).pathname===path),events()]);
  assert.equal(denial.status(),403);
  await p.locator('dialog[open]').waitFor({state:'hidden'});
  await p.getByText('暂无工作',{exact:true}).waitFor();
  assert.equal(await p.getByText(id,{exact:true}).count(),0);
  trace.push({role,revoked:true,status:denial.status(),visible:0});
  await p.screenshot({path:join(output,'revoked.png')});
 }
 await p.close();
}
try{
 for(const role of ['scoped','reader','admin'])await inspect(role);
 writeFileSync(join(output,'events.json'),JSON.stringify({runtime:'synthetic',browser:browser.version(),id,trace},null,2)+'\n');
}finally{await browser.close();}
