// Favorite racer race detection. Local only; no push delivery.
export function mipikaRaces(programs,date){
 const races=new Map();
 for(const p of programs){
  if(p?.schema_version!==1||p.date!==date||!Number.isInteger(p.venue)||p.venue<1||p.venue>24||!Number.isInteger(p.race)||p.race<1||p.race>12||!Array.isArray(p.entries)||p.entries.length!==6)continue;
  if(new Set(p.entries.map(e=>e?.lane)).size!==6||!p.entries.every(e=>Number.isInteger(e?.lane)&&e.lane>=1&&e.lane<=6))continue;
  const entries=p.entries.filter(e=>String(e.registration)==="5264");
  if(entries.length!==1)continue;
  const key=[date,p.venue,p.race].join(":");
  races.set(key,{key,date,venue:p.venue,race:p.race,lane:entries[0].lane,registration:5264});
 }
 return [...races.values()].sort((a,b)=>a.venue-b.venue||a.race-b.race);
}
export function upcomingMipikaRaces(programs,deadlines,now=Date.now()){
 const date=deadlines.date;
 const collected=Date.parse(deadlines.collected_at);
 if(!Number.isFinite(collected)||now-collected<0||now-collected>300000)return [];
 return mipikaRaces(programs,date).flatMap(r=>{
  const v=deadlines.venues?.[String(r.venue)],t=v?.races?.[String(r.race)];
  if(v?.status!=="parsed"||v.cancellation_check_error||!Array.isArray(v.cancelled_races)||v.cancelled_races.includes(r.race)||!/^([01]\d|2[0-3]):[0-5]\d$/.test(t||""))return [];
  const deadline=Date.parse(date+"T"+t+":00+09:00");
  if(!Number.isFinite(deadline)||deadline<=now)return [];
  return [{...r,deadline:t,deadline_at:deadline,url:"race-detail.html?"+new URLSearchParams({date,venue:String(r.venue),race:String(r.race)})}];
 });
}
