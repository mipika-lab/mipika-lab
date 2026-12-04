// Group by official meeting title/day when available; otherwise show estimated usage blocks.
export function groupMotorHistory(rows){
 const groups=[];
 const ordered=rows.slice().sort((a,b)=>a.date.localeCompare(b.date)||a.race-b.race);
 const dayIndex=d=>Date.parse(d+"T00:00:00Z")/86400000;
 const known=r=>typeof r.meeting_title==="string"&&r.meeting_title.trim()&&Number.isInteger(r.meeting_day)&&r.meeting_day>=1;
 for(const r of ordered){
  const g=groups.at(-1),p=g?.rows.at(-1);
  const gap=p?dayIndex(r.date)-dayIndex(p.date):Infinity;
  const same=!!p&&String(r.registration||r.name)===String(p.registration||p.name);
  const both=p&&known(p)&&known(r);
  const boundary=both&&(r.meeting_title.trim()!==p.meeting_title.trim()||r.meeting_day<p.meeting_day||(gap>0&&r.meeting_day===p.meeting_day));
  const join=same&&!boundary&&(both?gap<=Math.max(2,r.meeting_day-p.meeting_day+2):gap<=2);
  if(!join)groups.push({rows:[r],verified:!!known(r),title:known(r)?r.meeting_title:null});
  else{g.rows.push(r);g.verified=g.verified&&!!both;}
 }
 return groups.reverse();
}
export function motorGroupStats(rows){
 const mean=(xs,digits)=>xs.length?(xs.reduce((a,b)=>a+b,0)/xs.length).toFixed(digits):"—";
 const valid=(r,k,min,max)=>typeof r[k]==="number"&&Number.isFinite(r[k])&&r[k]>=min&&r[k]<=max;
 return {st:mean(rows.filter(r=>r.start_status==="normal"&&valid(r,"st",0,1)).map(r=>r.st),2),finish:mean(rows.filter(r=>Number.isInteger(r.finish)&&valid(r,"finish",1,6)).map(r=>r.finish),2),exhibition:mean(rows.filter(r=>valid(r,"exhibition_time",0.01,100)).map(r=>r.exhibition_time),2),rank:mean(rows.filter(r=>valid(r,"exhibition_rank",1,6)).map(r=>r.exhibition_rank),2)};
}
