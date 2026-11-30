import {htmlRows,parseRows,parseDeadline} from "./official-odds-parser.mjs";
// Experimental read-only relay. Deploy only after source permission and live tests.
const ORIGIN="https://mipika-lab.github.io";
const PAGES=["oddstf","odds2tf","oddsk","odds3f","odds3t","racelist"];
const headers={"Access-Control-Allow-Origin":ORIGIN,"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"};
function reply(value,status=200){return new Response(JSON.stringify(value),{status,headers});}
export default {async fetch(request,env,ctx){
 const u=new URL(request.url);
 if(!env?.RELAY_TEST_TOKEN || request.headers.get("X-Relay-Test-Token")!==env.RELAY_TEST_TOKEN)return reply({error:"Private test relay"},403);
 if(request.method!=="GET"||u.pathname!=="/v1/race")return reply({error:"Not found"},404);
 if(request.headers.get("Origin")!==ORIGIN)return reply({error:"Origin not allowed"},403);
 const date=u.searchParams.get("date"),venue=u.searchParams.get("venue"),race=u.searchParams.get("race");
 const today=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
 if(date!==today||!/^(0[1-9]|1[0-9]|2[0-4])$/.test(venue||"")||!/^(0[1-9]|1[0-2])$/.test(race||""))return reply({error:"Invalid race"},400);
 const key=new Request(u.origin+"/internal-cache/"+date+"/"+venue+"/"+race);
 const cache=caches.default;
 const hit=await cache.match(key);
 if(hit){const data=await hit.json();if(Date.now()-Date.parse(data.observed_at)<30000)return reply(data);}
 const started=Date.now();
 const pages=await Promise.allSettled(PAGES.map(async page=>{
  const target="https://www.boatrace.jp/owpc/pc/race/"+page+"?rno="+Number(race)+"&jcd="+venue+"&hd="+date.replaceAll("-","");
  const res=await fetch(target,{redirect:"error",signal:AbortSignal.timeout(12000)});
  if(!res.ok)throw Error("HTTP "+res.status);
  const type=res.headers.get("content-type")||"";
  if(!type.includes("text/html"))throw Error("Unexpected content type");
  const html=await res.text();
  if(html.length>1500000)throw Error("Response too large");
  const rows=await htmlRows(html);
  const observed_at=new Date().toISOString();
  return page==="racelist"?{page,deadline:parseDeadline(rows,Number(race)),observed_at}:{page,odds:parseRows(rows,page),observed_at};
 }));
 const data={date,venue:Number(venue),race:Number(race),observed_at:new Date(started).toISOString(),pages:pages.flatMap(x=>x.status==="fulfilled"?[x.value]:[]),errors:pages.flatMap((x,i)=>x.status==="rejected"?[{page:PAGES[i],error:String(x.reason)}]:[])};
 if(data.errors.length)return reply({date,venue:Number(venue),race:Number(race),errors:data.errors},502);
 const markets=Object.assign({},...data.pages.filter(p=>p.odds).map(p=>p.odds));
 if(Object.keys(markets).length!==7)return reply({error:"Incomplete market coverage"},502);
 const result={date,venue:Number(venue),race:Number(race),observed_at:data.observed_at,odds:markets,deadline:data.pages.find(p=>p.page==="racelist").deadline,source:"boatrace.jp",market_observed_at:Object.fromEntries(data.pages.flatMap(p=>Object.keys(p.odds||{}).map(k=>[k,p.observed_at])))};
 ctx.waitUntil(cache.put(key,new Response(JSON.stringify(result),{headers:{"Content-Type":"application/json","Cache-Control":"public, max-age=30"}})));
 return reply(result);
}};
