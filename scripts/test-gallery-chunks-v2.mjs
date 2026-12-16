import assert from "node:assert/strict";
import vm from "node:vm";
import fs from "node:fs";
import {webcrypto,createHash} from "node:crypto";
import {File} from "node:buffer";
const sha=b=>createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");
const objects=new Map(), paths=new Map();let staged=[],committed=false,fail=false;
const response=(x,status=200)=>({ok:status===200,status,json:async()=>x});
const fetch=async(url,opts={})=>{const u=new URL(url),p=u.pathname.replace("/repos/mipika-lab/mipika-lab",""),b=opts.body?JSON.parse(opts.body):null;
if(p==="/user")return response({login:"mipika-lab"});
if(p==="")return response({full_name:"mipika-lab/mipika-lab",permissions:{push:true}});
if(p==="/git/ref/heads/main")return response({object:{sha:"parent"}});
if(p==="/git/commits/parent")return response({tree:{sha:"root"}});
if(p==="/contents/gallery")return response([...paths].map(([name,sha])=>({name,sha,type:"file"})));
if(p==="/git/blobs"){const raw=Buffer.from(b.content,b.encoding==="base64"?"base64":"utf8");assert.ok(raw.length<=384*1024);const id=sha(raw);objects.set(id,raw);return response({sha:id});}
if(p==="/git/trees"){staged=b.tree;return response({sha:"tree"});}
if(p==="/git/commits")return response({sha:"commit"});
if(p==="/git/refs/heads/main"){for(const x of staged){const n=x.path.slice(8);if(x.sha===null)paths.delete(n);else paths.set(n,x.sha||sha(Buffer.from(x.content)));}committed=true;return response({object:{sha:"commit"}});}
throw Error("unexpected "+p);};
class Reader{async readAsDataURL(f){this.result="data:application/octet-stream;base64,"+Buffer.from(await f.arrayBuffer()).toString("base64");this.onload();}}
const ctx=vm.createContext({window:{},fetch,URL,File,Blob,FileReader:Reader,crypto:webcrypto,TextEncoder,Uint8Array,AbortController,setTimeout,clearTimeout,console});
vm.runInContext(fs.readFileSync("gallery-admin-api-v2.js","utf8"),ctx);
const api=ctx.window.GalleryAdminAPI;
const data=Buffer.alloc(2200000);for(let i=0;i<data.length;i++)data[i]=i%251;
const name="2026-12-03_video_test_123456abcdef_001.mp4",file=new File([data],name,{type:"video/mp4"});
await assert.rejects(api.change({files:[file]}),/認証/);
await api.login("github_pat_test");await api.change({files:[file]});assert.ok(committed);
const d=JSON.parse(objects.get(paths.get(name+".json")).toString());assert.equal(d.parts.length,6);assert.deepEqual(Buffer.concat(d.parts.map(p=>objects.get(paths.get(p.name)))),data);
const html=fs.readFileSync("index.html","utf8"),script=html.match(/<script id="gallery-script">([\s\S]*?)<\/script>/)[1];new vm.Script(script);new vm.Script(fs.readFileSync("gallery-post-v2.js","utf8"));
const restore=script.slice(script.indexOf("async function restoreVideo"),script.indexOf("async function openItem"));
ctx.location={href:"https://example.test/index.html"};ctx.fetch=async(url)=>{const n=decodeURIComponent(new URL(url,ctx.location.href).pathname.split("/").pop());const b=objects.get(paths.get(n));if(!b)return response({},404);return {ok:true,json:async()=>JSON.parse(b.toString()),arrayBuffer:async()=>{const x=Buffer.from(b);if(fail)x[0]^=1;return x.buffer.slice(x.byteOffset,x.byteOffset+x.byteLength);}};};
vm.runInContext(restore+"\nwindow.restoreVideo=restoreVideo;",ctx);
const item={name,url:"https://example.test/gallery/"+name+".json"};const out=await ctx.window.restoreVideo(item);assert.deepEqual(Buffer.from(await out.arrayBuffer()),data);
fail=true;await assert.rejects(ctx.window.restoreVideo(item),/不一致/);
api.logout();assert.equal(api.authorized(),false);
console.log("PASS authorization, 6-part upload, commit verification, byte-exact restoration, corruption rejection, JS syntax");
