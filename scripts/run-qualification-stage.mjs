// Local bridge from the Python qualification runner to validated staging and notice recovery.
// No network, upload or push delivery.
import {stageWithNotice} from "./stage-qualification-notice.mjs";
import {recoverNotices} from "./recover-qualification-notices.mjs";
import {mkdir,open,unlink} from "node:fs/promises";
import {join,resolve} from "node:path";
import {pathToFileURL} from "node:url";
export async function runLocalStage({local=".local",now=Date.now(),enabled=false}={}){
 if(!enabled)return {status:"dry_run"};
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(now));
 const root=join(local,"staged-data"),queue=join(local,"notice-queue"),source=join(local,"qualification",date.replaceAll("-","")+".json");
 await mkdir(local,{recursive:true});
 const lock=join(local,"qualification-stage.lock");
 let handle;
 try{handle=await open(lock,"wx",0o600);}catch(e){if(e.code==="EEXIST")return {status:"locked"};throw e;}
 try{
  const recovery=await recoverNotices({root,queue,now});
  try{return {...await stageWithNotice({source,root,queue,now,allowPublication:true}),recovery};}
  catch(e){if(e.code==="ENOENT")return {status:"source_or_path_missing",recovery};if(e.message==="stale or mismatched replacement")return {status:"unchanged_or_mismatched",recovery};throw e;}
 }finally{await handle.close();await unlink(lock);}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 const args=process.argv.slice(2);
 if(args.some(x=>x!=="--enable-local-stage"))throw Error("unknown argument");
 console.log(JSON.stringify(await runLocalStage({enabled:args.includes("--enable-local-stage")})));
}
