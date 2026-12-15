import {eventContext} from './workEvents';

type Props={
 en:boolean;
 manage:boolean;
 workId:string;
 creator?:string;
 rounds:{round_number:number;run_id:string|null}[];
 events:{sequence:number;kind:string;created:number;details:Record<string,unknown>}[];
};

export default function WorkEventList({en,manage,workId,creator,rounds,events}:Props){
 return <div className="work-events">
  <p>{en?'Work ID':'工作编号'} · <code>{workId}</code></p>
  {!events.length&&<p>{en?'No events recorded.':'暂无事件记录。'}</p>}
  {events.map(event=>{
   const {round,run,actor}=eventContext(event,rounds,manage,creator);
   return <article key={event.sequence}>
    <p><strong>{event.kind}</strong> · <time>{new Date(event.created*1000).toLocaleString()}</time>
     {actor&&<span> · {en?'Operator':'操作人'} {actor}</span>}</p>
    {round&&<p className="wb-muted">{en?`Round ${round}`:`第${round}轮`}
     {run&&<> · {en?'Round run':'本轮执行'} <code>{run}</code></>}</p>}
   </article>;
  })}
 </div>;
}
