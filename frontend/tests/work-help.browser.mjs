// Isolated fixture only, launched by qualify_work_help_browser.py.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const base=new URL(process.env.NON1_BASE_URL);
assert.equal(base.hostname,'127.0.0.1');
const output=process.env.NON1_HELP_OUTPUT;
const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const trace=[];
const tab=(p,name)=>p.getByRole('tab',{name,exact:true}).click();
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first();
const visible=(p,name)=>p.getByText(name,{exact:false}).first().waitFor();
const path='/api/v1/work-items/'+process.env.NON1_WORK_ID;
const capture=(p,name)=>p.screenshot({path:join(output,name+'.png')});
async function open(actor){
 const p=await browser.newPage({locale:'zh-CN',viewport:{width:1440,height:1080}});
 p.setDefaultTimeout(7000);
 await p.goto(base.href);
 assert.equal(new URL(p.url()).origin,base.origin);
 const password=p.locator('input[type=password]');
 await password.fill(readFileSync(join(process.env.NON1_HELP_PRIVATE,actor+'.token'),'utf8').trim());
 await password.press('Enter');
 await button(p,'工作与成果').click();
 await p.getByText('工作列表',{exact:true}).first().click();
 if(actor==='reader'){
  await button(p,'资料分析').click();
  await tab(p,'求助与介入');
 }else{
  await button(p,'待回复').click();
  await button(p,'查看并回复').waitFor();
  await capture(p,'inbox');
  await button(p,'查看并回复').click();
 }
 await visible(p,'请确认数量');
 return p;
}
async function action(p,label,suffix){
 const [res]=await Promise.all([
  p.waitForResponse(r=>r.request().method()==='POST'&&new URL(r.url()).pathname===path+suffix),
  button(p,label).click()
 ]);
 assert.equal(res.status(),200);
 const data=await res.json();
 const row=data.work_item||data;
 trace.push({action:suffix,version:row.version??row.work_version,round:row.round_number,
             status:row.status,runtime:row.runtime_state,run:row.run_id});
 await p.locator('dialog[open][aria-busy="false"]').waitFor();
 return row;
}
try{
 const reader=await open('reader');
 assert.equal(await reader.locator('.work-help form,.work-help button.wb-primary').count(),0);
 await capture(reader,'reader');
 await reader.close();
 const p=await open('admin');
 await p.getByLabel('回复内容').fill('两份');
 await capture(p,'open');
 const receipt=await action(p,'发送回复','/questions/q1/reply');
 assert.equal(receipt.runtime_state,'waiting_input');
 await visible(p,'已排队');
 await action(p,'同步审批记录','/approvals/refresh');
 await visible(p,'search');
 await capture(p,'received');
 await p.getByLabel('接管理由').fill('人工核对');
 assert.equal((await action(p,'请求接管','/takeover')).state,'takeover_pending');
 await capture(p,'pending');
 assert.equal((await action(p,'核实旧执行','/takeover/reconcile')).state,'human_owned');
 await p.getByLabel('处理说明').fill('已核实范围');
 await p.getByLabel('下一轮目标').fill('继续汇总');
 await capture(p,'owned');
 const back=await action(p,'归还员工','/handback');
 assert.equal(back.round_number,2);
 assert.equal(back.state,'bound');
 await visible(p,'已归还');
 await capture(p,'returned');
 await tab(p,'工作与成果');
 const next=await action(p,'开始执行','/dispatch');
 assert.equal(next.round_number,2);
 assert.notEqual(next.run_id,trace[1].run);
 writeFileSync(join(output,'actions.json'),JSON.stringify({runtime:'synthetic',browser:browser.version(),trace},null,2)+'\n');
}finally{await browser.close();}
