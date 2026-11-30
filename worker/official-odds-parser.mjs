// Strict parser for official table rows. Do not infer missing prices.
const B=["1","2","3","4","5","6"];
const same=(a,b)=>a.length===b.length&&a.every((x,i)=>x===b[i]);
const require=(ok,msg)=>{if(!ok)throw new Error(msg)};
export function keys(n,ordered){
 const out=[];
 function walk(a){if(a.length===n){out.push(a.join("-"));return;}
 for(const b of B)if(!a.includes(b)&&(ordered||!a.length||b>a.at(-1)))walk([...a,b]);}
 walk([]);return out;
}
export function classify(raw,range=false){
 raw=String(raw??"").trim().replace(/\s*[-–－]\s*/g,"-");
 if(raw==="欠場")return {status:"withdrawn",raw};
 if(raw==="0.0"||raw==="0.0-0.0")return {status:"zero_display",raw};
 const m=raw.match(range?/^(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)$/:/^(\d+(?:\.\d+)?)$/);
 if(!m)return {status:"unavailable",raw};
 const lower=Number(m[1]),upper=range?Number(m[2]):lower;
 return Number.isFinite(upper)&&lower>0&&upper>=lower?{status:"numeric",raw,lower,upper}:{status:"unavailable",raw};
}
export function parseRows(rows,page){
 const out={};
 const put=(kind,key,value)=>{
  const market=out[kind]??=(Object.create(null));
  require(!Object.hasOwn(market,key),"duplicate "+kind+":"+key);
  market[key]=classify(value,["place","quinella_place"].includes(kind));
 };
 const verify=(kind,n,ordered)=>{
  const actual=Object.keys(out[kind]||{}).sort(),expected=keys(n,ordered).sort();
  require(same(actual,expected),"coverage "+kind);
 };
 if(page==="oddstf"){
  for(const [kind,label] of [["win","単勝オッズ"],["place","複勝オッズ"]]){
   const heads=rows.map((r,i)=>r.length===3&&r[2]===label?i:-1).filter(i=>i>=0);
   require(heads.length===1,"header "+kind);
   const body=rows.slice(heads[0]+1,heads[0]+7);
   require(body.length===6&&body.every(r=>r.length===3&&B.includes(r[0])),"single table");
   for(const r of body)put(kind,r[0],r[2]);
   verify(kind,1,true);
  }
  return out;
 }
 const heads=rows.map((r,i)=>r.length===12&&same(r.filter((_,j)=>j%2===0),B)?i:-1).filter(i=>i>=0);
 require(heads.length===(page==="odds2tf"?2:1),"header "+page);
 if(page==="odds2tf"||page==="oddsk"){
  const pair=(head,kind,ordered)=>{
   const body=rows.slice(head+1,head+6);
   require(body.length===5&&body.every(r=>r.length===12),"pair table");
   body.forEach((r,j)=>B.forEach((a,i)=>{
    const [b,v]=r.slice(i*2,i*2+2);
    if(!ordered&&i>j){require(!b&&!v,"unexpected pair cell");return;}
    const expected=ordered?B.filter(x=>x!==a)[j]:B[j+1];
    require(b===expected,"pair key");put(kind,a+"-"+b,v);
   }));verify(kind,2,ordered);
  };
  if(page==="oddsk")pair(heads[0],"quinella_place",false);
  else{pair(heads[0],"exacta",true);pair(heads[1],"quinella",false);}
  return out;
 }
 if(page==="odds3f"){
  const plan=B.slice(1,-1).flatMap(b=>B.filter(c=>c>b).map((c,j)=>[b,c,j===0]));
  const body=rows.slice(heads[0]+1,heads[0]+1+plan.length);
  require(body.length===plan.length,"trio length");
  body.forEach((r,j)=>{
   const [b,c,first]=plan[j],w=first?3:2;
   require(r.length===6*w,"trio width");
   B.forEach((a,i)=>{
    const cells=r.slice(i*w,(i+1)*w);
    if(a>=b){require(cells.every(x=>!x),"unexpected trio cell");return;}
    require((!first||cells[0]===b)&&cells.at(-2)===c,"trio key");
    put("trio",[a,b,c].join("-"),cells.at(-1));
   });
  });verify("trio",3,false);return out;
 }
 require(page==="odds3t","unknown page");
 const plans=B.map(a=>B.filter(b=>b!==a).flatMap(b=>B.filter(c=>c!==a&&c!==b).map((c,j)=>[b,c,j===0])));
 const body=rows.slice(heads[0]+1,heads[0]+21);
 require(body.length===20,"trifecta length");
 body.forEach((r,j)=>{
  let pos=0;
  B.forEach((a,i)=>{
   const [b,c,first]=plans[i][j];
   if(first)require(r[pos++]===b,"second key");
   require(r[pos++]===c&&pos<r.length,"third key");
   put("trifecta",[a,b,c].join("-"),r[pos++]);
  });require(r.slice(pos).every(x=>!x),"unexpected trifecta cell");
 });verify("trifecta",3,true);return out;
}
export function parseDeadline(rows,race){
 const row=rows.find(r=>r.length===13&&r[0].includes("締切予定時刻")&&r.slice(1).every(v=>/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(v)||["","-","—","中止"].includes(v)));
 require(row,"deadline row");
 const value=row[race];
 return /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value)?{status:"scheduled",time:value}:{status:"unavailable",raw:value};
}
// HTMLRewriter is available in Cloudflare Workers; consume the transformed stream
// to ensure text handlers finish. Only table cell text leaves this function.
export async function htmlRows(html){
 const rows=[];let row=null,cell=null;
 const rw=new HTMLRewriter()
  .on("tr",{element(e){row=[];e.onEndTag(()=>{if(row)rows.push(row);row=null;cell=null;});}})
  .on("td,th",{element(e){if(!row)return;cell=[];e.onEndTag(()=>{if(row&&cell)row.push(cell.join("").trim());cell=null;});},text(t){if(cell)cell.push(t.text);}});
 await rw.transform(new Response(html,{headers:{"Content-Type":"text/html; charset=utf-8"}})).arrayBuffer();
 return rows;
}
