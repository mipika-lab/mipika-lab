import {readdir,readFile} from "node:fs/promises";
import {join} from "node:path";
import {upcomingMipikaRaces,dueMipikaReminders} from "./mipika-race-alerts.mjs";
import {entryEvent} from "./entry-alerts.mjs";
export function notificationCandidates({programs,deadlines,exhibitions,preferences,deliveredKeys=new Set(),now=Date.now()}){
 const age=now-Date.parse(deadlines?.collected_at);
 if(!Number.isFinite(age)||age<0||age>300000)return [];
 const date=deadlines.date;
 const names=["桐生","戸田","江戸川","平和島","多摩川","浜名湖","蒲郡","常滑","津","三国","びわこ","住之江","尼崎","鳴門","丸亀","児島","宮島","徳山","下関","若松","芦屋","福岡","唐津","大村"];
 const out=dueMipikaReminders(upcomingMipikaRaces(programs,deadlines,now),preferences.minutes||[],deliveredKeys,now).map(r=>({key:r.notification_key,superseded_keys:r.superseded_keys,expires_at:r.deadline_at,title:"みぴか出走通知",body:names[r.venue-1]+" "+r.race+"R｜"+r.lane+"号艇｜締切予定 "+r.deadline,url:r.url}));
 for(const x of exhibitions){
  let e;try{e=entryEvent(x);}catch{continue;}
  const observed=Date.parse(x.observed_at);
  if(!e||e.date!==date||!Number.isFinite(observed)||observed>now||observed<Date.parse(date+"T00:00:00+09:00")||!preferences.venues?.includes(e.venue))continue;
  const v=deadlines.venues?.[String(e.venue)],t=v?.races?.[String(e.race)];
  if(v?.status!=="parsed"||v.cancellation_check_error||!Array.isArray(v.cancelled_races)||v.cancelled_races.includes(e.race)||!/^([01]\d|2[0-3]):[0-5]\d$/.test(t||""))continue;
  const end=Date.parse(date+"T"+t+":00+09:00");
  if(!(end>now&&observed<end)||e.slow_count===null)continue;
  const labels={"entry_change":"進入変更","2_kado":"2カド","3_kado":"3カド","5_kado":"5カド","6_kado":"6カド"};
  const tags=["entry_change",...e.tags.filter(t=>Object.hasOwn(labels,t))];
  for(const tag of tags){
   if(!preferences.types?.includes(tag))continue;
   const key=[date,e.venue,e.race,tag].join(":");
   if(deliveredKeys.has(key)||deliveredKeys.has(e.key+":"+tag)||out.some(o=>o.key===key))continue;
   out.push({key,expires_at:end,title:"展示"+labels[tag]+"通知",body:names[e.venue-1]+" "+e.race+"R｜展示 "+e.order.slice(0,e.slow_count).join("")+"／"+e.order.slice(e.slow_count).join("")+"｜締切予定 "+t,url:"race-detail.html?"+new URLSearchParams({date,venue:String(e.venue),race:String(e.race)})});
  }
 }
 return out;
}
export async function readNotificationInputs(root,date){
 const key=date.replaceAll("-",""),read=async p=>JSON.parse(await readFile(p,"utf8"));
 const deadlines=await read(join(root,"deadlines",key+".json"));
 if(deadlines.date!==date)throw Error("deadline date mismatch");
 const dir=join(root,"programs",key);
 let files=[];try{files=await readdir(dir);}catch(e){if(e.code!=="ENOENT")throw e;}
 const programs=await Promise.all(files.filter(f=>/^\d{2}-\d{2}\.json$/.test(f)).map(f=>read(join(dir,f))));
 let exhibitions=[];try{const d=await read(join(root,"entry-alerts",key+".json"));if(d.schema_version===1&&d.date===date&&Array.isArray(d.entries))exhibitions=d.entries;}catch(e){if(e.code!=="ENOENT")throw e;}
 return {programs,deadlines,exhibitions};
}
