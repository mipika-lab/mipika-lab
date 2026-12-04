import assert from "node:assert/strict";
import {notificationCandidates} from "./push-notification-candidates.mjs";
import {deliverCandidates} from "./send-race-push.mjs";
const date="2026-12-01",now=Date.parse(date+"T10:00:00+09:00");
const preferences={minutes:[30,10,5],types:["3_kado"],venues:Array.from({length:24},(_,i)=>i+1)};
for(let venue=1;venue<=24;venue++){
 const p={schema_version:1,date,venue,race:1,entries:Array.from({length:6},(_,i)=>({lane:i+1,registration:i===2?5264:5000+i}))};
 const v={status:"parsed",cancelled_races:[],races:{"1":"10:05"}};
 const deadlines={date,collected_at:date+"T09:59:00+09:00",venues:{[venue]:v}};
 const x={date,venue,race:1,source:"official_exhibition",observed_at:date+"T09:58:00+09:00",order:[1,2,3,4,5,6],slow_count:2};
 const inputs={programs:[p],deadlines,exhibitions:[x,x],preferences,now};
 const a=notificationCandidates(inputs);
 assert.equal(a.length,2);
 assert.match(a[0].key,/:deadline:5$/);
 assert.equal(a[0].superseded_keys.length,2);
 assert.equal(a[1].title,"展示3カド通知");
 const both=notificationCandidates({...inputs,preferences:{...preferences,minutes:[],types:["entry_change","3_kado"]}});
 assert.equal(both.length,2);
 assert.notEqual(both[0].key,both[1].key);
 assert.equal(both[0].title,"展示進入変更通知");
 assert.equal(notificationCandidates({...inputs,preferences:{...preferences,minutes:[],types:["entry_change"]},exhibitions:[{...x,slow_count:3}]}).length,0);
 assert.equal(notificationCandidates({...inputs,preferences:{...preferences,minutes:[],types:["entry_change"]},exhibitions:[{...x,slow_count:3,order:[1,3,2,4,5,6]}]}).length,1);
 for(const slow of [1,2,4,5]){
  const tag=(slow+1)+"_kado";
  const selected=notificationCandidates({...inputs,preferences:{...preferences,minutes:[],types:["entry_change",tag]},exhibitions:[{...x,slow_count:slow}]});
  assert.equal(selected.length,2);
  assert.equal(notificationCandidates({...inputs,preferences:{...preferences,minutes:[],types:["entry_change",tag]},exhibitions:[{...x,slow_count:slow,order:[1,3,2,4,5,6]}],deliveredKeys:new Set(selected.map(c=>c.key))}).length,0);
 }
 assert.equal(notificationCandidates({...inputs,deliveredKeys:new Set(a.map(c=>c.key))}).length,0);
 assert.equal(notificationCandidates({...inputs,deadlines:{...deadlines,collected_at:date+"T09:54:00+09:00"}}).length,0);
 assert.equal(notificationCandidates({...inputs,deadlines:{...deadlines,venues:{[venue]:{...v,cancelled_races:[1]}}}}).length,0);
 assert.equal(notificationCandidates({...inputs,exhibitions:[{...x,slow_count:null}]}).length,1);
 assert.equal(notificationCandidates({...inputs,exhibitions:[{...x,observed_at:date+"T10:01:00+09:00"}]}).length,1);
 assert.equal(notificationCandidates({...inputs,preferences:{minutes:[],types:[],venues:[]}}).length,0);
 const delivered=new Set(),sent=[],snapshots=[];
 const options={delivered,clock:()=>now,send:async(p,o)=>sent.push({payload:JSON.parse(p),options:o}),save:async keys=>snapshots.push([...keys])};
 assert.equal(await deliverCandidates(a,options),2);
 assert.equal(sent[0].options.TTL,300);
 assert.equal(sent[0].options.topic.length,32);
 assert.equal(delivered.size,4);
 assert.equal(snapshots.length,2);
 assert.equal(await deliverCandidates(a,options),0);
 assert.equal(await deliverCandidates(a,{...options,delivered:new Set(),clock:()=>now+300000}),0);
 const failed=new Set();
 await assert.rejects(deliverCandidates(a,{...options,delivered:failed,send:async()=>{throw Error("mock rejection");}}));
 assert.equal(failed.size,0);
}
console.log("PASS notification candidates and simulated delivery for all 24 venues");
