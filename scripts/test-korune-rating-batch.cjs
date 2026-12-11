const assert=require("node:assert/strict");
const vm=require("node:vm");
const fs=require("node:fs");
const source=fs.readFileSync("korune-rating.js","utf8").replace("window.KoruneRating={render};","window.KoruneRating={render,saveBatch};");
async function scenario(conflicts, fail=false, stale=false){
 const calls=[],cache=new Map();let patches=0;
 const context={TextDecoder,Uint8Array,atob,window:{},document:{addEventListener(){}},localStorage:{setItem:(k,v)=>cache.set(k,v)},fetch:async(url,opts)=>{
  const p=url.replace("https://api.github.com/repos/mipika-lab/mipika-lab",""),body=opts.body?JSON.parse(opts.body):null;
  calls.push({p,method:opts.method,body});
  let result,status=200;
  if(p==="/git/ref/heads/main")result={object:{sha:"head"+patches}};
  else if(p.startsWith("/contents/")){if(stale){result={content:Buffer.from(JSON.stringify({scores:{departure:1}})).toString("base64")};}else{status=404;result={};}}
  else if(p.startsWith("/git/commits/"))result={tree:{sha:"base"+patches}};
  else if(p==="/git/trees")result={sha:"tree"+patches};
  else if(p==="/git/commits")result={sha:"commit"+patches};
  else if(p==="/git/refs/heads/main"){patches++;if(fail||patches<=conflicts)status=409;result={};}
  else throw Error("Unexpected request "+p);
  return {ok:status===200,status,json:async()=>result};
 }};
 vm.runInNewContext(source,context);
 const changes=Array.from({length:6},(_,i)=>({key:"13-"+(i+1)+"-2026-04-17",scores:{departure:3,acceleration:4,stretch:5,overall:"A"},baseline:{departure:null,acceleration:null,stretch:null,overall:null}}));
 if(stale){await assert.rejects(context.window.KoruneRating.saveBatch(changes),/他の端末/);assert.equal(cache.size,0);assert.equal(patches,0);return;}
 if(fail){await assert.rejects(context.window.KoruneRating.saveBatch(changes));assert.equal(cache.size,0);assert.equal(patches,4);return;}
 const saved=await context.window.KoruneRating.saveBatch(changes);
 assert.equal(saved.length,6);assert.equal(cache.size,6);assert.equal(patches,conflicts+1);
 for(const call of calls.filter(c=>c.p==="/git/trees")){
  assert.equal(call.body.tree.length,6);
  assert.equal(new Set(call.body.tree.map(e=>e.path)).size,6);
  assert.equal(JSON.parse(call.body.tree[0].content).scores.overall,"A");
 }
 for(const call of calls.filter(c=>c.method==="PATCH"))assert.equal(call.body.force,false);
 assert.equal(calls.filter(c=>c.p==="/git/commits").length,conflicts+1);
 const before=calls.length;assert.equal((await context.window.KoruneRating.saveBatch([])).length,0);assert.equal(calls.length,before);
}
(async()=>{await scenario(0);await scenario(1);await scenario(0,true);await scenario(0,false,true);console.log("PASS motor rating batch, conflict retry, failure safety, no-op");})().catch(e=>{console.error(e);process.exitCode=1;});
