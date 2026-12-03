// Single-device transport. Subscription and VAPID private key must come from secrets.
import {createHash} from "node:crypto";
import {readFile,writeFile,rename,mkdir} from "node:fs/promises";
import {dirname} from "node:path";
import {notificationCandidates,readNotificationInputs} from "./push-notification-candidates.mjs";
export async function deliverCandidates(candidates,{send,delivered,save,clock=Date.now}){
 let count=0;
 for(const c of candidates){
  if(delivered.has(c.key))continue;
  const ttl=Math.floor((c.expires_at-clock())/1000);
  if(ttl<=0)continue;
  const tag=createHash("sha256").update(c.key).digest("hex").slice(0,32);
  await send(JSON.stringify({title:c.title,body:c.body,url:c.url,tag}),{TTL:ttl,topic:tag});
  delivered.add(c.key);
  for(const k of c.superseded_keys||[])delivered.add(k);
  await save(delivered);
  count++;
 }
 return count;
}
async function main(){
 const {VAPID_PUBLIC_KEY,VAPID_PRIVATE_KEY,VAPID_SUBJECT,PUSH_SUBSCRIPTION_JSON,PUSH_PREFERENCES_JSON}=process.env;
 if(!VAPID_PUBLIC_KEY||!VAPID_PRIVATE_KEY||!VAPID_SUBJECT||!PUSH_SUBSCRIPTION_JSON){console.log("Push transport not configured; skipped");return;}
 const webpush=(await import("web-push")).default;
 const subscription=JSON.parse(PUSH_SUBSCRIPTION_JSON);
 const preferences=JSON.parse(PUSH_PREFERENCES_JSON||'{"minutes":[10],"types":["3_kado"],"venues":[]}');
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
 const path=process.env.PUSH_STATE_FILE;
 if(!path)throw Error("state path required");
 let prior=[];try{prior=JSON.parse(await readFile(path,"utf8"));}catch(e){if(e.code!=="ENOENT")throw e;}
 if(!Array.isArray(prior)||prior.some(k=>typeof k!=="string"))throw Error("invalid delivery state");
 const delivered=new Set(prior.filter(k=>k.startsWith(date+":")));
 const inputs=await readNotificationInputs("data",date);
 const candidates=notificationCandidates({...inputs,preferences,deliveredKeys:delivered});
 webpush.setVapidDetails(VAPID_SUBJECT,VAPID_PUBLIC_KEY,VAPID_PRIVATE_KEY);
 const count=await deliverCandidates(candidates,{delivered,send:(payload,options)=>webpush.sendNotification(subscription,payload,options),save:async keys=>{await mkdir(dirname(path),{recursive:true});await writeFile(path+".tmp",JSON.stringify([...keys]));await rename(path+".tmp",path);}});
 console.log("Push service accepted "+count+" messages");
}
if(process.argv[1]&&import.meta.url===new URL("file:"+process.argv[1]).href)main().catch(()=>{console.error("Push transport failed; verify configuration and delivery state");process.exitCode=1;});
