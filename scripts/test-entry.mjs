import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
import {classifyEntry,entryEvent,pendingAlerts} from "./entry-alerts.mjs";
const html=readFileSync(new URL("../race-detail.html",import.meta.url),"utf8");
function extract(start,end){const a=html.indexOf(start),b=html.indexOf(end,a);assert(a>=0&&b>a);return html.slice(a,b);}
const context=vm.createContext({date:"2026-12-01",methods:["逃げ","差し","まくり","まくり差し","抜き","恵まれ"]});
vm.runInContext("let chosen=[1,2,3,4,5,6];"+extract("function mergeAnalysis(","async function loadEntries("),context);
let count=0;
function check(name,fn){fn();count++;console.log("PASS",name);}
const lanes=[1,2,3,4,5,6],program=lanes.map(lane=>({lane,registration:String(5000+lane),motor_number:20+lane}));
const analysis={entries:program.map(e=>({...e,courses:Object.fromEntries(lanes.map(c=>[c,{starts:10,top2:c*10,average_st:c/100,wins:c}])),local_courses:Object.fromEntries(lanes.map(c=>[c,{starts:5,top2:c*5}])),motor_history:{status:"verified_cycle",ai_rating:{overall:e.lane%5+1}}}))};
for(const [label,order,slow,tags] of [["normal",lanes,3,[]],["3-kado",lanes,2,["3_kado"]],["forward",[1,6,2,3,4,5],3,["non_frame","forward_entry"]],["all slow",lanes,6,["all_slow"]],["all dash",lanes,0,["all_dash"]],["unknown SD",lanes,null,[]],["unknown SD with entry change",[1,6,2,3,4,5],null,["non_frame","forward_entry"]]]){
 check(label,()=>{assert.deepEqual(classifyEntry(order,slow),tags);context.order=order;context.program=program;context.analysis=analysis;const result=vm.runInContext("chosen=order;mergeAnalysis(program,analysis)",context);for(const e of result){const c=order.indexOf(e.lane)+1;assert.equal(e.expected_course,c);assert.equal(e.course_top2,c*10);assert.equal(e.local_course_top2,c*5);assert.equal(e.motor_number,20+e.lane);assert.equal(e.ai_rating.overall,e.lane%5+1);}});
}
check("invalid order",()=>assert.throws(()=>classifyEntry([1,1,2,3,4,5],2)));
check("unknown SD never triggers kado",()=>assert.deepEqual(classifyEntry(lanes,null),[]));
check("deduplication",()=>{const e=entryEvent({date:"2026-12-01",venue:13,race:1,order:lanes,slow_count:2,source:"official_exhibition"});assert.deepEqual(pendingAlerts(e,new Set(["3_kado"]),new Set()),["3_kado"]);assert.deepEqual(pendingAlerts(e,new Set(["3_kado"]),new Set([e.key])),[]);});
check("registration mismatch",()=>{context.analysis={entries:analysis.entries.slice(1)};assert.throws(()=>vm.runInContext("mergeAnalysis(program,analysis)",context));context.analysis=analysis;});
console.log(count+" passed");
