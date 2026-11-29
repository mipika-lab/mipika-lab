(()=>{"use strict";
const root=document.getElementById("v2-live-view");if(!root)return;
const venues="桐生 戸田 江戸川 平和島 多摩川 浜名湖 蒲郡 常滑 津 三国 びわこ 住之江 尼崎 鳴門 丸亀 児島 宮島 徳山 下関 若松 芦屋 福岡 唐津 大村".split(" ");
const day=()=>new Date().toLocaleDateString("sv-SE",{timeZone:"Asia/Tokyo"});
let snapshot=null,busy=false;
function add(tag,text,parent=root){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;}
function render(){
 root.replaceChildren();
 add("h2","みぴか観戦モード");
 const now=Date.now(),date=day(),age=now-Date.parse(snapshot?.collected_at);
 if(!snapshot||snapshot.date!==date||!Number.isFinite(age)||age<0||age>300000){add("p","本日の出走情報は未確認です。公式情報をご確認ください。");return;}
 const rows=snapshot.races;
 if(!rows.length){add("p","取得済みデータに本日の出走予定はありません。");return;}
 for(const r of rows){
  const card=add("div","");card.className="v2-live-race";
  add("h3",venues[r.venue-1]+" "+r.race+"R｜"+r.boat+"号艇",card);
  const deadline=r.deadline?Date.parse(date+"T"+r.deadline+":00+09:00"):NaN;
  const n=Math.ceil((deadline-now)/1000);
  let status=r.status==="cancelled"?"レース中止":r.status==="finished"?"終了":!Number.isFinite(n)?"締切時刻未確認":n<=0?"締切予定時刻経過・結果未確認":"締切予定まで "+[Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
  add("p",status,card);
  if(r.status!=="cancelled"){const a=add("a","公式出走表を確認",card);a.href="https://www.boatrace.jp/owpc/pc/race/racelist?rno="+r.race+"&jcd="+String(r.venue).padStart(2,"0")+"&hd="+date.replaceAll("-","");a.target="_blank";a.rel="noopener noreferrer";
  const video=add("a",r.status==="finished"?"公式リプレイを探す":"公式ライブを探す",card);
  video.href="https://boatcast.jp/";video.target="_blank";video.rel="noopener noreferrer";video.setAttribute("aria-label",venues[r.venue-1]+"の"+video.textContent+"（BOATCAST）");
  }
 }
 add("small","取得日時："+snapshot.collected_at+"｜映像配信状態は未確認");
}
async function refresh(){
 if(busy)return;busy=true;const date=day();
 try{const res=await fetch("./data/live_v2/"+date.replaceAll("-","")+".json",{cache:"no-store"});if(!res.ok)throw Error("HTTP "+res.status);const d=await res.json();
 if(d.schema_version!==1||d.racer_id!==5264||d.date!==date||!Array.isArray(d.races)||!Number.isFinite(Date.parse(d.collected_at)))throw Error("invalid snapshot");
 const keys=new Set();
 for(const r of d.races){if(!r||![[r.venue,24],[r.race,12],[r.boat,6]].every(([v,max])=>Number.isInteger(v)&&v>=1&&v<=max)||!["scheduled","cancelled","finished"].includes(r.status)||(r.deadline!==null&&!/^([01]\d|2[0-3]):[0-5]\d$/.test(r.deadline)))throw Error("invalid entry");const k=r.venue+":"+r.race;if(keys.has(k))throw Error("duplicate entry");keys.add(k);}
 snapshot=d;
 }catch(e){snapshot=null;}finally{busy=false;render();}
}
render();refresh();setInterval(()=>{if(!document.hidden)render()},1000);setInterval(()=>{if(!document.hidden)refresh()},30000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)refresh()});
})();
