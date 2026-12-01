// Generate a durable local notification candidate before staging; no push delivery.
import {readFile,mkdir,writeFile,rename,unlink} from "node:fs/promises";
import {join} from "node:path";
import {randomUUID,createHash} from "node:crypto";
import {qualificationNotice} from "./qualification-notice.mjs";
import {recoverNotices} from "./recover-qualification-notices.mjs";
import {stageQualification} from "./stage-qualification.mjs";
export async function stageWithNotice({source,root,queue,now=Date.now(),allowPublication=false}){
 if(!allowPublication)return {status:"dry_run"};
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(now));
 const current=JSON.parse(await readFile(source,"utf8"));
 const target=join(root,"qualification",date.replaceAll("-","")+".json");
 let old=null;
 try{old=JSON.parse(await readFile(target,"utf8"));}catch(e){if(e.code!=="ENOENT")throw e;}
 await recoverNotices({root,queue,now});
 const notice=qualificationNotice(old,current,now);
 const snapshot_hash=createHash("sha256").update(JSON.stringify(current)).digest("hex");
 // Serialize the staging and queue operations in the caller. A candidate is not a sent message.
 // Persist an undeliverable prepared candidate before staging so a queue failure cannot lose the change.
 let staged=target;
 let candidate=null;
 if(notice){
  await mkdir(queue,{recursive:true});
  candidate=join(queue,createHash("sha256").update(notice.key).digest("hex")+".json");
  const tmp=candidate+"."+randomUUID()+".tmp";
  try{await writeFile(tmp,JSON.stringify({...notice,snapshot_hash,delivery_status:"prepared"},null,2)+"\n",{flag:"wx"});await rename(tmp,candidate);}finally{await unlink(tmp).catch(e=>{if(e.code!=="ENOENT")throw e;});}
 }
 staged=await stageQualification({source,root,now,allowPublication:true});
 if(candidate){
  const tmp=candidate+"."+randomUUID()+".tmp";
  try{await writeFile(tmp,JSON.stringify({...notice,snapshot_hash,delivery_status:"pending"},null,2)+"\n",{flag:"wx"});await rename(tmp,candidate);}finally{await unlink(tmp).catch(e=>{if(e.code!=="ENOENT")throw e;});}
 }
 return {status:"staged",target:staged,candidate};
}
