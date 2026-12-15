import {useEffect,useState} from 'react';

type Work={id:string;state:string;version:number;round_number:number;run_id:string|null};
type History={
  takeovers:{round_number:number;request:{reason:string;operator:string};status:string;run_state:string}[];
  approvals:{round_number:number;id:string;tool_id:string;approval_state:string;approver:string|null;expired:boolean;observed_at:number}[];
  approval_observations:{round_number:number;state:string;partial?:boolean}[];
};
type Question={round_number:number;work_version:number;question_id:string;status:string;prompt:string;can_reply:boolean;
  key?:string;expected_version?:number;receipt_id?:string;runtime_state:string|null;expires_at:number|null};
type Props={api:<T>(path:string)=>Promise<T>;row:Work;en:boolean;busy:boolean;writable:boolean;
  act:(path:string,body?:Record<string,unknown>)=>Promise<void>;dirty:(value:boolean)=>void};

export default function WorkHelp({api,row,en,busy,writable,act,dirty}:Props){
  const [history,setHistory]=useState<History>();
  const [questions,setQuestions]=useState<Question[]>();
  const [total,setTotal]=useState(0);
  const [update,setUpdate]=useState(0);
  const [error,setError]=useState('');
  const [key]=useState(()=>crypto.randomUUID());
  const t=(zh:string,english:string)=>en?english:zh;
  const round=(n:number)=>t(`第${n}轮`,`Round ${n}`);
  const labels:Record<string,string>={pending:'待处理',owned:'人工已接管',handed_back:'已归还',cancelled:'已取消',
    waiting_input:'等待输入或工具',queued:'已排队',running:'执行中',succeeded:'执行成功',failed:'执行失败',approved:'已批准',
    denied:'已拒绝',consumed:'已使用',not_dispatched:'尚未派发'};
  const label=(s:string)=>en?s:labels[s]||s;
  const path='/work-items/'+row.id;
  useEffect(()=>{
    if(busy)return;
    let live=true;
    function fail(e:Error){
      if(!live)return;
      setError(e.message);
      if(e.message==='DEPARTMENT_ACCESS_DENIED'){setHistory(undefined);setQuestions(undefined);}
    }
    void api<History>(path+'/interventions').then(data=>{if(live)setHistory(data);}).catch(fail);
    void api<{items:Question[];total:number}>('/questions?status=all&limit=100&work_id='+encodeURIComponent(row.id))
      .then(data=>{if(live){setQuestions(data.items);setTotal(data.total);}}).catch(e=>{if(live)setQuestions(undefined);fail(e);});
    return()=>{live=false;};
  },[api,path,row.id,busy,update]);
  return <div className="work-help">
    <section>
      <div className="non1-actions"><h3>{round(row.round_number)} · {t('员工求助','Employee questions')}</h3>
        <button disabled={busy} onClick={()=>{setError('');setUpdate(n=>n+1);}}>{t('核实进度','Check progress')}</button></div>
      {error&&<p role="alert">{error==='QUESTION_SDK_REQUIRED'?t('请升级执行服务客户端以查看求助。','Upgrade the runtime SDK to see questions.'):error}</p>}
      {questions?.length===0&&<p className="wb-muted">{t('暂无求助记录。','No questions recorded.')}</p>}
      {questions&&questions.length<total&&<p>{t('当前显示待处理及最近的 100 条记录。','Showing up to 100 pending and recent records.')}</p>}
      {questions?.map(q=><article key={q.round_number+'-'+q.question_id}>
        <p><strong>{round(q.round_number)} · {q.prompt}</strong></p>
        {q.receipt_id?<><p>{t('回复已接收','Reply received')} · {q.runtime_state?label(q.runtime_state):t('请查看执行历史','See run history')}</p>
          <small>{t('回执','Receipt')} · {q.receipt_id}</small>
          <p className="wb-muted">{t('回执仅确认收到回复。请在工作与成果中更新执行状态并核对结果。','The receipt confirms delivery only. Refresh the work and verify results separately.')}</p></>:<>
          {q.status==='unconfirmed'?<p role="status">{t('回执待核实，请由原回复人按原内容重试。','Receipt pending. The original sender may retry the same answer.')}</p>:
           q.expires_at&&<small>{t('截止时间','Expires')} · {new Date(q.expires_at*1000).toLocaleString()}</small>}
          {writable&&q.can_reply&&<form className="non1-form" onChange={()=>dirty(true)} onSubmit={e=>{
            e.preventDefault();
            void act('questions/'+encodeURIComponent(q.question_id)+'/reply',
              {key:q.key||key,expected_version:q.expected_version??q.work_version,round_number:q.round_number,answer:new FormData(e.currentTarget).get('answer')});
          }}>
            <label>{t('回复内容','Answer')}<textarea name="answer" rows={2} maxLength={4000} required/></label>
            <button className="wb-primary" disabled={busy||q.work_version!==row.version}>{t('发送回复','Send reply')}</button>
          </form>}
        </>}
      </article>)}
    </section>
    <section><h3>{t('工具审批记录','Tool approval facts')}</h3>
      <p className="wb-muted">{t('审批由独立审批人在执行服务中完成。','An independent approver decides in the runtime.')}</p>
      {history?.approval_observations.map(o=><p key={o.round_number}>{round(o.round_number)} · {o.state==='unavailable'?t('同步失败，记录可能已过期','Sync failed. Records may be stale'):o.partial?t('仅部分记录','Partial results'):t('已同步','Synchronized')}</p>)}
      {history?.approvals.map(a=><p key={a.round_number+'-'+a.id}>{round(a.round_number)} · {a.tool_id} · {label(a.approval_state)} {a.approver} {a.expired&&t('已过期','Expired')} · {new Date(a.observed_at*1000).toLocaleString()}</p>)}
      {writable&&row.run_id&&<button disabled={busy} onClick={()=>void act('approvals/refresh')}>{t('同步审批记录','Sync approval facts')}</button>}
    </section>
    <section><h3>{t('接管与归还','Takeover and handback')}</h3>
      {history?.takeovers.map(x=><p key={x.round_number}>{round(x.round_number)} · {label(x.status)} · {label(x.run_state)} · {x.request.operator} · {x.request.reason}</p>)}
      {writable&&['bound','running','execution_failed','awaiting_confirmation','needs_revision'].includes(row.state)&&
        <form className="non1-form" onChange={()=>dirty(true)} onSubmit={e=>{e.preventDefault();void act('takeover',{key,reason:new FormData(e.currentTarget).get('reason')});}}>
          <p>{t('接管会请求停止旧执行。核实停止后方可归还。','Taking over requests cancellation. Verify the previous run has stopped before handback.')}</p>
          <label>{t('接管理由','Reason for takeover')}<textarea rows={2} name="reason" required maxLength={4000}/></label>
          <button disabled={busy}>{t('请求接管','Request takeover')}</button>
        </form>}
      {writable&&row.state==='takeover_pending'&&<button disabled={busy} onClick={()=>void act('takeover/reconcile')}>{t('核实旧执行','Check previous run')}</button>}
      {writable&&row.state==='human_owned'&&<form className="non1-form" onChange={()=>dirty(true)} onSubmit={e=>{
        e.preventDefault();const fields=new FormData(e.currentTarget);void act('handback',{key,note:fields.get('note'),goal:fields.get('goal')});
      }}>
        <label>{t('处理说明','Handling note')}<textarea rows={2} name="note" required maxLength={4000}/></label>
        <label>{t('下一轮目标','Goal for next round')}<textarea rows={2} name="goal" required maxLength={8000}/></label>
        <p>{t('归还后请在工作与成果中单独开始执行。','After handback, start the next run separately from Work & results.')}</p>
        <button disabled={busy}>{t('归还员工','Hand back')}</button>
      </form>}
    </section>
  </div>;
}
