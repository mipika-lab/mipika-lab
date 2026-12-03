(()=>{"use strict";
const standalone=()=>window.navigator.standalone===true||window.matchMedia("(display-mode: standalone)").matches;
let hiddenAt=0,checking=false;
const clean=()=>{const u=new URL(location.href);u.searchParams.delete("_refresh");return u;};
function refresh(){const u=clean();u.searchParams.set("_refresh",String(Date.now()));location.replace(u.href);}
async function check(){if(checking||document.hidden||!navigator.onLine)return;checking=true;try{
 const u=new URL(location.href);u.searchParams.set("_refresh",String(Date.now()));u.hash="";
 const res=await fetch(u.href,{cache:"no-store"});if(!res.ok)return;
 const html=await res.text(),doc=new DOMParser().parseFromString(html,"text/html");
 const remote=doc.querySelector('meta[name="mipika-release"]')?.content,local=document.querySelector('meta[name="mipika-release"]')?.content;
 if(remote&&local&&remote!==local){refresh();return;}
 // Reload on return after a minute, even when only the data files changed.
 if(standalone()&&hiddenAt&&Date.now()-hiddenAt>=60000){hiddenAt=0;refresh();}
 }catch{}finally{checking=false;}}
if(location.search.includes("_refresh="))history.replaceState(history.state,"",clean().href);
document.addEventListener("visibilitychange",()=>{if(document.hidden)hiddenAt=Date.now();else check();});
window.addEventListener("pageshow",e=>{if(e.persisted){hiddenAt=Date.now()-60000;check();}});
window.addEventListener("online",check);
function addRefreshButton(){
 if(document.getElementById("mipikaManualRefresh"))return;
 const b=document.createElement("button");b.id="mipikaManualRefresh";b.type="button";b.textContent="↻ 更新";b.setAttribute("aria-label","現在のページを最新版に更新");
 b.style.cssText="display:block;margin:8px 12px 8px auto;padding:8px 15px;min-height:40px;border:1px solid #bba797;border-radius:8px;background:#fff;color:#604638;font:700 14px system-ui;cursor:pointer";
 b.addEventListener("click",()=>{if(!navigator.onLine){b.textContent="オフライン";return;}if(document.getElementById("koruneLogout")&&!document.getElementById("koruneLogout").hidden&&!window.confirm("更新すると管理者認証と未保存の入力が解除されます。更新しますか？"))return;b.disabled=true;b.textContent="更新中…";refresh();});
 const header=document.querySelector("header");if(header)header.append(b);else document.body.prepend(b);
}
window.addEventListener("DOMContentLoaded",()=>{addRefreshButton();check();if(standalone())setInterval(check,300000);});
})();