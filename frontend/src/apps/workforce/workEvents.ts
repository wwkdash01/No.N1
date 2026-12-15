type Event={kind:string;details:Record<string,unknown>};
type Round={round_number:number;run_id:string|null};
const actorEvents=new Set(['application.assigned','application.dispatched','application.rework-requested',
 'application.retry-requested','application.approval-submitted','human_decision']);
const operatorEvents=new Set(['takeover_requested','takeover_confirmed','takeover_waiting','handed_back','question_answered']);

export function eventContext(event:Event,rounds:Round[],manage:boolean,creator?:string){
 const {kind,details}=event;
 // Approval history may be synchronized while another round is current.
 const number=kind==='approval_observed'?details.source_round:details.round_number;
 const round=typeof number==='number'&&Number.isSafeInteger(number)&&number>0?number:null;
 const match=rounds.find(r=>r.round_number===round);
 const run=match?.run_id&&(details.run_id===undefined||details.run_id===match.run_id)?match.run_id:null;
 const value=kind==='created'?creator:actorEvents.has(kind)?details.actor:operatorEvents.has(kind)?details.operator:null;
 const actor=manage&&typeof value==='string'&&value.trim()?value:null;
 return {round,run,actor};
}
