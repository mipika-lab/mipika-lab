import {provisionalBorder} from "./qualification-standings.mjs";
import {qualification} from "./qualification.mjs";
export function raceStandings(d,{date,venue,entries,now=Date.now()}){
 const stamp=Date.parse(d?.observed_at),midnight=Date.parse(date+"T00:00:00+09:00");
 if(d?.schema_version!==1||d.date!==date||d.venue!==venue||d.source!=="official_standings"||d.complete!==true||d.rules_verified!==true||!d.meeting_id||!Number.isFinite(stamp)||!Number.isFinite(midnight)||stamp<midnight||now>=midnight+86400000||stamp>now||now-stamp>300000)throw Error("unverified standings");
 const b=provisionalBorder(d.rows,d.slots);
 if(!b)throw Error("border unavailable");
 const eligible=d.rows.filter(r=>!r.excluded);
 return {border:b.border_rate,tie:b.cutoff_tie,slots:b.slots,observed_at:d.observed_at,rows:entries.map(e=>{
 const r=d.rows.find(x=>String(x.registration)===String(e.registration));
 if(!r)return {lane:e.lane};
 if(r.excluded)return {lane:e.lane,excluded:true};
 const rank=1+eligible.filter(x=>x.points*r.starts>r.points*x.starts).length;
 const tables=d.remaining_score_tables?.[String(r.registration)]??(r.registration===5264?d.favorite_score_tables:null);
 let need=null;
 if(Array.isArray(tables)&&tables.length<=4&&b.border_rate>=0&&b.border_rate<=99){
 try{need=qualification({points:r.points,starts:r.starts,remaining:tables.length,threshold:b.border_rate.toFixed(2),scoreTables:tables,exactBorder:{points:b.border_points,starts:b.border_starts}}).required_points;}catch{}
 }
 return {lane:e.lane,rate:r.points/r.starts,rank,need};
 })};
}
