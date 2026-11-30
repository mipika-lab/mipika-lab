(()=>{"use strict";
const root=document.getElementById("v2-weather-analysis");if(!root)return;
const labels={wind_speed:{"0":"無風","0–2":"0超〜3m/s未満","3–5":"3以上6m/s未満","6+":"6m/s以上"},wind_direction:{head:"向かい風",tail:"追い風",from_left:"左からの横風",from_right:"右からの横風",calm:"無風"},reference_tide:{rising:"上げ潮",falling:"下げ潮",flat:"変化なし"}};
const headings={wind_speed:"風速別",wind_direction:"風向別",reference_tide:"参考潮汐別"};
function el(tag,text,parent=root){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;}
el("h2","気象・潮汐別成績分析");
const out=el("div","照合済みデータを確認中…");
function validate(d){
 if(!d||d.schema_version!==1||!Number.isSafeInteger(d.normal_total)||d.normal_total<0||!Array.isArray(d.groups))return false;
 const keys=new Set(),totals={};
 for(const g of d.groups){
  if(!g||!Object.hasOwn(labels,g.dimension)||!Object.hasOwn(labels[g.dimension],g.label))return false;
  const key=g.dimension+":"+g.label;if(keys.has(key))return false;keys.add(key);
  if(!Number.isSafeInteger(g.starts)||g.starts<=0||g.starts>d.normal_total||!Number.isSafeInteger(g.wins)||g.wins<0||g.wins>g.starts||!Number.isSafeInteger(g.finish_sum)||g.finish_sum<2*g.starts-g.wins||g.finish_sum>6*g.starts-5*g.wins)return false;
  totals[g.dimension]=(totals[g.dimension]||0)+g.starts;if(totals[g.dimension]>d.normal_total)return false;
 }
 return true;
}
fetch("./data/weather-condition-analysis-v2.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("HTTP");return r.json()}).then(d=>{
 if(!validate(d))throw Error("Invalid data");
 out.replaceChildren();
 for(const [dim,title] of Object.entries(headings)){
  el("h3",title,out);
  const rows=d.groups.filter(g=>g.dimension===dim);
  el("p","照合済み "+rows.reduce((n,g)=>n+g.starts,0)+" / 通常着順 "+d.normal_total+"走",out);
  if(!rows.length){el("p","分析対象データ未確認",out);continue;}
  for(const [key,label] of Object.entries(labels[dim])){
   const g=rows.find(x=>x.label===key);if(!g)continue;
   const row=el("div","",out);
   el("p",label+"｜"+g.starts+"走｜1着 "+g.wins+"回",row);
   el("p","1着率 "+(100*g.wins/g.starts).toFixed(1)+"%｜平均着順 "+(g.finish_sum/g.starts).toFixed(2),row);
   if(g.starts<10)el("small","少数標本（10走未満）・参考値",row);
  }
 }
 el("small","通常着順のみ集計。未確認値は除外。潮汐は近隣地点の参考値で競走水面の実測値ではありません。条件と成績の因果関係を示すものではありません。",out);
}).catch(()=>{out.textContent="照合済み分析データは未公開、または確認できません。";});
})();
