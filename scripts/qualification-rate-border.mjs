import {provisionalBorder} from "./qualification-standings.mjs";
export function rateBorder(feed,rules){
 if(feed?.meeting_verified!==true||feed.roster_identity!=="exact_roster"||rules?.official_verified!==true||rules.eligibility_verified!==true||rules.phase!=="qualification_active"||rules.date!==feed.date||rules.venue!==feed.venue||rules.meeting_title!==feed.meeting_title||!Number.isInteger(rules.slots)||rules.slots<1||!Array.isArray(rules.eligible_registrations)||!Array.isArray(feed.rows))return null;
 const ids=new Set(rules.eligible_registrations);
 if(ids.size!==rules.eligible_registrations.length||[...ids].some(id=>!feed.rows.some(r=>r.registration===id&&!r.excluded)))return null;
 const rows=feed.rows.filter(r=>ids.has(r.registration)&&!r.excluded&&r.starts>0);
 try{return provisionalBorder(rows,rules.slots);}catch{return null;}
}
