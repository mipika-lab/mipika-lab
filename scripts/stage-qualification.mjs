// Stage a validated local snapshot for deployment. No upload or Git commit.
import {readFile,mkdir,writeFile,rename,unlink} from "node:fs/promises";
import {join} from "node:path";
import {randomUUID} from "node:crypto";
import {readQualificationFeed} from "./qualification-feed.mjs";
export async function stageQualification({source,root,now=Date.now(),allowPublication=false}){
 if(!allowPublication)return "dry_run";
 const date=new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(now));
 const data=JSON.parse(await readFile(source,"utf8"));
 const validated=readQualificationFeed(data,date,now);
 if(!validated.meeting_id||data.data_date!==date)throw Error("missing current meeting identity");
 const dir=join(root,"qualification");
 await mkdir(dir,{recursive:true});
 const target=join(dir,date.replaceAll("-","")+".json");
 let old;
 try{old=JSON.parse(await readFile(target,"utf8"));}catch(e){if(e.code!=="ENOENT")throw e;}
 if(old&&(old.meeting_id!==data.meeting_id||Date.parse(old.observed_at)>=Date.parse(data.observed_at)))throw Error("stale or mismatched replacement");
 const tmp=target+"."+randomUUID()+".tmp";
 try{await writeFile(tmp,JSON.stringify(data,null,2)+"\n",{flag:"wx"});await rename(tmp,target);}finally{await unlink(tmp).catch(e=>{if(e.code!=="ENOENT")throw e;});}
 return target;
}
