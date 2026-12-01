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

 // At most one pending reminder per race per pass. Persist keys only after delivery.
 // A changed deadline does not repeat a previously delivered threshold.
export function dueMipikaReminders(races,enabledMinutes,deliveredKeys,now=Date.now()){
 const minutes=[...new Set(enabledMinutes)].filter(n=>[30,10,5].includes(n)).sort((a,b)=>a-b);
 const out=[];
 for(const r of races){
  if(r.registration!==5264||!Number.isFinite(r.deadline_at))continue;
  const remaining=(r.deadline_at-now)/60000;
  if(remaining<=0)continue;
  const threshold=minutes.find(n=>remaining<=n);
  if(threshold===undefined)continue;
  const key=r.key+":deadline:"+threshold;
  if(deliveredKeys.has(key))continue;
  // Suppress obsolete earlier reminders when the first check is late.
  out.push({...r,notification_key:key,threshold_minutes:threshold,remaining_minutes:Math.ceil(remaining),
   superseded_keys:minutes.filter(n=>n>threshold).map(n=>r.key+":deadline:"+n)});
 }
 return out;
}
