const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('odds.html','utf8');
for(const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g))new vm.Script(match[1]);
const code=html.slice(html.indexOf('async function fetchToday(){'),html.indexOf('$("generate").onclick='));
const originStart=html.indexOf('const V2_DELIVERY_ORIGIN=');
const originEnd=html.indexOf('\n}',originStart)+2;
assert.ok(originStart>=0&&originEnd>originStart);
const originCode=html.slice(originStart,originEnd);
const types=["3連単","3連複","2連単","2連複","拡連複","単勝","複勝"];
const kinds=["trifecta","trio","exacta","quinella","quinella_place","win","place"];
const bets=["1-2-3","1-2-3","1-2","1-2","1-2","1","1"];
const now=Date.parse('2026-11-29T12:00:00+09:00');
const date='2026-11-29';
async function run(i,scenario){
 const bet=bets[i],kind=kinds[i],input={value:'old'},elements={};
 for(const id of ['todayStatus','fetchToday','oddsCaptured','oddsChecked','venue','race','type'])elements[id]={textContent:'',value:''};
 elements.venue.value='尼崎';elements.race.value='8R';elements.type.value=types[i];
 const snapshot={schema_version:1,date,venue:13,race:8,checked_at:new Date(now).toISOString(),is_fixed:false,odds:{[kind]:{[bet]:{lower:12.5,upper:12.5}}}};
 if(scenario==='stale')snapshot.checked_at=new Date(now-31000).toISOString();
 if(scenario==='wrong')snapshot.race=9;
 if(scenario==='fixed')snapshot.is_fixed=true;
 if(['supplement','withdrawn','zero','missing'].includes(scenario)){
  snapshot.odds[kind]={};
  if(scenario!=='missing')snapshot.official_supplement={[kind]:{[bet]:{source:'boatrace.jp',observed_at:new Date(now).toISOString(),status:scenario==='supplement'?'numeric':scenario==='zero'?'zero_display':'withdrawn',raw:scenario==='zero'?'0.0':'欠場',lower:18,upper:18}}};
 }
 let applied=null;
 const context=vm.createContext({$:id=>elements[id],types,venues:[...Array(12).fill('other'),'尼崎'],tickets:[bet],busyToday:false,imported:false,tokyoDate:()=>date,clockJST:()=>'',tickOdds:()=>{},resetOddsDelta:()=>{},calculate:()=>{},applyOdds:found=>{applied=found.get(bet);input.value=String(applied)},document:{querySelectorAll:()=>[input]},Date:class extends Date{static now(){return now}},fetch:async url=>{assert.equal(url,'./data/odds_v2/20261129/13-08.json');if(scenario==='switch')elements.race.value='9R';return {ok:true,json:async()=>snapshot}}});
 await vm.runInContext(originCode+'\n'+code+'\nfetchToday()',context);
 if(scenario==='normal'){assert.equal(applied,12.5);assert.match(elements.todayStatus.textContent,/通常取得/);}
 else {assert.equal(applied,null);assert.equal(input.value,scenario==='switch'?'old':'');}
 if(scenario==='supplement')assert.match(elements.todayStatus.textContent,/公式補完・参考/);
 if(scenario==='withdrawn')assert.match(elements.todayStatus.textContent,/欠場/);
 if(scenario==='zero')assert.match(elements.todayStatus.textContent,/ゼロ表示/);
 if(scenario==='missing')assert.match(elements.todayStatus.textContent,/未取得/);
 if(scenario==='wrong')assert.match(elements.todayStatus.textContent,/不正/);
}
(async()=>{for(let i=0;i<7;i++)for(const s of ['normal','stale','wrong','fixed','supplement','withdrawn','zero','missing','switch'])await run(i,s);console.log('PASS: 63 mocked UI fetch cases and inline JS syntax');})().catch(e=>{console.error(e);process.exitCode=1});
