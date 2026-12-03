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

 // Exercise the actual table renderer, including missing and insufficient data.
 const drawStart=html.indexOf("function drawAIRating("),drawEnd=html.indexOf("const ratingFields",drawStart);
 assert(drawStart>=0&&drawEnd>drawStart);
 const element=tag=>({tag,children:[],style:{},textContent:"",append(...nodes){this.children.push(...nodes);},replaceChildren(...nodes){this.children=nodes;}});
 const ui={aiRatingGrid:element("div"),aiRatingStatus:element("p")};
 const display=vm.createContext({el:id=>ui[id],document:{createElement:element},colors:["white","black","red","blue","yellow","green"]});
 vm.runInContext(html.slice(drawStart,drawEnd),display);
 display.sample=[
   {lane:1,ai_rating:{method:"historical_proxy_v2",status:"provisional",overall:4,score_100:72.5,classified_samples:50,exhibition_samples:40}},
   {lane:2,ai_rating:{method:"historical_proxy_v2",status:"insufficient_samples",overall:null,classified_samples:8,exhibition_samples:7}},
   {lane:3,ai_rating:{method:"historical_proxy_v2",status:"insufficient_samples",overall:null,classified_samples:0,exhibition_samples:0}},
   {lane:4}
 ];
 vm.runInContext("drawAIRating(sample)",display);
 const rows=Object.fromEntries(ui.aiRatingGrid.children[0].children[1].children.map(r=>[r.children[0].textContent,r.children.slice(1).map(c=>c.textContent)]));
 assert.deepEqual(rows["展示前総合"].slice(0,4),["4","集計中","集計中","—"]);
 assert.deepEqual(rows["機歴走数"].slice(0,4),["50","8","0","—"]);
 assert.deepEqual(rows["展示記録数"].slice(0,4),["40","7","0","—"]);
 assert.equal(rows["展示前点数"][0],"72.5");
 assert(rows["直線参考"].every(x=>x==="—"));
 console.log("PASS motor rating table with pending and unavailable values");

 // Course analysis must follow actual assumed entry, not fixed lane.
 const mergeStart=html.indexOf("function mergeAnalysis("),mergeEnd=html.indexOf("async function loadEntries",mergeStart);
 assert(mergeStart>=0&&mergeEnd>mergeStart);
 const courseContext=vm.createContext({date,chosen:[1,2,3,4,5,6],methods:["逃げ","差し","まくり","まくり差し","抜き","恵まれ"]});
 vm.runInContext(html.slice(mergeStart,mergeEnd),courseContext);
 const summary=(wins,unknown=0)=>({starts:10,classified:10,wins,patterns:{attribution:"race_winner_not_direct_attack",winning_methods:{"逃げ":wins},loss_by_winner_course:{"3":{"まくり":2}},unknown_outcomes:unknown},recent_finishes:[{date:"2026-11-30",finish:1},{date:"2026-11-29",finish:3},{date:"2026-12-01",finish:2}]});
 courseContext.program=[{lane:1,registration:"5001",motor_number:10},{lane:2,registration:"5002",motor_number:11}];
 courseContext.analysis={entries:courseContext.program.map(e=>({...e,courses:{"1":summary(6),"2":{...summary(0),recent_finishes:[{date:"2026-11-29",finish:5}]}}}))};
 let merged=vm.runInContext("mergeAnalysis(program,analysis)",courseContext);
 assert.equal(merged[0].course_escape_rate,60);
 assert.equal(merged[0].loss_3,"2回 / 20.0%");
 assert.equal(merged[0].recent_0,"1");
 assert.equal(merged[0].recent_2,undefined);
 assert.equal(merged[1].course_escape_rate,undefined);
 courseContext.chosen=[2,1,3,4,5,6];
 merged=vm.runInContext("mergeAnalysis(program,analysis)",courseContext);
 assert.equal(merged[0].recent_0,"5");
 assert.equal(merged[0].course_escape_rate,undefined);
 assert.equal(merged[1].course_escape_rate,60);
 courseContext.analysis.entries[1].courses["1"].patterns.unknown_outcomes=1;
 assert.equal(vm.runInContext("mergeAnalysis(program,analysis)",courseContext)[1].course_escape_rate,undefined);
 console.log("PASS course-dependent escape rates and recent finishes");
