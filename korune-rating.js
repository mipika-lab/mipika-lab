(()=>{"use strict";
const fields=[["出足","departure"],["行き足","acceleration"],["伸び足","stretch"],["総合","overall"]];
const api="https://api.github.com/repos/mipika-lab/mipika-lab";
let credential="",entries=[],context={},generation=0;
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
async function save(key,scores){
 let sha;try{sha=(await request("/contents/"+path(key)+"?ref=main")).sha;}catch(e){if(e.status!==404)throw e;}
 const d={key,scores,updated_date:dateJST(),updated_at:new Date().toISOString()};
 const bytes=new TextEncoder().encode(JSON.stringify(d,null,2)+"\n");
 const content=btoa(Array.from(bytes,b=>String.fromCharCode(b)).join(""));
 await request("/contents/"+path(key),"PUT",{message:"Update Korune motor rating "+key,content,branch:"main",...(sha?{sha}:{})});
 try{localStorage.setItem("mipika-public-rating:"+key,JSON.stringify(d));}catch{}
 return d;
}
async function render(next,ctx){entries=next;context=ctx;const id=++generation,root=el("koruneRatingGrid");if(!root)return;
 const keys=Array.from({length:6},(_,i)=>identity(entries.find(e=>e.lane===i+1)));
 const data=await Promise.all(keys.map(k=>k?read(k):null));if(id!==generation)return;
 root.replaceChildren();const table=document.createElement("table"),body=document.createElement("tbody"),head=document.createElement("tr");
 for(const label of ["足評価","1","2","3","4","5","6"]){const th=document.createElement("th");th.textContent=label;head.append(th);}body.append(head);
 const inputs=Array.from({length:6},()=>({}));
 for(const [label,f] of [...fields,["最終評価日","updated_date"]]){
 const tr=document.createElement("tr"),th=document.createElement("th");th.textContent=label;tr.append(th);
 for(let i=0;i<6;i++){const td=document.createElement("td");const d=data[i];if(f==="updated_date"){td.textContent=d?d.updated_date.slice(5).replace("-","/"):"—";}else if(credential&&keys[i]&&context.date===dateJST()){const select=document.createElement("select");for(const v of (f==="overall"?["","S","A","B","C","D"]:["","1","2","3","4","5"])){const o=document.createElement("option");o.value=v;o.textContent=v||"—";select.append(o);}select.value=(f==="overall"?overallGrade(d?.scores?.[f]):d?.scores?.[f])??"";select.setAttribute("aria-label",(i+1)+"号艇 "+label);inputs[i][f]=select;td.append(select);}else{td.textContent=(f==="overall"?overallGrade(d?.scores?.[f]):d?.scores?.[f])??"—";}tr.append(td);}body.append(tr);}
 if(credential&&context.date===dateJST()){const tr=document.createElement("tr");const th=document.createElement("th");th.textContent="公開";tr.append(th);for(let i=0;i<6;i++){const td=document.createElement("td");if(keys[i]){const b=document.createElement("button");b.textContent="保存";b.onclick=async()=>{b.disabled=true;try{const scores=Object.fromEntries(fields.map(([,f])=>[f,inputs[i][f].value?(f==="overall"?inputs[i][f].value:Number(inputs[i][f].value)):null]));const d=await save(keys[i],scores);body.querySelectorAll("tr")[5].children[i+1].textContent=d.updated_date.slice(5).replace("-","/");el("koruneRatingStatus").textContent="公開保存済み（この端末では即時連動・他端末は公開反映後）";}catch(e){el("koruneRatingStatus").textContent="保存失敗："+e.message;}finally{b.disabled=false;}};td.append(b);}tr.append(td);}body.append(tr);}
 table.append(body);root.append(table);el("koruneRatingStatus").textContent=keys.some(Boolean)?"未評価は —":"モーター交換日未確認・評価未表示";
}
async function login(){const input=el("koruneToken");credential=input.value.trim();input.value="";try{if(!/^github_pat_[A-Za-z0-9_]+$/.test(credential))throw Error("専用トークンが必要");const r=await fetch("https://api.github.com/user",{headers:{Authorization:"Bearer "+credential},cache:"no-store"});const u=await r.json();if(!r.ok||u.login?.toLowerCase()!=="mipika-lab")throw Error("管理者認証失敗");const repo=await request("");if(!repo.permissions?.push)throw Error("書き込み権限なし");el("koruneLogin").hidden=true;el("koruneLogout").hidden=false;render(entries,context);}catch(e){credential="";el("koruneRatingStatus").textContent=e.message;}}
window.KoruneRating={render};
document.addEventListener("DOMContentLoaded",()=>{el("koruneLoginButton")?.addEventListener("click",login);el("koruneLogout")?.addEventListener("click",()=>{credential="";el("koruneLogin").hidden=false;el("koruneLogout").hidden=true;render(entries,context);});});
})();