import {raceStandings} from "./qualification-race-table.mjs";
let context=null,serial=0;
function rateOnly(d,c){
 if(d?.schema_version!==1||d.source!=="official_rates"||d.date!==c.date||d.venue!==c.venue||d.meeting_verified!==true||!Array.isArray(d.rows)||new Set(d.rows.map(r=>r.registration)).size!==d.rows.length)throw Error("unverified rates");
 const at=Date.parse(d.observed_at),now=Date.now();
 if(!Number.isFinite(at)||at>now||new Date(at+9*3600000).toISOString().slice(0,10)!==c.date)throw Error("wrong-day rates");
 return {rows:c.entries.map(e=>{
 const r=d.rows.find(x=>String(x.registration)===String(e.registration));
 if(!r)return {lane:e.lane};
 if(r.excluded===true)return {lane:e.lane,excluded:true};
 if(!Number.isInteger(r.starts)||r.starts<0||r.starts>30||!Number.isFinite(r.points)||(r.starts===0&&r.points!==0))return {lane:e.lane};
 return {lane:e.lane,starts:r.starts,rate:r.starts?r.points/r.starts:null};
 }),observed_at:d.observed_at};
}
const el=id=>document.getElementById(id);
function render(rows=[]){
 const body=el("raceStandingsRows");body.replaceChildren();
 for(const [label,key] of [["今節得点率","rate"],["消化走数","starts"],["暫定順位","rank"],["必要得点","need"],...(rows.some(x=>x.condition)?[["勝負駆け条件","condition"]]:[])]){
 const tr=document.createElement("tr"),th=document.createElement("th");th.scope="row";th.textContent=label;tr.append(th);
 for(let lane=1;lane<=6;lane++){const td=document.createElement("td"),r=rows.find(x=>x.lane===lane),v=r?.[key];td.textContent=r?.excluded?"賞典除外":v==null?"—":key==="rate"?v.toFixed(2):key==="condition"?v:v+(key==="rank"?"位":key==="starts"?"走":"点");tr.append(td);}
 body.append(tr);
 }
}
async function refresh(){
 if(!context)return;
 const id=++serial,c=context;
 try{
 const key=c.date.replaceAll("-",""),v=String(c.venue).padStart(2,"0");
 let res=await fetch("./data/qualification/"+key+"/"+v+".json",{cache:"no-store"});
 if(!res.ok)res=await fetch("./data/qualification/"+key+".json",{cache:"no-store"});
 if(!res.ok)throw Error("missing");
 const result=raceStandings(await res.json(),c);
 if(id!==serial)return;
 render(result.rows);el("raceStandingsStatus").textContent="暫定ボーダー "+(result.border==null?"未算出":result.border.toFixed(2))+"｜通過 "+result.slots+"人"+(result.tie?"｜同率あり":"")+"｜取得 "+result.observed_at;
 }catch{
 if(id!==serial)return;
 try{
 const res=await fetch("./data/qualification-rates/"+c.date.replaceAll("-","")+"/"+String(c.venue).padStart(2,"0")+".json",{cache:"no-store"});
 if(!res.ok)throw Error("missing rates");
 const result=rateOnly(await res.json(),c);
 if(id!==serial)return;
 render(result.rows);el("raceStandingsStatus").textContent="公式得点率（取得時点）｜予選条件未確認｜取得 "+result.observed_at;
 }catch{if(id===serial){render();el("raceStandingsStatus").textContent="公式得点・予選条件 未取得／未確認";}}
 }
}
render();
window.addEventListener("race-program-ready",e=>{context=e.detail;refresh();});
setInterval(()=>{if(!document.hidden)refresh();},60000);
