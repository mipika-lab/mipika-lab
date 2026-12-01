import {readQualificationFeed} from "./qualification-feed.mjs";
import {qualificationChange} from "./qualification-updates.mjs";
// Produces a notification candidate, not a delivered notification.
export function qualificationNotice(previous,current,now=Date.now()){
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(now));
 const after=readQualificationFeed(current,date,now);
 if(!previous||!after.meeting_id||current.data_date!==date||previous.data_date!==date)return null;
 const before=readQualificationFeed(previous,date,Date.parse(previous.observed_at));
 if(before.meeting_id!==after.meeting_id||before.venue!==after.venue||Date.parse(before.observed_at)>=Date.parse(after.observed_at))return null;
 const change=qualificationChange(before,after);
 if(!change&&before.remaining===after.remaining)return null;
 const delta=after.q.required_points-before.q.required_points;
 const reason=before.remaining!==after.remaining?"残り走数が変わりました":change.conditions==="eased"?"着順条件が緩和されました":change.conditions==="tightened"?"着順条件が厳しくなりました":"暫定条件が更新されました";
 return {key:[after.meeting_id,date,after.observed_at].join(":"),type:"qualification_change",title:"みぴか 勝負駆け速報",body:reason+"｜暫定"+after.rank+"位・必要"+after.q.required_points+"点（"+(delta>0?"+":"")+delta+"点）",url:"mipika-qualification.html",status:"provisional",observed_at:after.observed_at};
}
