(()=>{"use strict";
const root=document.getElementById("v2-live-view");if(!root)return;
const venues="桐生 戸田 江戸川 平和島 多摩川 浜名湖 蒲郡 常滑 津 三国 びわこ 住之江 尼崎 鳴門 丸亀 児島 宮島 徳山 下関 若松 芦屋 福岡 唐津 大村".split(" ");
const day=()=>new Date().toLocaleDateString("sv-SE",{timeZone:"Asia/Tokyo"});
let snapshot=null,busy=false,player=null,playerKey=null,playerRequested=false;
const playerHost=document.createElement("div");playerHost.className="v2-live-player";root.parentNode.insertBefore(playerHost,root.nextSibling);
function clearPlayer(){playerHost.replaceChildren();player=null;playerKey=null;playerRequested=false;}
function syncPlayer(r,date){
 const v=r?.video;
 if(!v||v.provider!=="youtube"||v.embeddable!==true||v.verified_official!==true||v.date!==date||v.venue!==r.venue||typeof v.id!=="string"||! /^[A-Za-z0-9_-]{11}$/.test(v.id)){clearPlayer();return;}
 const key=date+":"+r.venue+":"+v.id;
 if(playerKey===key)return;
 clearPlayer();playerKey=key;
 const heading=add("h3",venues[r.venue-1]+"｜公式YouTube映像",playerHost);
 const b=add("button","研究所内で再生",playerHost);b.type="button";
 b.addEventListener("click",()=>{if(playerRequested)return;playerRequested=true;const frame=document.createElement("iframe");frame.title=venues[r.venue-1]+" 公式YouTube";frame.src="https://www.youtube-nocookie.com/embed/"+v.id;frame.setAttribute("allow","encrypted-media; picture-in-picture; fullscreen");frame.setAttribute("allowfullscreen","");frame.setAttribute("referrerpolicy","strict-origin-when-cross-origin");frame.setAttribute("style","width:100%;aspect-ratio:16/9;border:0");playerHost.append(frame);player=frame;b.disabled=true;});
 const link=add("a","再生できない場合はYouTubeで視聴",playerHost);link.href="https://www.youtube.com/watch?v="+v.id;link.target="_blank";link.rel="noopener noreferrer";
}
function add(tag,text,parent=root){const e=document.createElement(tag);e.textContent=text;parent.append(e);return e;}
function renderExhibition(parent,r,date){
 const official=r.official_exhibition;
 const age=Date.now()-Date.parse(official?.collected_at);
 const validOfficial=r.official_exhibition_status==="observed"&&official?.source==="boatrace.jp"&&official.date===date&&official.venue===r.venue&&official.race===r.race&&official.status==="complete"&&Number.isFinite(age)&&age>=0&&age<=120000&&Array.isArray(official.rows)&&official.rows.length===6&&new Set(official.rows.map(x=>x?.boat)).size===6&&new Set(official.rows.map(x=>x?.course)).size===6&&official.rows.every(x=>x&&Number.isInteger(x.boat)&&x.boat>=1&&x.boat<=6&&Number.isInteger(x.course)&&x.course>=1&&x.course<=6&&Number.isFinite(x.exhibition_time)&&x.exhibition_time>0&&Number.isFinite(x.start_timing)&&Number.isFinite(x.tilt));
 const d=validOfficial?official:r.exhibition;
 if(validOfficial){
  add("p","公式直前情報｜取得日時："+official.collected_at,parent);
  if(Array.isArray(r.official_exhibition_differences)&&r.official_exhibition_differences.length) add("p","補助データとの差異あり（"+r.official_exhibition_differences.length+"項目）。公式取得値を表示。",parent);
 }else{
  add("p",r.official_exhibition_status==="observed"?"公式データの鮮度・整合性未確認｜補助データを確認": "公式データ未取得｜補助データを確認",parent);
  if(d)add("small","補助データ：配信元の更新時刻は未確認。最新値とは限りません。",parent);
 }
 if(!d||d.date!==date||d.venue!==r.venue||d.race!==r.race||!Array.isArray(d.rows)||!["complete","partial"].includes(d.status)){
  add("p","展示データ未取得",parent);return;
 }
 const byBoat=new Map(),courses=new Set();
 for(const row of d.rows){
  if(!row||!Number.isInteger(row.boat)||row.boat<1||row.boat>6||byBoat.has(row.boat)||(row.course!==null&&(!Number.isInteger(row.course)||row.course<1||row.course>6||courses.has(row.course)))){
   add("p","展示データの整合性未確認",parent);return;
  }
  if(row.course!==null)courses.add(row.course);
  byBoat.set(row.boat,row);
 }
 const table=add("table","",parent);table.style.width="100%";table.style.fontSize="0.85em";table.style.tableLayout="fixed";
 const caption=add("caption","6艇比較｜"+(d.status==="complete"?"主要項目取得済み":"一部未取得"),table);
 const head=add("thead","",table),hr=add("tr","",head);
 for(const name of ["艇","展示","ST","進入","チルト"]) {const th=add("th",name,hr);th.scope="col";}
 const body=add("tbody","",table);
 const colors=["#ffffff","#171717","#ed292f","#2465dc","#ffdf00","#159447"];
 const format=(n,places)=>Number.isFinite(n)?n.toFixed(places):"—";
 for(let boat=1;boat<=6;boat++){
  const row=byBoat.get(boat)||{},tr=add("tr","",body);
  const cell=add("th",String(boat),tr);cell.scope="row";cell.style.backgroundColor=colors[boat-1];cell.style.color=boat===1||boat===5?"#111111":"#ffffff";
  if(boat===r.boat){tr.style.fontWeight="bold";tr.setAttribute("aria-label",boat+"号艇 登みひ果");}
  const st=Number.isFinite(row.start_timing)?(row.start_timing<0?"F":"")+Math.abs(row.start_timing).toFixed(2).replace(/^0/,""):"—";
  for(const value of [row.exhibition_time>0?format(row.exhibition_time,2):"—",st,Number.isInteger(row.course)?String(row.course):"—",format(row.tilt,1)])add("td",value,tr);
 }
 add("small","太字：登みひ果｜—：未取得｜展示STは本番STとは別｜周回・直線タイムは取得元未確定｜出典："+(validOfficial?"BOAT RACE公式":"BoatraceOpenAPI（非公式）"),parent);
}
function renderOriginal(parent,r,date){
 if(r.venue!==13)return;
 const panel=add("div","",parent);panel.className="v2-original-exhibition";
 add("h4","尼崎オリジナル展示",panel);
 const d=r.original_exhibition_candidate,age=Date.now()-Date.parse(d?.collected_at);
 if(!d||d.schema_version!==1||d.date!==date||d.venue!==13||d.race!==r.race||!Number.isFinite(age)||age<0||age>120000||!Array.isArray(d.rows)||d.rows.length!==6||!["complete","partial"].includes(d.status)){
  add("p","独自展示データ未取得・更新時刻未確認",panel);return;
 }
 if(d.reviewed!==true){add("p","独自展示データ照合待ち（数値は未公開）",panel);return;}
 const rows=d.rows;
 if(new Set(rows.map(x=>x?.boat)).size!==6||!rows.every(x=>x&&Number.isInteger(x.boat)&&x.boat>=1&&x.boat<=6&&["lap_time","turn_time"].every(k=>x[k]===null||(Number.isFinite(x[k])&&x[k]>0)))){
  add("p","独自展示データの整合性未確認",panel);return;
 }
 const table=add("table","",panel);table.style.width="100%";table.style.tableLayout="fixed";
 const head=add("tr","",add("thead","",table));
 for(const label of ["艇","1周（秒）","まわり足（秒）"])add("th",label,head).scope="col";
 const body=add("tbody","",table);
 const colors=["#ffffff","#171717","#ed292f","#2465dc","#ffdf00","#159447"];
 for(const x of [...rows].sort((a,b)=>a.boat-b.boat)){
  const tr=add("tr","",body),th=add("th",String(x.boat),tr);th.scope="row";th.style.backgroundColor=colors[x.boat-1];th.style.color=[1,5].includes(x.boat)?"#111":"#fff";
  if(x.boat===r.boat)tr.style.fontWeight="bold";
  for(const k of ["lap_time","turn_time"])add("td",x[k]===null?"—":x[k].toFixed(2),tr);
 }
 add("small","出典：尼崎公式｜取得日時："+d.collected_at+"｜—：未掲載",panel);
}
function renderWeather(parent,r,date){
 const panel=add("div","",parent);panel.className="v2-water-weather";
 add("h4","水面気象情報",panel);
 const w=r.water_weather,age=Date.now()-Date.parse(w?.collected_at);
 if(!w||w.source!=="boatrace.jp"||w.date!==date||w.venue!==r.venue||w.requested_race!==r.race||!Number.isInteger(w.observation_race)||w.observation_race<1||w.observation_race>r.race||!Number.isFinite(age)||age<0||age>120000||!Number.isFinite(w.wind_speed_mps)||w.wind_speed_mps<0||w.wind_speed_mps>60){
  add("p","気象情報未取得・更新時刻未確認",panel);return;
 }
 add("p",w.observation_race+"R時点の公式掲載値"+(w.observation_race!==r.race?"（対象レースとは異なる観測時点）":""),panel);
 const wind=w.wind_speed_mps===0?"無風":"風向未確認";
 const metric=(value,unit)=>Number.isFinite(value)?value+unit:"未取得";
 const dl=add("dl","",panel);dl.style.display="grid";dl.style.gridTemplateColumns="repeat(2,minmax(0,1fr))";
 for(const [label,value] of [["風速",metric(w.wind_speed_mps," m/s")],["風向",wind],["波高",w.wave_height_cm>=0?metric(w.wave_height_cm," cm"):"未取得"],["気温",metric(w.air_temperature_c,"℃")],["水温",metric(w.water_temperature_c,"℃")]]){
  add("dt",label,dl);add("dd",value,dl);
 }
 add("small","出典：BOAT RACE公式｜取得日時："+w.collected_at+"｜観測時刻そのものではありません。",panel);
}
function renderTide(parent,r,date){
 const t=r.tide_context;
 if(!t||t.reference_only!==true||t.source!=="JMA"||t.kind!=="prediction"||t.date!==date||t.venue!==r.venue||!t.station_name||!t.datum||!Array.isArray(t.samples)||t.samples.length!==24)return;
 if(!t.samples.every((p,i)=>p&&p.at===date+"T"+String(i).padStart(2,"0")+":00:00+09:00"&&Number.isFinite(p.height_cm)))return;
 const panel=add("div","",parent);panel.className="v2-tide-context";
 add("h4","潮汐情報（参考予測）",panel);
 add("p","観測地点："+t.station_name+"｜競走水面の実測値ではありません。",panel);
 const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
 svg.setAttribute("viewBox","0 0 320 160");svg.setAttribute("role","img");svg.setAttribute("aria-label","24時間の予測潮位グラフ");svg.style.width="100%";panel.append(svg);
 const values=t.samples.map(p=>p.height_cm),lo=Math.min(...values),hi=Math.max(...values),range=Math.max(1,hi-lo);
 const x=i=>32+i*276/23,y=h=>124-(h-lo)/range*104;
 function el(tag,attrs,label){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(label!==undefined)e.textContent=label;svg.append(e);return e;}
 for(const h of [lo,hi]){el("line",{x1:32,x2:308,y1:y(h),y2:y(h),stroke:"currentColor",opacity:.2});el("text",{x:29,y:y(h)+3,"text-anchor":"end","font-size":9,fill:"currentColor"},h);}
 el("polyline",{points:values.map((h,i)=>x(i)+","+y(h)).join(" "),fill:"none",stroke:"#398ac9","stroke-width":2.5});
 for(const i of [0,6,12,18,23])el("text",{x:x(i),y:145,"text-anchor":"middle","font-size":10,fill:"currentColor"},i+"時");
 const match=/^([01]\d|2[0-3]):([0-5]\d)$/.exec(r.deadline||"");
 if(match){const h=Number(match[1])+Number(match[2])/60;if(h<=23){el("line",{x1:x(h),x2:x(h),y1:12,y2:128,stroke:"#d97736","stroke-dasharray":"4 3"});el("text",{x:x(h),y:10,"text-anchor":"middle","font-size":10,fill:"currentColor"},"締切");}}
 const trend={rising:"上げ潮",falling:"下げ潮",flat:"変化なし"}[t.trend];
 if(trend&&Number.isFinite(t.reference_height_cm)&&match&&t.at===date+"T"+r.deadline+":00+09:00")add("p","締切予定時刻の参考潮位："+t.reference_height_cm+" cm｜"+trend,panel);
 if(Array.isArray(t.extrema))for(const e of t.extrema){if(e&&["high","low"].includes(e.kind)&&typeof e.at==="string"&&e.at.startsWith(date+"T")&&Number.isFinite(e.height_cm))add("p",(e.kind==="high"?"満潮":"干潮")+" "+e.at.slice(11,16)+"｜"+e.height_cm+" cm",panel);}
 add("small","出典：気象庁｜基準面："+t.datum+"｜潮位は予測値",panel);
}
function render(){
 root.replaceChildren();
 add("h2","みぴか観戦モード");
 const now=Date.now(),date=day(),age=now-Date.parse(snapshot?.collected_at);
 if(!snapshot||snapshot.date!==date||!Number.isFinite(age)||age<0||age>300000){clearPlayer();add("p","本日の出走情報は未確認です。公式情報をご確認ください。");return;}
 const rows=snapshot.races;
 if(!rows.length){clearPlayer();add("p","取得済みデータに本日の出走予定はありません。");return;}
 const eligible=rows.filter(r=>r.status==="scheduled");
 const candidate=eligible.find(r=>r.video?.verified_official===true&&r.video?.embeddable===true);
 syncPlayer(candidate,date);
 for(const r of rows){
  const card=add("div","");card.className="v2-live-race";
  add("h3",venues[r.venue-1]+" "+r.race+"R｜"+r.boat+"号艇",card);
  const deadline=r.deadline?Date.parse(date+"T"+r.deadline+":00+09:00"):NaN;
  const n=Math.ceil((deadline-now)/1000);
  let status=r.status==="cancelled"?"レース中止":r.status==="finished"?"終了":!Number.isFinite(n)?"締切時刻未確認":n<=0?"締切予定時刻経過・結果未確認":"締切予定まで "+[Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(x=>String(x).padStart(2,"0")).join(":");
  add("p",status,card);
  if(r.status!=="cancelled"){const a=add("a","公式出走表を確認",card);a.href="https://www.boatrace.jp/owpc/pc/race/racelist?rno="+r.race+"&jcd="+String(r.venue).padStart(2,"0")+"&hd="+date.replaceAll("-","");a.target="_blank";a.rel="noopener noreferrer";
  const jo=String(r.venue).padStart(2,"0"),ymd=date.replaceAll("-","");
  const exhibition=add("div","",card);exhibition.className="v2-exhibition-links";
  add("h4","展示研究",exhibition);
  renderExhibition(exhibition,r,date);
  renderOriginal(exhibition,r,date);
  renderWeather(exhibition,r,date);
  renderTide(exhibition,r,date);
  const before=add("a","公式展示データ（外部）",exhibition);before.href="https://www.boatrace.jp/owpc/pc/race/beforeinfo?hd="+ymd+"&jcd="+jo+"&rno="+r.race;before.target="_blank";before.rel="noopener noreferrer";
  const replay=add("a","展示リプレイを確認（外部）",exhibition);replay.href="https://race.boatcast.jp/replay?jo="+jo+"&md=T&race="+r.race+"&ymd="+ymd;replay.target="_blank";replay.rel="noopener noreferrer";
  add("small","展示映像の公開状況は公式ページで確認してください。",exhibition);
  const main=add("div","",card);main.className="v2-main-race-links";
  add("h4","本番研究",main);
  const video=add("a",r.status==="finished"?"公式本番リプレイ（外部）":"開催場の公式ライブ（外部）",main);
  video.href=r.status==="finished"?"https://race.boatcast.jp/replay?jo="+jo+"&race="+r.race+"&ymd="+ymd:"https://race.boatcast.jp/?jo="+jo;video.target="_blank";video.rel="noopener noreferrer";
  const links=add("nav","",main);links.className="v2-video-navigation";links.setAttribute("aria-label","公式映像切り替え");links.style.cssText="display:flex;flex-wrap:wrap;gap:12px;margin:8px 0";
  for(const [kind,label,url] of [
   ["live","ライブ", "https://race.boatcast.jp/?jo="+jo],
   ["exhibition","展示リプレイ","https://race.boatcast.jp/replay?jo="+jo+"&md=T&race="+r.race+"&ymd="+ymd],
   ...(r.status==="finished"?[["result","本番リプレイ","https://race.boatcast.jp/replay?jo="+jo+"&race="+r.race+"&ymd="+ymd]]:[])
  ]){const link=add("a",label,links);link.dataset.videoKind=kind;link.href=url;link.target="_blank";link.rel="noopener noreferrer";}
  add("small","公式サイトで視聴｜公開状況・再生可否は公式側で確認してください。研究所内で再生できない場合もこのリンクを利用できます。",main);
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
