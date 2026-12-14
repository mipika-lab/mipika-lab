const assert=require("node:assert/strict");
const {webcrypto,createHash}=require("node:crypto");
global.crypto=webcrypto;
global.location={search:"?analysis_preview=1"};
require("../analysis-loader.js");
const ctx={date:"2026-12-14",venue:13,race:1};
const stats={courses:{"1":{starts:3}}},motor={usage_history:[{st:0.12}]};
const raw=x=>Buffer.from(JSON.stringify(x));
const hash=x=>createHash("sha256").update(raw(x)).digest("hex");
const s=hash(stats),m=hash(motor);
const entries=Array.from({length:6},(_,i)=>({lane:i+1,registration:String(5000+i),motor_number:i+1}));
const original={schema_version:1,...ctx,entries:entries.map(e=>({...e,...stats,motor_history:motor}))};
const packed={...original,entries:entries.map(e=>[e,{stats:s,motor:m}])};
let urls=[],bad=false;
global.fetch=async url=>{urls.push(url);if(url.includes("/chunks/")){const v=url.includes(s)?stats:motor;return new Response(raw(bad?{}:v));}
return new Response(JSON.stringify(url.includes("analysis-selective")?packed:original));};
(async()=>{
 assert.equal(MipikaAnalysis.enabled(),true);
 assert.deepEqual(await MipikaAnalysis.read(ctx),original);
 assert.equal(urls.length,1);
 urls=[];assert.deepEqual(await MipikaAnalysis.read(ctx,{enabled:true}),original);
 assert.equal(urls.length,3);
 urls=[];assert.deepEqual(await MipikaAnalysis.read(ctx,{enabled:true}),original);
 assert.equal(urls.length,1);
 packed.entries[0][1].stats="a".repeat(64);bad=true;
 let fallback=0;assert.deepEqual(await MipikaAnalysis.read(ctx,{enabled:true,onFallback:()=>fallback++}),original);
 assert.equal(fallback,1);
 console.log("analysis loader checks passed");
})().catch(e=>{console.error(e);process.exitCode=1;});
