(()=>{"use strict";
const base="https://api.github.com/repos/mipika-lab/mipika-lab";
let token="",generation=0;
async function request(path,method="GET",body,credential=token){
 if(!credential)throw Error("管理者認証が必要です");
 const abort=new AbortController();const timer=setTimeout(()=>abort.abort(),120000);let r;try{r=await fetch(path==="/user"?"https://api.github.com/user":base+path,{method,signal:abort.signal,redirect:"error",cache:"no-store",headers:{"Accept":"application/vnd.github+json","Authorization":"Bearer "+credential,"X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json"},...(body===undefined?{}:{body:JSON.stringify(body)})});
 if(!r.ok)throw Error("HTTP "+r.status);return await r.json();}catch(e){throw Error(method+" "+path.split("?")[0]+" : "+(e.name==="AbortError"?"通信タイムアウト":e.message));}finally{clearTimeout(timer);}
}
async function login(value){const id=++generation;token="";if(!/^github_pat_[A-Za-z0-9_]+$/.test(value))throw Error("対象リポジトリ専用の fine-grained token を使用してください");const user=await request("/user","GET",undefined,value);if(user.login.toLowerCase()!=="mipika-lab")throw Error("管理者アカウントではありません");const repo=await request("","GET",undefined,value);if(repo.full_name.toLowerCase()!=="mipika-lab/mipika-lab"||!repo.permissions?.push)throw Error("書き込み権限がありません");if(id!==generation)throw Error("認証中止");token=value;}
function logout(){generation++;token="";}
const descriptor=n=>typeof n==="string"&&/^[^\\/]+\.mp4\.json$/i.test(n);
const valid=n=>typeof n==="string"&&n.length<240&&!/[\\/\x00-\x1f]/.test(n)&&/\.(jpe?g|png|webp|gif|avif|mp4|mov|webm|m4v)$/i.test(n);
async function b64(file){return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(",")[1]);r.onerror=()=>reject(Error("ファイル読み込み失敗"));r.readAsDataURL(file);});}
async function uploadBlob(path,body,credential,progress){
 return new Promise((resolve,reject)=>{
 const x=new XMLHttpRequest();x.open("POST",base+path);x.timeout=120000;
 x.setRequestHeader("Accept","application/vnd.github+json");x.setRequestHeader("Authorization","Bearer "+credential);x.setRequestHeader("X-GitHub-Api-Version","2022-11-28");x.setRequestHeader("Content-Type","application/json");
 x.upload.onprogress=e=>{if(e.lengthComputable)progress(Math.round(100*e.loaded/e.total));};
 x.onload=()=>{if(x.status<200||x.status>=300){reject(Error("動画送信 HTTP "+x.status));return;}try{const b=JSON.parse(x.responseText);if(!/^[a-f0-9]{40}$/.test(b.sha))throw Error("応答にSHAなし");resolve(b);}catch(e){reject(e);}};
 x.onerror=()=>reject(Error("動画送信 XHR 通信エラー"));x.ontimeout=()=>reject(Error("動画送信 XHR タイムアウト"));x.onabort=()=>reject(Error("動画送信中止"));x.send(JSON.stringify(body));
 });
}
// Recover a successful blob write even when Safari loses the HTTP response.
async function blobSHA(file){
 const header=new TextEncoder().encode("blob "+file.size+"\0"), data=new Uint8Array(header.length+file.size);
 data.set(header);data.set(new Uint8Array(await file.arrayBuffer()),header.length);
 return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-1",data)),b=>b.toString(16).padStart(2,"0")).join("");
}
async function verifiedBlob(file,api,credential,progress){
 const sha=await blobSHA(file),body={content:await b64(file),encoding:"base64"};
 if(file.type!=="video/mp4")return api("/git/blobs","POST",body);
 try{return await uploadBlob("/git/blobs",body,credential,progress);}
 catch(error){
  try{const existing=await api("/git/blobs/"+sha);if(existing.sha===sha&&existing.size===file.size)return existing;}catch{}
  throw error;
 }
}
async function change({files=[],remove=[],rename=[]},progress=()=>{}){
 const id=generation,credential=token;if(!credential)throw Error("管理者認証が必要です");
 const api=(...a)=>{if(id!==generation||!token)throw Error("認証終了");return request(a[0],a[1],a[2],credential);};
 const ref=await api("/git/ref/heads/main"),parent=ref.object.sha,commit=await api("/git/commits/"+parent),listing=await api("/contents/gallery?ref="+parent);
 const media=new Map(listing.filter(x=>x.type==="file"&&(valid(x.name)||descriptor(x.name))).map(x=>[x.name,x.sha])),tree=[];
 const all=new Map(listing.filter(x=>x.type==="file").map(x=>[x.name,x.sha]));
 const removed=new Set();
 async function partsFor(n){
  if(!descriptor(n))return null;
  const raw=await api("/git/blobs/"+media.get(n));
  if(raw.encoding!=="base64")throw Error("動画情報形式不正");
  const d=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw.content.replace(/\s/g,"")),c=>c.charCodeAt(0))));
  const prefix=n.slice(0,-5)+".part";
  if(d.version!==1||!Array.isArray(d.parts)||!d.parts.length||d.parts.length>67||d.parts.some((p,i)=>p.name!==prefix+String(i).padStart(3,"0")||all.get(p.name)!==p.sha))throw Error("動画分割情報不一致");
  return d;
 }
 function del(n){tree.push({path:"gallery/"+n,mode:"100644",type:"blob",sha:null});removed.add(n);}
 for(const n of remove){if(!media.has(n))throw Error("削除対象が見つかりません");const d=await partsFor(n);if(d)for(const p of d.parts)del(p.name);del(n);media.delete(n);}
 for(const r of rename){
  if(!media.has(r.from)||!valid(r.to)||media.has(r.to)||media.has(r.to+".json")||r.from===r.to)throw Error("変更対象・ファイル名を確認してください");
  const d=await partsFor(r.from);
  if(d){
   if(!/\.mp4$/i.test(r.to))throw Error("動画形式変更不可");
   const target=r.to+".json";
   for(let i=0;i<d.parts.length;i++){const p=d.parts[i],name=r.to+".part"+String(i).padStart(3,"0");if(all.has(name))throw Error("分割名重複");del(p.name);tree.push({path:"gallery/"+name,mode:"100644",type:"blob",sha:p.sha});p.name=name;}
   const b=await api("/git/blobs","POST",{content:JSON.stringify(d),encoding:"utf-8"});del(r.from);tree.push({path:"gallery/"+target,mode:"100644",type:"blob",sha:b.sha});media.delete(r.from);media.set(target,b.sha);
  }else{const sha=media.get(r.from);del(r.from);tree.push({path:"gallery/"+r.to,mode:"100644",type:"blob",sha});media.delete(r.from);media.set(r.to,sha);}
 }
 let i=0;for(const file of files){if(!valid(file.name)||media.has(file.name)||media.has(file.name+".json")||!file.size||file.size>25*1024*1024)throw Error("ファイル名・容量を確認してください");progress(++i,files.length,"アップロード");if(file.type==="video/mp4"&&file.size>384*1024){
 const parts=[];for(let offset=0;offset<file.size;offset+=384*1024){
 const part=file.slice(offset,offset+384*1024),name=file.name+".part"+String(parts.length).padStart(3,"0");
 if(listing.some(x=>x.name===name))throw Error("分割名が重複");
 const sha=await blobSHA(part);const b=await api("/git/blobs","POST",{content:await b64(part),encoding:"base64"});if(b.sha!==sha)throw Error("分割データSHA不一致");
 parts.push({name,size:part.size,sha:b.sha});tree.push({path:"gallery/"+name,mode:"100644",type:"blob",sha:b.sha});progress(i,files.length,"動画分割送信 "+Math.round(100*Math.min(file.size,offset+part.size)/file.size)+"%");
 }
 const descriptor=JSON.stringify({version:1,type:"video/mp4",size:file.size,parts});
 const b=await api("/git/blobs","POST",{content:descriptor,encoding:"utf-8"});
 media.set(file.name+".json",b.sha);tree.push({path:"gallery/"+file.name+".json",mode:"100644",type:"blob",sha:b.sha});continue;
 }
 const b=await verifiedBlob(file,api,credential,p=>progress(i,files.length,"動画送信 "+p+"%"));media.set(file.name,b.sha);tree.push({path:"gallery/"+file.name,mode:"100644",type:"blob",sha:b.sha});}
 if(!tree.length)throw Error("変更がありません");
 const manifest=Array.from(media.keys()).sort().map(name=>({name,type:"file",download_url:"./gallery/"+encodeURIComponent(name),...(descriptor(name)?{kind:"chunked-video"}:{})}));
 tree.push({path:"gallery/manifest.json",mode:"100644",type:"blob",content:JSON.stringify(manifest,null,2)+"\n"});
 progress(i,files.length,"一覧更新");const t=await api("/git/trees","POST",{base_tree:commit.tree.sha,tree});const c=await api("/git/commits","POST",{message:"Update gallery posts",tree:t.sha,parents:[parent]});progress(i,files.length,"コミット確定");await api("/git/refs/heads/main","PATCH",{sha:c.sha,force:false});progress(i,files.length,"登録確認");const verified=await api("/contents/gallery?ref=main&verify="+Date.now());const actual=new Map(verified.filter(x=>x.type==="file").map(x=>[x.name,x.sha]));for(const file of files){if(actual.get(file.type==="video/mp4"&&file.size>384*1024?file.name+".json":file.name)!==media.get(file.type==="video/mp4"&&file.size>384*1024?file.name+".json":file.name))throw Error("登録確認不一致: "+file.name+"。再投稿前に一覧を確認してください");}for(const entry of tree){if(entry.path!=="gallery/manifest.json"&&entry.sha&&actual.get(entry.path.slice(8))!==entry.sha)throw Error("分割登録確認不一致");}for(const n of removed){if(actual.has(n))throw Error("削除確認不一致");}return c.sha;
}
window.GalleryAdminAPI={login,logout,authorized:()=>!!token,change};
})();