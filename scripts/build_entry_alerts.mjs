// Offline aggregation only. Does not download, publish or send push messages.
import {readFileSync,readdirSync,mkdirSync,writeFileSync,renameSync} from "node:fs";
import {join,dirname} from "node:path";
import {fileURLToPath} from "node:url";
import {entryEvent} from "./entry-alerts.mjs";
export function buildAlerts({date,deadlines,snapshots,now=Date.now()}){
 const midnight=Date.parse(date+"T00:00:00+09:00"),collected=Date.parse(deadlines.collected_at);
 if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!Number.isFinite(midnight)||deadlines.date!==date||!Number.isFinite(collected)||now-collected<0||now-collected>900000||now<midnight||now>=midnight+86400000)throw Error("invalid or stale deadlines");
 const latest=new Map();
 for(const d of snapshots){
  if(d.schema_version!==1||d.date!==date||d.source!=="official_pre_race"||!Number.isInteger(d.venue)||d.venue<1||d.venue>24||!Number.isInteger(d.race)||d.race<1||d.race>12)continue;
  const v=deadlines.venues?.[String(d.venue)],t=v?.races?.[String(d.race)],observed=Date.parse(d.observed_at);
  if(v?.status!=="parsed"||v.cancellation_check_error||!Array.isArray(v.cancelled_races)||v.cancelled_races.includes(d.race)||!/^([01]\d|2[0-3]):[0-5]\d$/.test(t||""))continue;
  const deadline=Date.parse(date+"T"+t+":00+09:00");
  if(!Number.isFinite(observed)||observed<midnight||observed>now||observed>=deadline||now>=deadline)continue;
  const key=d.venue+":"+d.race;
  if(!latest.has(key)||observed>Date.parse(latest.get(key).observed_at))latest.set(key,d);
 }
 const entries=[];
 for(const d of latest.values()){
  const e=d.entry;if(!e||!["order_only","verified"].includes(e.status))continue;
  const row={date,venue:d.venue,race:d.race,source:"official_exhibition",observed_at:d.observed_at,order:e.order,slow_count:e.status==="verified"?e.slow_count:null};
  try{if(entryEvent(row))entries.push(row);}catch{}
 }
 return {schema_version:1,date,entries:entries.sort((a,b)=>a.venue-b.venue||a.race-b.race)};
}
if(process.argv[1]&&fileURLToPath(import.meta.url)===process.argv[1]){
 const [date,deadlineFile,inputDir,outputFile]=process.argv.slice(2);
 if(!outputFile)throw Error("Usage: node scripts/build_entry_alerts.mjs YYYY-MM-DD deadlines.json exhibition-directory output.json");
 const deadlines=JSON.parse(readFileSync(deadlineFile,"utf8"));
 const snapshots=readdirSync(inputDir).filter(n=>/^\d{2}-\d{2}\.json$/.test(n)).map(n=>JSON.parse(readFileSync(join(inputDir,n),"utf8")));
 const output=buildAlerts({date,deadlines,snapshots});
 mkdirSync(dirname(outputFile),{recursive:true});writeFileSync(outputFile+".tmp",JSON.stringify(output,null,2)+"\n");renameSync(outputFile+".tmp",outputFile);
 console.log("Special entry events:",output.entries.length);
}
