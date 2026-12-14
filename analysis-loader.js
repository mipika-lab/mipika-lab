// Opt-in reader for isolated selective-analysis snapshots. Legacy is the default.
(function(root){
"use strict";
const cache=new Map();
const compressedChunks=false;
const isObject=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
async function json(url,options){const r=await fetch(url,options);if(!r.ok)throw Error("analysis HTTP "+r.status);return r.json();}
async function chunk(base,id){
 if(!/^[a-f0-9]{64}$/.test(id))throw Error("invalid chunk id");
 const url=base+"chunks/"+id+".json"+(compressedChunks?".gz":"");
 if(!cache.has(url)){
   const pending=(async()=>{
     const r=await fetch(url,{cache:"force-cache",signal:AbortSignal.timeout(8000)});
     if(!r.ok)throw Error("chunk unavailable");
     let raw=await r.arrayBuffer();
     const bytes=new Uint8Array(raw);
     if(compressedChunks&&bytes[0]===31&&bytes[1]===139){
       if(typeof DecompressionStream!=="function")throw Error("gzip decoding unavailable");
       raw=await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
     }
     const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",raw)),b=>b.toString(16).padStart(2,"0")).join("");
     if(hash!==id)throw Error("chunk integrity mismatch");
     return JSON.parse(new TextDecoder().decode(raw));
   })();
   cache.set(url,pending);
   pending.catch(()=>{if(cache.get(url)===pending)cache.delete(url);});
   if(cache.size>96)cache.delete(cache.keys().next().value);
 }
 return cache.get(url);
}
function valid(doc,ctx){
 if(!isObject(doc)||doc.schema_version!==1||doc.date!==ctx.date||doc.venue!==ctx.venue||doc.race!==ctx.race||!Array.isArray(doc.entries)||doc.entries.length!==6||new Set(doc.entries.map(x=>x.lane)).size!==6)throw Error("analysis identity mismatch");
 if(doc.entries.some(e=>!Number.isInteger(e.lane)||e.lane<1||e.lane>6||!/^\d{4}$/.test(String(e.registration))))throw Error("invalid analysis entry");
 if(ctx.entries&&ctx.entries.some(e=>!doc.entries.some(x=>x.lane===e.lane&&String(x.registration)===String(e.registration)&&x.motor_number===e.motor_number)))throw Error("program mismatch");
 return doc;
}
async function read(ctx,opt={}){
 if(!/^\d{4}-\d{2}-\d{2}$/.test(ctx.date)||!Number.isInteger(ctx.venue)||ctx.venue<1||ctx.venue>24||!Number.isInteger(ctx.race)||ctx.race<1||ctx.race>12)throw Error("invalid race");
 const prefix=opt.prefix==="\u002e\u002e/"?"../":"./";
 const suffix=ctx.date.replaceAll("-","")+"/"+String(ctx.venue).padStart(2,"0")+"-"+String(ctx.race).padStart(2,"0")+".json";
 if(opt.enabled){
   try{
     const base=prefix+"data/analysis-selective/";
     const packed=await json(base+suffix,{cache:"no-store",signal:AbortSignal.timeout(5000)});
     if(!isObject(packed)||!Array.isArray(packed.entries)||packed.entries.length!==6)throw Error("invalid packed analysis");
     const entries=await Promise.all(packed.entries.map(async pair=>{
       if(!Array.isArray(pair)||pair.length!==2||!isObject(pair[0])||!isObject(pair[1]))throw Error("invalid entry");
       const [scalar,refs]=pair;
       if(Object.keys(refs).some(k=>k!=="stats"&&k!=="motor"))throw Error("invalid ref type");
       const [stats,motor]=await Promise.all([refs.stats?chunk(base,refs.stats):null,refs.motor?chunk(base,refs.motor):null]);
       if(refs.stats&&(!isObject(stats)||Object.keys(stats).some(k=>Object.hasOwn(scalar,k)||["__proto__","constructor","prototype","motor_history"].includes(k))))throw Error("invalid stats");
       if(refs.motor&&(Object.hasOwn(scalar,"motor_history")||(!isObject(motor)&&!Array.isArray(motor))))throw Error("invalid motor");
       return {...scalar,...stats,...(refs.motor?{motor_history:motor}:{})};
     }));
     return valid({...packed,entries},ctx);
   }catch(e){if(opt.onFallback)opt.onFallback(e);}
 }
 return valid(await json(prefix+"data/analysis/"+suffix,{cache:"no-store"}),ctx);
}
root.MipikaAnalysis={read,enabled:()=>new URLSearchParams(root.location.search).get("analysis_preview")==="1"};
})(globalThis);
