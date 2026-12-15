type ReviewItem={
 state:string; version:number; round_number:number; read_only:boolean;
 metadata:{completion:string}|null;
 run_id:string|null;
 evidence:{run_id:string;artifacts:unknown[]}|null;
 decision:{decision:string}|null;
};

export function reviewStep(row:ReviewItem){
 if(row.read_only||row.metadata?.completion!=='manual'||!row.run_id||
    row.evidence?.run_id!==row.run_id||!row.evidence.artifacts.length)return null;
 if(row.state==='awaiting_confirmation'&&!row.decision)return 'confirm';
 if(row.state==='needs_revision'&&row.decision?.decision==='reject')return 'rework';
 return null;
}

// The caller adds expected_version from this same detail response.
export function reviewRequest(row:ReviewItem,choice:string,text:string){
 const action=reviewStep(row);
 const value=text.trim();
 if(!value)return null;
 if(action==='confirm'&&(choice==='accept'||choice==='reject')&&value.length<=4000){
  return {action,body:{decision:choice,note:value}};
 }
 if(action==='rework'&&choice==='rework'&&value.length<=8000){
  return {action,body:{key:`rework-${row.round_number+1}-v${row.version}`,goal:value}};
 }
 return null;
}
