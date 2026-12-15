// Opt-in checks run only with an isolated local fixture.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,unlinkSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE||'playwright');
const {NON1_BASE_URL:base,NON1_PRIVATE:privateDir,NON1_OUTPUT:output,NON1_WORK_ID:workId,NON1_DEPARTMENT:dept}=process.env;
assert.equal(new URL(base).hostname,'127.0.0.1');
const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||undefined});
const trace=[];
const sha=data=>createHash('sha256').update(data).digest('hex');
const button=(p,name)=>p.getByRole('button',{name,exact:true}).first();
const click=(p,name)=>button(p,name).click();
const tab=(p,name)=>p.getByRole('tab',{name,exact:true}).click();
const dialog=p=>p.locator('dialog[open]');
const field=(p,name)=>dialog(p).locator('[name="'+name+'"]');
const ready=p=>p.locator('dialog[open][aria-busy=false]').waitFor();
const see=(p,text)=>p.getByText(text).first().waitFor();
const capture=(p,name)=>p.screenshot({path:join(output,name+'.png')});
const close=async p=>{await ready(p);await click(dialog(p),'关闭');await dialog(p).waitFor({state:'hidden'});};
const accessFile=join(privateDir,'denied');
async function login(role){
 const p=await browser.newPage({locale:'zh-CN',viewport:{width:1440,height:1080}});
 p.setDefaultTimeout(5000);
 await p.goto(base);
 assert.equal(new URL(p.url()).origin,base);
 const password=p.locator('input[type=password]');
 await password.fill(readFileSync(join(privateDir,role+'.token'),'utf8').trim());
 await password.press('Enter');
 await button(p,'退出').waitFor();
 return p;
}
async function action(p,label,method,route){
 const [res]=await Promise.all([
  p.waitForResponse(r=>r.request().method()===method&&new URL(r.url()).pathname==='/api/v1'+route),
  click(p,label)
 ]);
 const data=await res.json();
 assert.equal(res.status(),200,label+' '+(data.error||res.status()));
 trace.push({label,method,route,status:res.status(),version:data.version,state:data.lifecycle||data.state,recorded:data.recorded});
 return data;
}
async function download(p,label,expected){
 const [file]=await Promise.all([(p.page?p.page():p).waitForEvent('download'),click(p,label)]);
 const data=readFileSync(await file.path());
 assert.equal(sha(data),sha(expected));
 trace.push({label,bytes:data.length,digest:sha(data)});
 await file.delete();
}
async function deny(role,route,status,body){
 const api=await browser.newContext();
 try{
  const res=await api.request.fetch(base+'/api/v1'+route,{method:body?'POST':'GET',data:body,
   headers:{authorization:'Bearer '+readFileSync(join(privateDir,role+'.token'),'utf8').trim()}});
  assert.equal(res.status(),status,route);
  trace.push({role,route,status,error:(await res.json()).error});
 }finally{await api.close();}
}
const navigate=(p,text)=>p.getByText(text,{exact:true}).first().click();
async function run(){
 const p=await login('admin');
 await navigate(p,'工作空间');
 await click(p,'新建空间');
 await field(p,'name').fill('资料空间');
 await field(p,'description').fill('核验资料与成果');
 await field(p,'department_id').selectOption(dept);
 const space=await action(p,'保存','POST','/spaces');
 const path='/spaces/'+space.id;
 await click(p,'编辑');
 await field(p,'name').fill('核验空间');
 await action(p,'保存','PUT',path);
 await action(p,'归档空间','PUT',path);
 await button(p,'恢复使用').waitFor();
 assert.equal(await button(p,'关联').count(),0);
 await capture(p,'archived-space');
 await action(p,'恢复使用','PUT',path);
 await field(p,'target_id').selectOption(workId);
 await action(p,'关联','POST',path+'/links');
 await action(p,'查看工作与成果','GET','/work-items/'+workId);
 await download(p,'下载成果 · result','核对摘要，依据 source v1。');
 const kind=dialog(p).locator('fieldset select:not([name])');
 await kind.selectOption('employee');
 await field(p,'target_id').selectOption('employee');
 const linked=await action(p,'关联','POST',path+'/links');
 const employee=linked.links.find(x=>x.kind==='employee');
 const remove=dialog(p).locator('section.wb-card').filter({hasText:'数字员工'});
 const [removed]=await Promise.all([p.waitForResponse(r=>r.url().endsWith('/'+employee.id+'/remove')),click(remove,'解除关联')]);
 assert.equal(removed.status(),200);
 assert.equal((await removed.json()).links.length,1);
 trace.push({label:'解除关联',status:removed.status()});
 await kind.selectOption('object');
 await field(p,'employee_id').selectOption('employee');
 await field(p,'title').fill('规范');
 await field(p,'target_id').fill('document');
 const added=await action(p,'关联','POST',path+'/links');
 const object=added.links.find(x=>x.kind==='object');
 const ref=path+'/links/'+object.id;
 await action(p,'检查来源','GET',ref+'/object');
 await see(p,'来源可访问');
 await download(p,'下载','示例资料中的校验规则');
 await capture(p,'links');
 await close(p);
 await navigate(p,'知识库');
 await click(p,'引用已有资料');
 await field(p,'name').fill('规范');
 await dialog(p).locator('fieldset select:not([name])').selectOption(space.id);
 await field(p,'link_id').selectOption(object.id);
 await field(p,'source_id').fill('source');
 const source=await action(p,'保存','POST','/knowledge');
 const doc='/knowledge/'+source.id;
 await click(p,'规范');
 await see(p,'示例资料中的校验规则');
 await tab(p,'设置');
 await field(p,'name').fill('外部规范');
 await action(p,'保存','PUT',doc);
 await click(p,'外部规范');
 await tab(p,'来源');
 for(const [name,value] of Object.entries({system:'示例资料库',record_id:'DOC-1',revision:'A'}))await field(p,name).fill(value);
 await action(p,'保存来源信息','PUT',doc+'/external-source');
 await see(p,'DOC-1 · A');
 await capture(p,'source');
 await tab(p,'检索');
 await field(p,'query').fill('校验');
 await action(p,'检索','POST',doc+'/search');
 await see(p,'校验规则要求复核摘要');
 await capture(p,'search');
 await close(p);
 const upload=async n=>{
  await field(p,'file').setInputFiles({name:'资料'+n+'.txt',mimeType:'text/plain',buffer:Buffer.from('资料版本'+n)});
  if(n===1){
   await dialog(p).locator('fieldset select:not([name])').selectOption(space.id);
   await field(p,'employee_id').selectOption('employee');
  }
  return action(p,'上传','POST','/knowledge/uploads');
 };
 await click(p,'添加资料');
 const file=await upload(1);
 const local='/knowledge/'+file.id;
 await click(p,'资料1.txt');
 await see(p,'资料版本1');
 assert.equal(await dialog(p).getByRole('tab',{name:'检索'}).count(),0);
 await click(p,'上传新版本');
 const updated=await upload(2);
 assert.equal(updated.id,file.id);
 await click(p,'资料2.txt');
 await see(p,'资料版本2');
 await tab(p,'版本记录');
 await see(p,'v2 · 资料2.txt');
 await capture(p,'versions');
 for(const n of [1,2])await download(dialog(p).locator('article').filter({hasText:'v'+n+' ·'}),'下载此版本','资料版本'+n);
 await action(p,'归档','POST',local+'/lifecycle');
 await deny('reader',path+'/links/'+file.link_id+'/download',409);
 await click(p,'资料2.txt');
 await click(p,'删除');
 await action(p,'确认移入回收站','POST',local+'/lifecycle');
 await click(p,'资料2.txt');
 await capture(p,'recycle');
 for(const status of ['archived','active']){
  const restored=await action(p,'恢复','POST',local+'/lifecycle');
  assert.equal(restored.lifecycle,status);
  await click(p,'资料2.txt');
 }
 await see(p,'资料版本2');
 await close(p);
 await click(p,'工作与成果');
 await navigate(p,'工作列表');
 await click(p,'资料分析');
 await click(p,'核验空间');
 await field(p,'query').fill('校验');
 await action(p,'查找资料','POST',doc+'/search');
 await see(p,'找到以下内容');
 await action(p,'同步检索出处','POST','/work-items/'+workId+'/knowledge/refresh');
 await see(p,'来源可用');
 await capture(p,'citation');
 const options=await dialog(p).getByLabel(/选择资料/).locator('option').allTextContents();
 await close(p);
 const reader=await login('reader');
 await navigate(reader,'知识库');
 await click(reader,'外部规范');
 await see(reader,'示例资料中的校验规则');
 assert.equal(await button(reader,'归档').count(),0);
 await download(reader,'下载原文件','示例资料中的校验规则');
 await deny('scoped',path,403);
 await deny('scoped',ref+'/download',403);
 await deny('scoped',doc+'/search',403,{query:'校验'});
 await deny('scoped','/work-items/'+workId+'/knowledge',403);
 await deny('reader','/work-items/'+workId+'/knowledge/refresh',403,{});
 writeFileSync(accessFile,'revoked');
 const [failure]=await Promise.all([reader.waitForResponse(r=>r.url().endsWith('/download')),click(reader,'下载原文件')]);
 assert.equal(failure.status(),502);
 trace.push({label:'下载原文件',role:'reader',status:failure.status(),error:(await failure.json()).error});
 await see(reader,'OBJECT_ACCESS_DENIED');
 assert.equal(await reader.getByText('示例资料中的校验规则').count(),0);
 await capture(reader,'denied');
 await tab(reader,'检索');
 await field(reader,'query').fill('校验');
 const denied=await action(reader,'检索','POST',doc+'/search');
 assert.equal(denied.state,'unavailable');
 assert.deepEqual(denied.items,[]);
 await tab(reader,'内容');
 await see(reader,'资料暂不可读取');
 assert.equal(await reader.getByText('示例资料中的校验规则').count(),0);
 assert.deepEqual(options,['外部规范']);
 trace.push({lookup:options,preview_after_denial:false});
 unlinkSync(accessFile);
 await close(reader);
 await click(reader,'外部规范');
 await see(reader,'示例资料中的校验规则');
 await download(reader,'下载原文件','示例资料中的校验规则');
 writeFileSync(join(output,'actions.json'),JSON.stringify({runtime:'synthetic',browser:browser.version(),trace},null,2)+'\n');
}
try{await run();}finally{await browser.close();}
