const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const test=require('node:test');
const code=fs.readFileSync('v2-live-view.js','utf8');
const day='2026-11-30';
const now=Date.parse(day+'T12:00:00+09:00');
const race={venue:13,race:8,boat:3,status:'scheduled',deadline:'12:05'};
const snapshot={schema_version:1,racer_id:5264,date:day,collected_at:day+'T11:59:00+09:00',races:[race]};
function node(tag){
 return {tag,textContent:'',style:{},setAttribute(k,v){this[k]=v},addEventListener(){},children:[],append(e){this.children.push(e)},replaceChildren(){this.children=[]}};
}
function flatten(n){return [n,...n.children.flatMap(flatten)]}
async function run(data,ok=true){
 const root=node('root'),intervals=[]; root.parentNode={insertBefore(){}};
 class Clock extends Date{constructor(...a){super(...(a.length?a:[now]))}static now(){return now}}
 const ctx={Date:Clock,document:{hidden:false,getElementById:()=>root,createElement:node,addEventListener(){}},fetch:async(url,opts)=>{assert.equal(url,'./data/live_v2/20261130.json');assert.equal(opts.cache,'no-store');return {ok,status:404,json:async()=>data}},setInterval:(f,ms)=>intervals.push(ms)};
 vm.runInNewContext(code,ctx);
 await new Promise(resolve=>setImmediate(resolve));
 const nodes=flatten(root);
 return {text:nodes.map(n=>n.textContent).join(' '),links:nodes.filter(n=>n.tag==='a'),intervals};
}
test('verified scheduled race and official link',async()=>{
 const r=await run(snapshot);assert.match(r.text,/尼崎 8R｜3号艇/);assert.match(r.text,/00:05:00/);assert.match(r.links[0].href,/jcd=13&hd=20261130/);assert.deepEqual(r.intervals,[1000,30000]);
});
test('empty schedule',async()=>assert.match((await run({...snapshot,races:[]})).text,/出走予定はありません/));
test('cancelled race has no link',async()=>{const r=await run({...snapshot,races:[{...race,status:'cancelled'}]});assert.match(r.text,/レース中止/);assert.equal(r.links.length,0)});
test('finished race',async()=>assert.match((await run({...snapshot,races:[{...race,status:'finished'}]})).text,/終了/));
test('elapsed deadline is not confirmed finish',async()=>assert.match((await run({...snapshot,races:[{...race,deadline:'11:59'}]})).text,/結果未確認/));
test('unknown deadline',async()=>assert.match((await run({...snapshot,races:[{...race,deadline:null}]})).text,/締切時刻未確認/));
for(const [name,patch] of Object.entries({stale:{collected_at:day+'T11:54:59+09:00'},future:{collected_at:day+'T12:01:00+09:00'},wrongDate:{date:'2026-11-29'},wrongRacer:{racer_id:1234},invalidVenue:{races:[{...race,venue:25}]},invalidDeadline:{races:[{...race,deadline:'25:00'}]},duplicate:{races:[race,race]},invalidStatus:{races:[{...race,status:'live'}]}})){
 test(name,async()=>{const r=await run({...snapshot,...patch});assert.match(r.text,/本日の出走情報は未確認/);assert.equal(r.links.length,0)});
}
test('fetch failure',async()=>assert.match((await run(snapshot,false)).text,/本日の出走情報は未確認/));
