import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const h=readFileSync(new URL("../race-board.html",import.meta.url),"utf8");
const start=h.indexOf("function recoveredCount("),end=h.indexOf("async function loadCoverage",start);
assert(start>=0&&end>start);
const ctx=vm.createContext({});
vm.runInContext(h.slice(start,end),ctx);
const run=v=>{ctx.v=v;return vm.runInContext("coverageText(v)",ctx)};
const sample={schedule_status:"parsed",complete:5,times_only:1,pending:2,missed:3,cancelled:1};
assert.equal(run(sample),"展示（回収含む） 6/11R｜進入確認 5｜待ち 2｜回収 0｜欠場確認 0｜未取得 3｜中止 1");
assert.equal(run({...sample,schedule_status:"unverified"}),"");
assert.equal(run({...sample,complete:20}),"");
assert.equal(run({...sample,missed:-1}),"");
assert.equal(run(null),"");
console.log("PASS exhibition coverage summary");

const label=(v,r,cancelled,verified)=>{Object.assign(ctx,{v,r,cancelled,verified});return vm.runInContext("raceCoverageLabel(v,r,cancelled,verified)",ctx)};
const report={...sample,races:{"1":"complete","2":"times_only","3":"pending","4":"missed","5":"cancelled"}};
assert.equal(label(report,1,false,true),"展示・進入済");
assert.equal(label(report,2,false,true),"展示済");
assert.equal(label(report,3,false,true),"展示待ち");
assert.equal(label(report,4,false,true),"展示未取得");
assert.equal(label(report,5,true,true),"中止");
assert.equal(label(report,5,false,true),"展示未確認");
assert.equal(label(report,1,false,false),"展示・進入済");
assert.equal(label(null,1,false,true),"展示未確認");
assert.equal(label({...report,recovered_races:[4]},4,false,true),"展示回収済");
assert.equal(label({...report,partial_races:[3]},3,false,true),"展示一部取得");
assert.equal(run({...report,recovered_races:[4,4,2]}),"展示（回収含む） 7/11R｜進入確認 5｜待ち 2｜回収 1｜欠場確認 0｜未取得 2｜中止 1");
assert.equal(label({...report,withdrawal_complete_races:[4],partial_races:[4]},4,false,true),"展示済（欠場）");
assert.equal(run({...report,withdrawal_complete_races:[4,4,2]}),"展示（回収含む） 7/11R｜進入確認 5｜待ち 2｜回収 0｜欠場確認 1｜未取得 2｜中止 1");
assert.equal(run({...report,withdrawal_complete_races:[4],recovered_races:[4]}),"展示（回収含む） 7/11R｜進入確認 5｜待ち 2｜回収 1｜欠場確認 0｜未取得 2｜中止 1");
console.log("PASS individual race exhibition labels");


// Execute the actual race-detail exhibition renderer with a minimal DOM.
const detail=readFileSync(new URL("../race-detail.html",import.meta.url),"utf8");
const begin=detail.indexOf("function drawExhibition("),finish=detail.indexOf("async function refreshExhibition(",begin);
assert(begin>=0&&finish>begin);
function node(){return {children:[],style:{},textContent:"",className:"",append(...xs){this.children.push(...xs)},replaceChildren(){this.children=[]},setAttribute(){},get namespaceURI(){return "http://www.w3.org/2000/svg"}}}
const elements={exhibitionRows:node(),exhibitionTimes:node()};
const dctx=vm.createContext({el:k=>elements[k],document:{createElement:node,createElementNS:node},frame:[1,2,3,4,5,6],colors:["#fff","#222","#d92335","#245ac4","#f4d51c","#168244"],isOrder:x=>Array.isArray(x)&&x.length===6&&new Set(x).size===6,date:"2026-12-12",venue:19,race:7});
vm.runInContext(detail.slice(begin,finish),dctx);
const entries=Array.from({length:6},(_,i)=>({lane:i+1,name:"選手"+(i+1)}));
for(const missing of [[5],[4,5],[2,4,5]]){
 const active=[1,2,3,4,5,6].filter(n=>!missing.includes(n));
 const data={date:"2026-12-12",venue:19,race:7,entries:entries.map(e=>({...e,exhibition_time:missing.includes(e.lane)?null:6.7})),entry:{status:"partial_order",order:active,st_by_lane:Object.fromEntries(active.map(n=>[n,".12"]))},withdrawal:{lanes:missing,source:"official_post_deadline",source_url:"https://www.boatrace.jp/owpc/pc/race/odds3t?hd=20261212&jcd=19&rno=7",observed_at:"2026-12-12T00:00:00+09:00"}};
 // Fix the clock, independent of runner date.
 vm.runInContext("Date.now=()=>Date.parse('2026-12-13T00:00:00+09:00')",dctx);
 dctx.entries=entries;dctx.data=data;vm.runInContext("drawExhibition(entries,data)",dctx);
 assert.equal(elements.exhibitionRows.children.length,6);
 for(const tr of elements.exhibitionRows.children){
  const lane=Number(tr.children[0].textContent);
  assert.equal(tr.children[4].textContent,missing.includes(lane)?"欠場":"6.70");
  assert.equal(tr.children[3].textContent,missing.includes(lane)?"—":".12");
 }
 assert.match(elements.exhibitionTimes.textContent,/公式欠場/);
 dctx.data={...data,withdrawal:undefined};vm.runInContext("drawExhibition(entries,data)",dctx);
 assert(!elements.exhibitionRows.children.some(tr=>tr.children[4].textContent==="欠場"));
}
console.log("PASS 3–5 boat withdrawal display and unverified missing-data distinction");
