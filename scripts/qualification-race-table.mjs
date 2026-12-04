import {provisionalBorder} from "./qualification-standings.mjs";
import {qualification} from "./qualification.mjs";
// Conservative bounds: ties count against the racer, and each rival may
// independently achieve its maximum. This can overstate risk, never certify
// a safe position based merely on the current provisional cutoff.
function validTables(t){return Array.isArray(t)&&t.length<=4&&t.every(a=>Array.isArray(a)&&a.length===6&&a.every(x=>Number.isInteger(x)&&x>=0&&x<=99)&&a.every((x,i)=>i===0||a[i-1]>=x));}
function finishCondition(d,r,tables,b){
 if(d.qualification_final_day!==true||!validTables(tables)||tables.length===0||b.border_rate<0||b.border_rate>99)return null;
 const rivals=d.rows.filter(x=>!x.excluded&&x.registration!==r.registration);
 const verified=d.remaining_schedule_verified===true&&d.tie_rules_verified===true&&rivals.every(x=>validTables(d.remaining_score_tables?.[String(x.registration)])&&x.starts+d.remaining_score_tables[String(x.registration)].length>0);
 function safe(total){
  if(!verified)return false;
  const p=r.points+total,n=r.starts+tables.length;
  return rivals.filter(x=>{const t=d.remaining_score_tables[String(x.registration)];return (x.points+t.reduce((a,v)=>a+Math.max(...v),0))*n>=p*(x.starts+t.length);}).length<d.slots;
 }
 const q=qualification({points:r.points,starts:r.starts,remaining:tables.length,threshold:b.border_rate.toFixed(2),scoreTables:tables,exactBorder:{points:b.border_points,starts:b.border_starts}});
 if(tables.length===1){
  const secure=tables[0].map((p,i)=>safe(p)?i+1:0).filter(Boolean);
  if(secure.length){const f=Math.max(...secure);return f===6?"6着OK":f===1?"1着条件":f+"着以上";}
  const possible=q.combinations.map(x=>x.finishes[0]);
  if(!possible.length)return "到達不可（想定）";
  const f=Math.max(...possible);return (f===6?"6着OK":f===1?"1着条件":f+"着以上")+"（想定）";
 }
 if(tables.length===2){
  const parts=[];
  for(let i=0;i<6;i++){
   const secured=tables[1].map((p,j)=>safe(tables[0][i]+p)?j+1:0).filter(Boolean);
   const possible=q.combinations.filter(x=>x.finishes[0]===i+1).map(x=>x.finishes[1]);
   const f=Math.max(0,...(secured.length?secured:possible));
   if(f)parts.push((i+1)+"着→"+f+"着以内"+(secured.length?"":"（想定）"));
  }
  return parts.length?parts.join("／"):"到達不可（想定）";
 }
 return "残り"+tables.length+"走・必要"+q.required_points+"点（想定）";
}
export function raceStandings(d,{date,venue,entries,now=Date.now()}){
 const stamp=Date.parse(d?.observed_at),midnight=Date.parse(date+"T00:00:00+09:00");
 if(d?.schema_version!==1||d.date!==date||d.venue!==venue||d.source!=="official_standings"||d.complete!==true||d.rules_verified!==true||!d.meeting_id||!Number.isFinite(stamp)||!Number.isFinite(midnight)||stamp<midnight||now>=midnight+86400000||stamp>now||now-stamp>300000)throw Error("unverified standings");
 if(!Array.isArray(d.rows)||d.rows.some(r=>!r||typeof r.excluded!=="boolean"||!Number.isInteger(r.registration)||r.registration<1000||r.registration>9999||(!r.excluded&&(!Number.isSafeInteger(r.points)||!Number.isInteger(r.starts)||r.starts<0||r.starts>30||Math.abs(r.points)>1000||(r.starts===0&&r.points!==0))))||new Set(d.rows.map(r=>r.registration)).size!==d.rows.length)throw Error("invalid standings");
 const eligible=d.rows.filter(r=>!r.excluded&&r.starts>0);
 const b=provisionalBorder(d.rows.filter(r=>r.excluded||r.starts>0),d.slots);
 return {border:b?.border_rate??null,tie:b?.cutoff_tie??false,slots:d.slots,observed_at:d.observed_at,rows:entries.map(e=>{
 const r=d.rows.find(x=>String(x.registration)===String(e.registration));
 if(!r)return {lane:e.lane};
 if(r.excluded)return {lane:e.lane,excluded:true};
 if(r.starts===0)return {lane:e.lane,rate:null,rank:null,starts:0,need:null,condition:null};
 const rank=1+eligible.filter(x=>x.points*r.starts>r.points*x.starts).length;
 const tables=d.remaining_score_tables?.[String(r.registration)]??(r.registration===5264?d.favorite_score_tables:null);
 let need=null;
 if(b&&Array.isArray(tables)&&tables.length<=4&&b.border_rate>=0&&b.border_rate<=99){
 try{need=qualification({points:r.points,starts:r.starts,remaining:tables.length,threshold:b.border_rate.toFixed(2),scoreTables:tables,exactBorder:{points:b.border_points,starts:b.border_starts}}).required_points;}catch{}
 }
 let condition=null;try{condition=b?finishCondition(d,r,tables,b):null;}catch{}
 return {lane:e.lane,rate:r.points/r.starts,starts:r.starts,rank,need,condition};
 })};
}
