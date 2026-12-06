let context=window.raceProgramContext??null,serial=0,rosterState=null;
function rateOnly(d,c){
 if(d?.schema_version!==1||d.source!=="official_rates"||d.date!==c.date||d.venue!==c.venue||(d.meeting_verified!==true&&!(d.meeting_verified===false&&(d.source_title_matched===true||d.roster_identity==="exact_roster")))||d.meeting_title!==c.meetingTitle||!Array.isArray(d.rows)||new Set(d.rows.map(r=>r.registration)).size!==d.rows.length)throw Error("unverified rates");
 const at=Date.parse(d.observed_at),now=Date.now();
 if(!Number.isFinite(at)||at>now||new Date(at+9*3600000).toISOString().slice(0,10)!==c.date)throw Error("wrong-day rates");
 const ranked=d.rows.filter(r=>!r.excluded&&Number.isInteger(r.starts)&&r.starts>0&&r.starts<=30&&Number.isInteger(r.points));
 const ranks=new Map(ranked.map(r=>[r.registration,1+ranked.filter(x=>x.points*r.starts>r.points*x.starts).length]));
 return {rows:c.entries.map(e=>{
 const r=d.rows.find(x=>String(x.registration)===String(e.registration));
 if(!r)return {lane:e.lane};
 if(r.excluded===true)return {lane:e.lane,excluded:true};
 if(!Number.isInteger(r.starts)||r.starts<0||r.starts>30||!Number.isFinite(r.points)||(r.starts===0&&r.points!==0))return {lane:e.lane};
 return {lane:e.lane,starts:r.starts,rate:r.starts?r.points/r.starts:null,rank:ranks.get(r.registration)??null};
 }),observed_at:d.observed_at,verified:d.meeting_verified===true,sourceDate:d.source_data_date??null,finalSnapshot:d.qualification_final_snapshot===true};
}
const el=id=>document.getElementById(id);
function pointchart(d,c){
 if(d?.schema_version!==1||d.source!=="official_pointchart"||d.date!==c.date||d.venue!==c.venue||d.race!==c.race||d.meeting_title!==c.meetingTitle||!Array.isArray(d.rows)||d.rows.length!==6||!Number.isInteger(d.through_race)||d.through_race<0||d.through_race>12)throw Error("chart identity");
 const at=Date.parse(d.observed_at);
 if(!Number.isFinite(at)||at>Date.now()||new Date(at+9*3600000).toISOString().slice(0,10)!==c.date)throw Error("chart date");
 const rows=c.entries.map(e=>{
 const r=d.rows.find(x=>x.lane===e.lane&&String(x.registration)===String(e.registration));
 if(!r||!Array.isArray(r.finish_rates)||r.finish_rates.length!==6||r.finish_rates.some(x=>x!==null&&!Number.isFinite(x))||r.rate!==null&&!Number.isFinite(r.rate)||r.rank!==null&&(!Number.isInteger(r.rank)||r.rank<1)||r.need!==null&&!Number.isInteger(r.need))throw Error("chart rows");
 return {lane:e.lane,rate:r.rate,rank:r.rank,need:r.need,finish_rates:r.finish_rates};
 });
 return {rows,through:d.through_race,observed_at:d.observed_at};
}
async function loadChart(c){
 if(!Number.isInteger(c.race))return null;
 try{
 const res=await fetch("./data/pointcharts/"+c.date.replaceAll("-","")+"/"+String(c.venue).padStart(2,"0")+"-"+String(c.race).padStart(2,"0")+".json",{cache:"no-store"});
 if(!res.ok)return null;
 return pointchart(await res.json(),c);
 }catch{return null;}
}
function render(rows=[],chart=null,reference=false){
 const c=context;
 const roster=rosterState;

 const body=el("raceStandingsRows");body.replaceChildren();
 for(const [label,key] of [["選手変動","roster"],["今節得点率","rate"],["消化走数","starts"],["参考順位（得点率順）","rank"],...(chart?[["公式順位","chartRank"],["公式得点率","chartRate"],["公式必要得点","chartNeed"],...Array.from({length:6},(_,i)=>[String(i+1)+"着時得点率","finish"+i])]:[])]){
 const tr=document.createElement("tr"),th=document.createElement("th");th.scope="row";th.textContent=label;tr.append(th);
 for(let lane=1;lane<=6;lane++){const td=document.createElement("td"),r=rows.find(x=>x.lane===lane),v=r?.[key];if(key==="roster"){
 const entry=c?.entries.find(x=>x.lane===lane),reg=Number(entry?.registration);
 td.textContent=roster?.confirmed_additions?.includes(reg)?"追加":roster?.newly_seen?.includes(reg)?"途中参加（未確認）":"—";
 }else if(key.startsWith("chart")||key.startsWith("finish")){
 const cr=chart?.rows.find(x=>x.lane===lane),cv=key==="chartNeed"?cr?.need:key==="chartRank"?cr?.rank:key==="chartRate"?cr?.rate:cr?.finish_rates[Number(key.slice(6))];
 td.textContent=cv==null?"—":key==="chartNeed"?cv+"点":key==="chartRank"?cv+"位":cv.toFixed(2);
 }else td.textContent=r?.excluded?"賞典除外":v==null?"—":key==="rate"?v.toFixed(2):key==="condition"?v:v+(key==="rank"?"位":key==="starts"?"走":"点");tr.append(td);}
 body.append(tr);
 }
 const status=el("raceStandingsStatus");
 if(chart){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.textContent="公式早見表："+chart.through+"R終了時点｜取得 "+chart.observed_at;tr.append(td);body.append(tr);}
}
async function refresh(){
 if(!context)return;
 const id=++serial,c=context;
 const chartPromise=loadChart(c);
 try{
 const res=await fetch("./data/meeting-roster/"+c.date.replaceAll("-","")+"/changes.json",{cache:"no-store"});
 if(!res.ok)throw Error("missing roster");
 const data=await res.json();
 if(!Array.isArray(data))throw Error("invalid roster");
 const match=data.find(x=>x.venue===c.venue&&x.date===c.date&&x.meeting_title===c.meetingTitle&&x.meeting_day===c.meetingDay);
 if(id!==serial)return;
 rosterState=match??null;
 }catch{if(id!==serial)return;rosterState=null;}

 try{
 const res=await fetch("./data/qualification-rates/"+c.date.replaceAll("-","")+"/"+String(c.venue).padStart(2,"0")+".json",{cache:"no-store"});
 if(!res.ok)throw Error("missing rates");
 const result=rateOnly(await res.json(),c);
 const chart=await chartPromise;if(id!==serial)return;
 render(result.rows.map(r=>{const cr=chart?.rows.find(x=>x.lane===r.lane);return cr?.rate!=null?{...r,rate:cr.rate,excluded:false}:r}),chart,true);
 el("raceStandingsStatus").textContent=(chart?"公式早見表優先｜":"")+(result.finalSnapshot&&result.sourceDate?"公式予選最終日終了時点（"+result.sourceDate+"集計）":result.verified?"公式得点率（取得時点）":"公式掲載値（開催日未確認）")+"｜参考順位は取得済み選手内・同率同順位｜取得 "+result.observed_at+(chart?"":"｜公式勝負駆け条件 未確認");
 }catch{
 const chart=await chartPromise;if(id!==serial)return;
 render(chart?.rows??[],chart,true);
 el("raceStandingsStatus").textContent=chart?"公式早見表（取得時点）":"公式得点率 未掲載または未取得・確認中";
 }
}
render();
window.addEventListener("race-program-ready",e=>{context=e.detail;rosterState=null;render();refresh();});
if(context)refresh();
setInterval(()=>{if(!document.hidden)refresh();},60000);
