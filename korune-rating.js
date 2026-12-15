(()=>{"use strict";
const fields=[["出足","departure"],["行き足","acceleration"],["伸び足","stretch"],["総合","overall"]];
const api="https://api.github.com/repos/mipika-lab/mipika-lab";
let credential="",entries=[],context={},generation=0;
const drafts=new Map();
let saving=false;
const scoreSet=d=>Object.fromEntries(fields.map(([,f])=>[f,(f==="overall"?overallGrade(d?.scores?.[f]):d?.scores?.[f])??null]));
const el=id=>document.getElementById(id);
const validScore=n=>Number.isInteger(n)&&n>=1&&n<=5;
const grades=["D","C","B","A","S"];
const overallGrade=v=>validScore(v)?grades[v-1]:grades.includes(v)?v:null;
function identity(e){const c=e?.motor_cycle_start;return Number.isInteger(e?.motor_number)&&e.motor_number>0&&/^\d{4}-\d{2}-\d{2}$/.test(c||"")&&c<=context.date?context.venue+"-"+e.motor_number+"-"+c:null;}
function path(key){return "data/korune-ratings/"+key+".json";}
async function request(p,method="GET",body){const r=await fetch(api+p,{method,headers:{Authorization:"Bearer "+credential,Accept:"application/vnd.github+json","Content-Type":"application/json"},cache:"no-store",...(body?{body:JSON.stringify(body)}:{})});if(!r.ok){const err=Error("HTTP "+r.status);err.status=r.status;throw err;}return r.json();}
function dateJST(){return new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());}
function valid(d,key){return d&&d.key===key&&/^\d{4}-\d{2}-\d{2}$/.test(d.updated_date)&&d.updated_date<=context.date&&fields.every(([,f])=>d.scores?.[f]==null||(f==="overall"?overallGrade(d.scores[f])!==null:validScore(d.scores[f])));}
function cached(key){try{const d=JSON.parse(localStorage.getItem("mipika-public-rating:"+key)||"null");return valid(d,key)?d:null;}catch{return null;}}
async function read(key){const local=cached(key);try{const r=await fetch("./"+path(key),{cache:"no-store"});if(!r.ok)return local;const d=await r.json();if(!valid(d,key))return local;return local&&local.updated_at>d.updated_at?local:d;}catch{return local;}}
async function saveBatch(changes){
 const stamp=new Date().toISOString(),day=dateJST();
 const records=changes.map(({key,scores})=>({key,scores,updated_date:day,updated_at:stamp}));
 if(!records.length)return [];
 for(let attempt=0;attempt<4;attempt++){
  const head=(await request("/git/ref/heads/main")).object.sha;
  for(const change of changes){
   if(!Object.hasOwn(change,"baseline"))throw Error("評価の比較情報がありません");
   let current=null;
   try{const file=await request("/contents/"+path(change.key)+"?ref="+encodeURIComponent(head));current=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(file.content.replace(/\s/g,"")),c=>c.charCodeAt(0))));}catch(e){if(e.status!==404)throw e;}
   if(JSON.stringify(scoreSet(current))!==JSON.stringify(change.baseline))throw Error("他の端末で評価が更新されました："+change.key+"。再読込して確認してください");
  }
  const base=(await request("/git/commits/"+head)).tree.sha;
  const tree=await request("/git/trees","POST",{base_tree:base,tree:records.map(d=>({path:path(d.key),mode:"100644",type:"blob",content:JSON.stringify(d,null,2)+"\n"}))});
  const commit=await request("/git/commits","POST",{message:"Update Korune motor ratings ("+records.length+")",tree:tree.sha,parents:[head]});
  try{await request("/git/refs/heads/main","PATCH",{sha:commit.sha,force:false});}
  catch(e){if((e.status===409||e.status===422)&&attempt<3)continue;throw e;}
  for(const d of records){try{localStorage.setItem("mipika-public-rating:"+d.key,JSON.stringify(d));}catch{}}
  return records;
 }
 throw Error("同時更新が続いています。再度保存してください");
}
async function render(next,ctx){if(saving)return;entries=next;context=ctx;const id=++generation,root=el("koruneRatingGrid");if(!root)return;
 const keys=Array.from({length:6},(_,i)=>identity(entries.find(e=>e.lane===i+1)));
 const data=await Promise.all(keys.map(k=>k?read(k):null));if(id!==generation)return;
 root.replaceChildren();const table=document.createElement("table"),body=document.createElement("tbody"),head=document.createElement("tr");
 for(const label of ["足評価","1","2","3","4","5","6"]){const th=document.createElement("th");th.textContent=label;head.append(th);}body.append(head);
 const inputs=Array.from({length:6},()=>({}));
 for(const [label,f] of [...fields,["最終評価日","updated_date"]]){
 const tr=document.createElement("tr"),th=document.createElement("th");th.textContent=label;tr.append(th);
 for(let i=0;i<6;i++){const td=document.createElement("td");const d=data[i];if(f==="updated_date"){td.textContent=d?d.updated_date.slice(5).replace("-","/"):"—";}else if(credential&&keys[i]&&context.date===dateJST()){const select=document.createElement("select");for(const v of (f==="overall"?["","S","A","B","C","D"]:["","1","2","3","4","5"])){const o=document.createElement("option");o.value=v;o.textContent=v||"—";select.append(o);}select.value=(f==="overall"?overallGrade(d?.scores?.[f]):d?.scores?.[f])??"";const draftKey=context.date+":"+keys[i];const draft=drafts.get(draftKey);if(draft)select.value=draft.scores[f]??"";select.setAttribute("aria-label",(i+1)+"号艇 "+label);inputs[i][f]=select;select.addEventListener("change",()=>{const scores=Object.fromEntries(fields.map(([,field])=>[field,inputs[i][field].value?(field==="overall"?inputs[i][field].value:Number(inputs[i][field].value)):null]));const baseline=drafts.get(draftKey)?.baseline??scoreSet(data[i]);if(JSON.stringify(scores)===JSON.stringify(baseline))drafts.delete(draftKey);else drafts.set(draftKey,{scores,baseline});});td.append(select);}else{td.textContent=(f==="overall"?overallGrade(d?.scores?.[f]):d?.scores?.[f])??"—";}tr.append(td);}body.append(tr);}
 if(credential&&context.date===dateJST()){
 const tr=document.createElement("tr"),th=document.createElement("th");th.textContent="公開";tr.append(th);
 const td=document.createElement("td");td.colSpan=6;
 const b=document.createElement("button");b.textContent="変更した評価をまとめて保存";td.append(b);tr.append(td);body.append(tr);
 const scoresAt=i=>Object.fromEntries(fields.map(([,f])=>[f,inputs[i][f].value?(f==="overall"?inputs[i][f].value:Number(inputs[i][f].value)):null]));
 const baseline=i=>drafts.get(context.date+":"+keys[i])?.baseline??scoreSet(data[i]);
 b.onclick=async()=>{
  if(id!==generation||saving)return;
  if(context.date!==dateJST()){el("koruneRatingStatus").textContent="日付が変わりました。新しい出走表を開いてください";return;}
  const changes=keys.flatMap((key,i)=>{if(!key)return [];const scores=scoresAt(i);return JSON.stringify(scores)===JSON.stringify(baseline(i))?[]:[{key,scores,i,baseline:baseline(i)}];});
  if(!changes.length){el("koruneRatingStatus").textContent="変更された評価はありません";return;}
  saving=true;b.disabled=true;const controls=Object.values(inputs).flatMap(x=>Object.values(x));controls.forEach(x=>x.disabled=true);
  try{const saved=await saveBatch(changes);for(const d of saved){for(const {key,i} of changes){if(key===d.key){drafts.delete(context.date+":"+key);data[i]=d;body.querySelectorAll("tr")[5].children[i+1].textContent=d.updated_date.slice(5).replace("-","/");}}}
   if(id===generation)el("koruneRatingStatus").textContent=saved.length+"基を一括保存済み（他端末は公開反映後）";
  }catch(e){if(id===generation)el("koruneRatingStatus").textContent="保存失敗："+e.message+"（入力内容は保持しています）";}
  finally{saving=false;b.disabled=false;controls.forEach(x=>x.disabled=false);}
 };
 }

 table.append(body);root.append(table);el("koruneRatingStatus").textContent=!keys.some(Boolean)?"モーター交換日未確認：安全のため評価入力を停止中。交換日データの更新が必要です。":keys.some(k=>!k)?"一部のモーター交換日未確認：確認済みの艇のみ評価可能":"未評価は —";
}
async function login(){const input=el("koruneToken");credential=input.value.trim();input.value="";try{if(!/^github_pat_[A-Za-z0-9_]+$/.test(credential))throw Error("専用トークンが必要");const r=await fetch("https://api.github.com/user",{headers:{Authorization:"Bearer "+credential},cache:"no-store"});const u=await r.json();if(!r.ok||u.login?.toLowerCase()!=="mipika-lab")throw Error("管理者認証失敗");const repo=await request("");if(!repo.permissions?.push)throw Error("書き込み権限なし");el("koruneLogin").hidden=true;el("koruneLogout").hidden=false;render(entries,context);}catch(e){credential="";el("koruneRatingStatus").textContent=e.message;}}
window.KoruneRating={render};
document.addEventListener("DOMContentLoaded",()=>{el("koruneLoginButton")?.addEventListener("click",login);el("koruneLogout")?.addEventListener("click",()=>{if(saving)return;drafts.clear();credential="";el("koruneLogin").hidden=false;el("koruneLogout").hidden=true;render(entries,context);});});
})();