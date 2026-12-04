import {raceStandings} from "./qualification-race-table.mjs";
let context=null,serial=0;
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
 }catch{if(id===serial){render();el("raceStandingsStatus").textContent="公式得点・予選条件 未取得／未確認";}}
}
render();
window.addEventListener("race-program-ready",e=>{context=e.detail;refresh();});
setInterval(()=>{if(!document.hidden)refresh();},60000);
