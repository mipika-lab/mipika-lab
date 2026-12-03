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
window.addEventListener("DOMContentLoaded",()=>{check();if(standalone())setInterval(check,300000);});
})();