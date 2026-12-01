// Recover prepared notification candidates only when the exact staged snapshot is present.
// This never sends notifications. Run with exclusive access to the staging queue.
import {readdir,readFile,writeFile,rename,unlink} from "node:fs/promises";
import {join} from "node:path";
import {createHash,randomUUID} from "node:crypto";
import {readQualificationFeed} from "./qualification-feed.mjs";
export async function recoverNotices({root,queue,now=Date.now()}){
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(now));
 let files;
 try{files=await readdir(queue);}catch(e){if(e.code==="ENOENT")return {recovered:0};throw e;}
 let recovered=0;
 for(const name of files.filter(x=>/^[a-f0-9]{64}\.json$/.test(x))){
  const path=join(queue,name),n=JSON.parse(await readFile(path,"utf8"));
  if(n.delivery_status!=="prepared"||typeof n.snapshot_hash!=="string")continue;
  const age=now-Date.parse(n.observed_at);
  if(!Number.isFinite(age)||age<0||age>300000)continue;
  let raw;
  try{raw=await readFile(join(root,"qualification",date.replaceAll("-","")+".json"),"utf8");}catch(e){if(e.code==="ENOENT")continue;throw e;}
  const data=JSON.parse(raw),f=readQualificationFeed(data,date,now);
  if(createHash("sha256").update(JSON.stringify(data)).digest("hex")!==n.snapshot_hash||f.observed_at!==n.observed_at||n.key!==[f.meeting_id,date,f.observed_at].join(":")||name!==createHash("sha256").update(n.key).digest("hex")+".json")continue;
  const tmp=path+"."+randomUUID()+".tmp";
  try{await writeFile(tmp,JSON.stringify({...n,delivery_status:"pending"},null,2)+"\n",{flag:"wx"});await rename(tmp,path);recovered++;}finally{await unlink(tmp).catch(e=>{if(e.code!=="ENOENT")throw e;});}
 }
 return {recovered};
}
