(()=>{"use strict";
const root=document.getElementById("v2-winner-analysis");if(!root)return;
const labels=["逃げ","差し","まくり","まくり差し","抜き","恵まれ"];
const keys=["1","2","3","4","5","6"];
function el(tag,text,parent=root){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;}
el("h2","コース別・決まり手分析");
const filters=el("div","");filters.className="v2-winner-nav";filters.setAttribute("style","grid-template-columns:repeat(2,minmax(0,1fr));margin-bottom:8px");
const filterLabels={all:"全レース",women:"女子のみ",mixed:"男女混合",unknown:"未判定"};
let partition=null,category="all";
const nav=el("div","");nav.className="v2-winner-nav";
const out=el("div","");out.textContent="照合済み分析データを確認中…";
let data=null,selected="1";
function render(){
 if(!data)return;
 out.replaceChildren();
 for(const b of nav.children)b.setAttribute("aria-pressed",String(b.dataset.course===selected));
 for(const b of filters.children)b.setAttribute("aria-pressed",String(b.dataset.category===category));
 const g=data.courses[selected],n=g.normal_starts;
 el("p",filterLabels[category]+"｜対象 "+data.total+"走",out);
 el("p",selected+"コース｜通常 "+n+"走／特殊着順 "+g.special+"走",out);
 const rate=k=>n?(100*k/n).toFixed(1)+"%（"+k+"回）":"—";
 const colors=["#ffffff","#171717","#ed292f","#2465dc","#ffdf00","#159447"];
 function table(parent,get,c,total){
  const t=el("table","",parent);t.className="v2-winner-table";t.style.cssText="width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums";
  const head=el("thead","",t),hr=el("tr","",head);
  for(const [i,label] of ["決まり手","割合","回数"].entries()){const h=el("th",label,hr);h.scope="col";h.style.cssText="padding:7px 5px;border-bottom:1px solid #cbbbad;text-align:"+(i?"right":"left");}
  const body=el("tbody","",t);
  function row(label,k,sum=false){
   const tr=el("tr","",body);
   const name=el("th",label,tr);name.scope="row";
   const percent=el("td",n?(100*k/n).toFixed(1)+"%":"—",tr),count=el("td",String(k),tr);
   for(const cell of [name,percent,count])cell.style.cssText="padding:7px 5px;border-bottom:1px solid #e8ded4;font-weight:"+(k||sum?"700":"400")+";"+(!k&&!sum?"color:#81766e;":"")+(sum?"background:rgba(128,100,80,.08);":"");
   name.style.textAlign="left";percent.style.textAlign=count.style.textAlign="right";
   if(k&&!sum){name.style.borderLeft="4px solid "+colors[Number(c)-1];}
  }
  for(const m of keys)row(labels[Number(m)-1],get(m));
  row("合計",total,true);
 }
 const own=m=>g.win_methods[m]||0;
 const loss=(c,m)=>g.loss_by_course_method[c][m]||0;
 el("h3",selected==="1"?"逃げ率 "+rate(own("1")):"逃し率 "+rate(loss("1","1")),out);
 el("h3","自身の決まり手別勝率",out);
 table(out,own,selected,g.wins);
 el("h3","勝者コース別・決まり手別敗戦率",out);
 for(const c of keys.filter(c=>c!==selected)){
  const section=el("details","",out);section.open=true;
  el("summary",c+"コース｜"+rate(g.winner_courses[c]),section);
  table(section,m=>loss(c,m),c,g.winner_courses[c]);
 }
 el("small","分母：通常着順の出走数。直接の被弾元を特定したものではありません。対象登録 "+data.total+"走。",out);
}
function validate(d){
 if(d.schema_version!==2||!Number.isInteger(d.total)||d.total<0)return false;
 let total=0;
 const count=x=>Number.isInteger(x)&&x>=0;
 const mapOk=m=>m&&typeof m==="object"&&Object.keys(m).every(k=>keys.includes(k)&&count(m[k]));
 for(const c of keys){
  const g=d.courses?.[c];if(!g||![g.starts,g.normal_starts,g.special,g.wins,g.losses].every(count)||g.starts!==g.normal_starts+g.special||g.normal_starts!==g.wins+g.losses||!mapOk(g.win_methods)||!mapOk(g.winner_courses))return false;
  if(Object.values(g.win_methods).reduce((a,b)=>a+b,0)!==g.wins)return false;
  let losses=0;for(const k of keys){const m=g.loss_by_course_method?.[k];if(!mapOk(m)||!count(g.winner_courses[k]))return false;const sum=Object.values(m).reduce((a,b)=>a+b,0);if(sum!==g.winner_courses[k]||(k===c&&sum))return false;losses+=sum;}
  if(losses!==g.losses)return false;total+=g.starts;
 }return total===d.total;
}
for(const c of keys){const b=el("button",c+"C",nav);b.type="button";b.dataset.course=c;b.disabled=true;b.addEventListener("click",()=>{selected=c;render()});}
function partitionValid(d){
 if(!d||d.schema_version!==1||!Object.keys(filterLabels).every(k=>d[k]&&validate(d[k])))return false;
 const parts=["women","mixed","unknown"];
 if(parts.reduce((sum,k)=>sum+d[k].total,0)!==d.all.total)return false;
 for(const c of keys){
  for(const k of ["starts","normal_starts","special","wins","losses"])if(parts.reduce((sum,p)=>sum+d[p].courses[c][k],0)!==d.all.courses[c][k])return false;
  for(const m of keys){
   if(parts.reduce((sum,p)=>sum+(d[p].courses[c].win_methods[m]||0),0)!==(d.all.courses[c].win_methods[m]||0))return false;
   for(const o of keys)if(parts.reduce((sum,p)=>sum+(d[p].courses[c].loss_by_course_method[o][m]||0),0)!==(d.all.courses[c].loss_by_course_method[o][m]||0))return false;
  }
 }
 return true;
}
function enableFilters(d){
 partition=d;
 for(const [k,label] of Object.entries(filterLabels)){
  const b=el("button",label+"（"+d[k].total+"走）",filters);b.type="button";b.dataset.category=k;b.addEventListener("click",()=>{category=k;data=partition[k];render()});
 }
}
fetch("./data/winner-course-analysis-v2.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("HTTP");return r.json()}).then(d=>{if(!validate(d))throw Error("invalid analysis");data=d;for(const b of nav.children)b.disabled=false;render();return fetch("./data/field-analysis-v2.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("HTTP");return r.json()}).then(p=>{if(!partitionValid(p)||p.all.total!==d.total||JSON.stringify(p.all.courses)!==JSON.stringify(d.courses))throw Error("inconsistent partition");enableFilters(p);render()}).catch(()=>{el("small","女子・混合別データは未公開、または確認できません。",filters)})}).catch(()=>{out.textContent="照合済み分析データは未公開、または確認できません。"});
})();
