import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const html=readFileSync(new URL("../race-detail.html",import.meta.url),"utf8");
const start=html.indexOf("async function refreshExhibition(){"),end=html.indexOf("async function attachAnalysis",start);
assert(start>=0&&end>start);
const date="2026-12-01",venue=13,race=1;
const times=[6.84,6.81,6.82,6.79,6.84,6.90]; // User-supplied official HTML, historical replay only.
const components={adjusted:70,recent:70,exhibition:70,cycle:70,stability:70};
const ratingEntries=times.map((_,i)=>({lane:i+1,registration:String(5000+i),motor_number:20+i,ai_rating:{method:"historical_proxy_v2",status:"provisional",score_100:70,overall:4,components}}));
let rendered,applied;
const nodes={slowCount:{value:""},aiRatingStatus:{textContent:""},exhibitionTimes:{textContent:""}};
const d={schema_version:1,date,venue,race,source:"official_pre_race",observed_at:date+"T10:20:00+09:00",entries:ratingEntries.map((e,i)=>({lane:e.lane,registration:e.registration,motor_number:e.motor_number,exhibition_time:times[i]})),entry:{status:"order_only",order:[1,6,2,3,4,5],slow_count:null}};
const FixedDate=class extends Date {static now(){return Date.parse(date+"T10:25:00+09:00");}};
const ctx=vm.createContext({date,venue,race,valid:true,today:()=>date,ratingEntries,exhibitionRequest:0,snapshot:{date,venues:{"13":{status:"parsed",cancelled_races:[],races:{"1":"10:38"}}}},Date:FixedDate,fetch:async()=>({ok:true,json:async()=>d}),drawAIRating:e=>{rendered=e;},drawExhibition:(e,d)=>{nodes.exhibitionTimes.textContent=d?d.entries.map(x=>x.lane+"艇 "+x.exhibition_time.toFixed(2)+(x.exhibition_time===Math.min(...d.entries.map(y=>y.exhibition_time))?" 最速":"")).join(" ｜ "):"展示未取得・未確認";},el:id=>nodes[id],isOrder:o=>o.length===6&&new Set(o).size===6,manual:false,draft:[],exhibitionEntry:null,applyEntry:(o,s)=>{applied={order:o,slow:s};}});
vm.runInContext(html.slice(start,end),ctx);
const run=()=>vm.runInContext("refreshExhibition()",ctx);
await run();
assert.equal(rendered.length,6);
assert.match(nodes.exhibitionTimes.textContent,/4艇 6\.79 最速/);
assert.match(nodes.exhibitionTimes.textContent,/6艇 6\.90/);
assert.deepEqual(Array.from(rendered,e=>e.ai_rating.post_overall),[3,4,4,5,3,2]);
assert.deepEqual(Array.from(applied.order),[1,6,2,3,4,5]);
assert.equal(applied.slow,null);
assert.equal(ratingEntries[0].ai_rating.post_overall,undefined);
d.original_exhibition_candidate={schema_version:1,date,venue,race,reviewed:false,status:"complete",source_url:"https://www.boatrace-amagasaki.jp/modules/yosou/group-cyokuzen.php?day=20261201&race=1&kind=2&if=1",collected_at:date+"T10:21:00+09:00",rows:times.map((_,i)=>({boat:i+1,lap_time:36+i/10,turn_time:11.5}))};
await run();assert.equal(rendered[0].measured_exhibition.lap_time.rating,5);assert.equal(rendered[5].measured_exhibition.lap_time.rating,1);assert.equal(rendered[0].measured_exhibition.turn_time,undefined);assert.equal(rendered[0].ai_rating.post_weight_coverage,85);assert.equal(rendered[5].ai_rating.post_weight_coverage,85);
d.original_exhibition_candidate.rows[0].turn_time=null;await run();assert.equal(rendered[0].measured_exhibition.turn_time,undefined);assert.equal(rendered[0].ai_rating.post_weight_coverage,85);
for(const [i,row] of d.original_exhibition_candidate.rows.entries())row.straight_time=6.5+i/100;
await run();assert.equal(rendered[0].ai_rating.post_weight_coverage,100);
d.original_exhibition_candidate.rows[0].lap_time=null;await run();assert.equal(rendered[0].ai_rating.post_weight_coverage,85);
d.original_exhibition_candidate.race=2;await run();assert.equal(rendered[0].measured_exhibition,null);
console.log("PASS historical exhibition replay with synthetic identities and ratings");
ratingEntries[0].ai_rating.status="insufficient_samples";
await run();assert.equal(rendered[0].ai_rating.post_overall,null);
console.log("PASS insufficient history");
d.entries[1].registration="9999";
await run();assert(rendered.every(e=>e.ai_rating.post_overall===null));
assert.equal(nodes.exhibitionTimes.textContent,"展示未取得・未確認");
console.log("PASS mismatched identity rejected");

 // Exercise the same scoring path at Tokuyama and all 24 venues.
 for(let v=1;v<=24;v++){
   const data={...d,venue:v,entries:ratingEntries.map((e,i)=>({lane:e.lane,registration:e.registration,motor_number:e.motor_number,exhibition_time:times[i]})),original_exhibition_candidate:undefined};
   const local=vm.createContext({...ctx,venue:v,snapshot:{date,venues:{[String(v)]:{status:"parsed",cancelled_races:[],races:{"1":"10:38"}}}},ratingEntries:ratingEntries.map(e=>({...e,ai_rating:{...e.ai_rating,status:"provisional"}})),fetch:async()=>({ok:true,json:async()=>data})});
   vm.runInContext(html.slice(start,end),local);
   await vm.runInContext("refreshExhibition()",local);
   assert.equal(rendered.length,6);
   assert(rendered.every(e=>Number.isFinite(e.ai_rating.post_score_100)), "standard exhibition rating venue "+v);
   if(v===12||v===18){
     data.original_exhibition_candidate={schema_version:1,date,venue:v,race,reviewed:false,status:"complete",source_url:v===12?"https://www.boatrace-suminoe.jp/asp/kyogi/12/sp/yoso0501.htm":"https://www.boatrace-tokuyama.jp/tenji-keisoku/m/?day=20261201&race=1",collected_at:date+"T10:21:00+09:00",rows:times.map((_,i)=>({boat:i+1,lap_time:36+i/10,turn_time:11.5}))};
     await vm.runInContext("refreshExhibition()",local);
     assert.equal(rendered[0].ai_rating.post_weight_coverage,85);
     data.original_exhibition_candidate.source_url=data.original_exhibition_candidate.source_url.replace("https:","http:");
     await vm.runInContext("refreshExhibition()",local);
     assert.equal(rendered[0].ai_rating.post_weight_coverage,70);
   }
 }
 console.log("PASS 24 venue standard ratings and Tokuyama secure source scoring");
