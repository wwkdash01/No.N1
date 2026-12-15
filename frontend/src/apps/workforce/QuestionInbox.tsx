import {useEffect,useState} from 'react';

type Page={items:{work_id:string;round_number:number;question_id:string;prompt:string;can_reply:boolean}[];
  offset:number;limit:number;total:number};

export default function QuestionInbox({api,en,open}:{api:<T>(path:string)=>Promise<T>;en:boolean;open:(id:string)=>void}){
  const t=(zh:string,english:string)=>en?english:zh;
  const [page,setPage]=useState<Page>();
  const [offset,setOffset]=useState(0);
  const [error,setError]=useState('');
  useEffect(()=>{
    let live=true;
    void api<Page>('/questions?status=open&limit=10&offset='+offset).then(data=>{if(live)setPage(data);})
      .catch(e=>{if(live){setPage(undefined);setError(e.message);}});
    return()=>{live=false;};
  },[api,offset]);
  function move(n:number){setPage(undefined);setError('');setOffset(n);}
  return <section className="wb-card work-help" aria-live="polite">
    <h3>{t('待回复','Pending questions')} {page&&` · ${page.total}`}</h3>
    {error?<p role="alert">{error==='QUESTION_SDK_REQUIRED'?t('请升级执行服务客户端以查看求助。','Upgrade the runtime SDK to see questions.'):error}</p>:
     !page?<p>{t('正在核实…','Checking…')}</p>:<>
      {page.total===0&&<p className="wb-muted">{t('目前没有待回复的问题。','No pending questions.')}</p>}
      {page.items.map(item=><article className="work-row" key={item.work_id+'-'+item.question_id}>
        <div><strong>{item.prompt}</strong><p>{item.work_id} · {t('第','Round ')}{item.round_number}{t('轮','')}</p></div>
        <button onClick={()=>open(item.work_id)}>{item.can_reply?t('查看并回复','View and reply'):t('查看问题','View question')}</button>
      </article>)}
      {(offset>0||page.total>page.limit)&&<div className="non1-actions">
        <button disabled={!offset} onClick={()=>move(offset-page.limit)}>{t('上一页','Previous')}</button>
        <button disabled={offset+page.limit>=page.total} onClick={()=>move(offset+page.limit)}>{t('下一页','Next')}</button>
      </div>}
    </>}
  </section>;
}
