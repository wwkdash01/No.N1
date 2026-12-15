// Isolated continuity check. Each phase starts a new browser and server.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const {NON1_BASE_URL:base,NON1_PHASE:phase,NON1_OUTPUT:output,NON1_PRIVATE:dir}=process.env;
assert.equal(new URL(base).hostname,'127.0.0.1');
const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first();
const sha=data=>createHash('sha256').update(data).digest('hex');
try{
 const p=await browser.newPage({locale:'zh-CN',viewport:{width:1440,height:1080}});
 p.setDefaultTimeout(8000);
 async function response(path,action){
  const [res]=await Promise.all([p.waitForResponse(r=>new URL(r.url()).pathname==='/api/v1'+path),action()]);
  assert.equal(res.status(),200);
  return res.json();
 }
 await p.goto(base);
 assert.equal(new URL(p.url()).origin,base);
 const password=p.locator('input[type=password]');
 await password.fill(readFileSync(join(dir,'admin.token'),'utf8').trim());
 const state=await response('/state',()=>password.press('Enter'));
 const [employee]=state.employees;
 assert.equal(employee.state,'active');
 await button(p,'员工管理').click();
 await p.getByText('数字员工',{exact:true}).first().click();
 await p.locator('.employee-grid article').filter({hasText:employee.definition.name}).waitFor();
 await button(p,'工作与成果').click();
 const list=await response('/work-items',()=>p.getByText('工作列表',{exact:true}).first().click());
 assert.equal(list.total,2);
 const data={employee:employee.id,active:employee.active,version:employee.version,works:[]};
 for(const status of ['completed','awaiting_review']){
  const index=list.items.findIndex(w=>w.status===status);
  assert(index>=0);
  const {id}=list.items[index];
  const detail=await response('/work-items/'+id,()=>p.locator('.work-row').nth(index).getByRole('button',{name:'查看工作'}).click());
  const row=detail.work_item;
  assert.equal(row.employee,employee.id);
  assert.equal(row.status,status);
  await p.locator('dialog[open][aria-busy="false"]').waitFor();
  assert.equal(await p.locator('dialog [name=decision]').count(),status==='awaiting_review'?1:0);
  const ref=row.evidence.artifacts[0];
  const [download]=await Promise.all([p.waitForEvent('download'),button(p,'下载成果 · '+ref.id).click()]);
  const bytes=readFileSync(await download.path());
  assert.equal(sha(bytes),ref.digest);
  assert.equal(bytes.length,ref.size);
  await download.delete();
  data.works.push({id,status,run:row.run_id,version:row.version,round:row.round_number,
    events:sha(JSON.stringify(detail.events)),rounds:sha(JSON.stringify(detail.rounds)),artifact:ref.digest});
  await p.locator('dialog[open][aria-busy="false"]').waitFor();
  if(status==='awaiting_review')await p.screenshot({path:join(output,phase+'.png')});
  await button(p,'关闭').click();
 }
 assert.notEqual(data.works[0].artifact,data.works[1].artifact);
 writeFileSync(join(output,phase+'.json'),JSON.stringify(data,null,2)+'\n');
}finally{await browser.close();}
