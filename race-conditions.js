// Direction codes: 1 up, 5 right, 9 down, 13 left; 17 calm.
// Source: https://mameken.net/column007/ (independent inspection; live official comparison pending).
function officialWindAngle(code,speed){
 if(typeof speed!=="number"||!Number.isFinite(speed)||speed<=0||speed>60)return null;
 const m=typeof code==="string"&&/^is-wind(1[0-6]|[1-9])$/.exec(code);
 return m?((Number(m[1])-1)*22.5+180)%360:null;
}
// Official venue extrema are published predictions, not measured race water levels.
function officialTideText(b,day,venue,deadline){
 if(![14,19,20,24].includes(venue)||b?.source!=="racecourse"||b.reference_only!==true||b.date!==day||b.venue!==venue||!/^\d{2}:\d{2}$/.test(deadline||"")||b.at!==day+"T"+deadline+":00+09:00"||!Array.isArray(b.extrema)||b.extrema.length!==2)return null;
 const valid=b.extrema.every(e=>e&&["high","low"].includes(e.kind)&&typeof e.at==="string"&&e.at.startsWith(day+"T")&&/^([01]\d|2[0-3]):[0-5]\d:00\+09:00$/.test(e.at.slice(11)));
 if(!valid||new Set(b.extrema.map(e=>e.kind)).size!==2||b.extrema[0].at===b.extrema[1].at)return null;
 const e=[...b.extrema].sort((a,c)=>a.at.localeCompare(c.at));
 const trend=e[0].at<b.at&&b.at<e[1].at?(e[0].kind==="low"?"上げ潮":"下げ潮"):"潮の動き未確認";
 const type=["大潮","中潮","小潮","長潮","若潮"].includes(b.tide_type)?b.tide_type+"｜":"";
 const times=e.map(x=>(x.kind==="high"?"満潮 ":"干潮 ")+x.at.slice(11,16)+(typeof x.height_cm==="number"&&Number.isFinite(x.height_cm)&&x.height_cm>=-500&&x.height_cm<=1000?" ("+x.height_cm+" cm)":"")).join("・");
 return (venue===20?"場公式出走表｜":"場公式潮見表｜")+type+trend+"｜"+times+" ※掲載予測・実測値ではありません";
}
(()=>{"use strict";
const p=new URLSearchParams(location.search),day=p.get("date")||new Intl.DateTimeFormat("sv-SE",{timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date()),venue=Number(p.get("venue")),race=Number(p.get("race"));
const w=document.getElementById("raceWeather"),t=document.getElementById("raceTide");
if(!w||!t||!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Number.isInteger(venue)||venue<1||venue>24||!Number.isInteger(race)||race<1||race>12)return;
const field=(id,value)=>{const node=document.getElementById(id);if(node)node.textContent=value;};
function clearPanel(message="未取得"){field("weatherObservation",message);field("weatherSpeed","—");field("weatherWave","波高 —");field("weatherAir","気温 —");field("weatherWater","水温 —");document.getElementById("weatherArrow")?.setAttribute("visibility","hidden");field("weatherUnknown",message==="レース中止"?message:"風向未確認");}
const num=(v,min,max)=>typeof v==="number"&&Number.isFinite(v)&&v>=min&&v<=max;
const fmt=(v,min,max,unit)=>num(v,min,max)?v+unit:"未取得";
async function read(path){const r=await fetch(path,{cache:"no-store"});if(!r.ok)throw Error("unavailable");return r.json();}
let serial=0;
async function refresh(){const id=++serial;try{
const key=day.replaceAll("-",""),d=await read("./data/deadlines/"+key+".json"),v=d.venues?.[String(venue)];
if(id!==serial)return;
if(d.date!==day||!v)throw Error("identity");
if(v.cancelled_races?.includes(race)){clearPanel("レース中止");w.textContent="レース中止";t.textContent="レース中止";return;}
if(v.status!=="parsed"||v.cancellation_check_error)throw Error("unverified");
const snap=await read("./data/race-conditions/"+key+".json");
if(id!==serial)return;
if(snap.schema_version!==1||snap.date!==day||!Array.isArray(snap.races))throw Error("identity");
const matches=snap.races.filter(x=>x.venue===venue&&x.race===race);if(matches.length!==1)throw Error("identity");
const r=matches[0],a=r.water_weather,b=r.tide_context;
clearPanel();w.textContent="気象情報未取得";t.textContent="参考潮汐未取得";
if(a?.source==="boatrace.jp"&&a.date===day&&a.venue===venue&&a.requested_race===race&&Number.isInteger(a.observation_race)&&a.observation_race>=1&&a.observation_race<=race&&num(a.wind_speed_mps,0,60)&&Number.isFinite(Date.parse(a.collected_at))&&Date.parse(a.collected_at)<=Date.now()&&Date.parse(a.collected_at)>=Date.parse(day+"T00:00:00+09:00")){
const dir=a.wind_speed_mps===0?"無風":({headwind:"向かい風",tailwind:"追い風",left_crosswind:"左横風",right_crosswind:"右横風"})[a.relative_wind]||"風向未確認";
field("weatherObservation",a.observation_race+"R時点");field("weatherSpeed",a.wind_speed_mps+" m/s");field("weatherWave","波高 "+fmt(a.wave_height_cm,0,100," cm"));field("weatherAir","気温 "+fmt(a.air_temperature_c,-50,60,"℃"));field("weatherWater","水温 "+fmt(a.water_temperature_c,-10,60,"℃"));field("weatherUnknown",a.wind_speed_mps===0?"無風":dir);
const angle=officialWindAngle(a.wind_icon_code,a.wind_speed_mps);
if(angle!==null){const arrow=document.getElementById("weatherArrow");arrow?.setAttribute("transform","rotate("+angle+" 90 31)");arrow?.setAttribute("visibility","visible");field("weatherUnknown","");}w.textContent=a.observation_race+"R時点｜"+dir+" "+a.wind_speed_mps+" m/s｜波高 "+fmt(a.wave_height_cm,0,100," cm")+"｜気温 "+fmt(a.air_temperature_c,-50,60,"℃")+"｜水温 "+fmt(a.water_temperature_c,-10,60,"℃")+(a.observation_race!==race?"（対象Rとは異なる観測）":"");
}
const official=officialTideText(r.official_tide,day,venue,v.races?.[String(race)]);
if(official)t.textContent=official;
else if(b?.source==="JMA"&&b.reference_only===true&&b.kind==="prediction"&&b.date===day&&b.venue===venue&&typeof b.station_name==="string"&&b.at===day+"T"+v.races?.[String(race)]+":00+09:00"){
const trend=({rising:"上げ潮",falling:"下げ潮",flat:"横ばい"})[b.trend]||"潮の動き未確認";
const extrema=Array.isArray(b.extrema)?b.extrema.filter(e=>["high","low"].includes(e.kind)&&typeof e.at==="string"&&e.at.startsWith(day+"T")).map(e=>(e.kind==="high"?"満潮 ":"干潮 ")+e.at.slice(11,16)).join("・"):"";
t.textContent=b.station_name+"（気象庁予測）｜"+trend+"｜"+fmt(b.reference_height_cm,-500,1000," cm")+"｜"+extrema+" ※競走水面の実測値ではありません";
}
}catch{if(id===serial){clearPanel();w.textContent="気象情報未取得";t.textContent="参考潮汐未取得";}}}
refresh();setInterval(refresh,30000);
})();