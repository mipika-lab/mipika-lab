(()=>{"use strict";
const root=document.getElementById("v2-winner-analysis");if(!root)return;
const labels=["逃げ","差し","まくり","まくり差し","抜き","恵まれ"];
const keys=["1","2","3","4","5","6"];
function el(tag,text,parent=root){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;}
el("h2","コース別・決まり手分析");
const nav=el("div","");nav.className="v2-winner-nav";
const out=el("div","");out.textContent="照合済み分析データを確認中…";
let data=null,selected="1";
function render(){
 if(!data)return;
 out.replaceChildren();
 for(const b of nav.children)b.setAttribute("aria-pressed",String(b.dataset.course===selected));
 const g=data.courses[selected],n=g.normal_starts;
 el("p",selected+"コース｜通常 "+n+"走／特殊着順 "+g.special+"走",out);
 const rate=k=>n?(100*k/n).toFixed(1)+"%（"+k+"回）":"—";
 const colors=["#ffffff","#171717","#ed292f","#2465dc","#ffdf00","#159447"];
 function bar(parent,label,k,c,separator=" "){
  const row=el("div","",parent);row.className="v2-winner-bar-row";
  el("span",label+separator+rate(k),row);
  const track=el("div","",row);track.className="v2-winner-track";track.setAttribute("aria-hidden","true");
  const fill=el("div","",track);fill.className="v2-winner-fill";
  fill.setAttribute("style","width:"+(n?100*k/n:0)+"%;background:"+colors[Number(c)-1]);
 }
 const own=m=>g.win_methods[m]||0;
 const loss=(c,m)=>g.loss_by_course_method[c][m]||0;
 el("h3",selected==="1"?"逃げ率 "+rate(own("1")):"逃し率 "+rate(loss("1","1")),out);
 el("h3","自身の決まり手別勝率",out);
 for(const m of keys)bar(out,labels[Number(m)-1],own(m),selected,"：");
 el("h3","勝者コース別・決まり手別敗戦率",out);
 for(const c of keys.filter(c=>c!==selected)){
  const section=el("details","",out);section.open=true;
  el("summary",c+"コース｜"+rate(g.winner_courses[c]),section);
  const grid=el("div","",section);grid.className="v2-winner-grid";
  for(const m of keys)bar(grid,labels[Number(m)-1],loss(c,m),c);
 }
 el("small","分母：通常着順の出走数。直接の被弾元を特定したものではありません。対象登録 "+data.total+"走。",out);
}
function validate(d){
 if(d.schema_version!==2||!Number.isInteger(d.total)||d.total<=0)return false;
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
fetch("./data/winner-course-analysis-v2.json",{cache:"no-cache"}).then(r=>{if(!r.ok)throw Error("HTTP");return r.json()}).then(d=>{if(!validate(d))throw Error("invalid analysis");data=d;for(const b of nav.children)b.disabled=false;render()}).catch(()=>{out.textContent="照合済み分析データは未公開、または確認できません。"});
})();
