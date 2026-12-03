// Notification-only worker: deliberately does not cache race data.
const scopeURL=new URL(self.registration.scope);
function safeTarget(value){
 try{const u=new URL(typeof value==="string"?value:"race-board.html",scopeURL);if(u.origin===scopeURL.origin&&u.pathname.startsWith(scopeURL.pathname)&&["race-board.html","race-detail.html","entry-alert-settings.html","mipika-qualification.html"].includes(u.pathname.slice(scopeURL.pathname.length)))return u.href;}catch{}
 return new URL("race-board.html",scopeURL).href;
}
self.addEventListener("install",event=>event.waitUntil(self.skipWaiting()));
self.addEventListener("activate",event=>event.waitUntil(self.clients.claim()));
self.addEventListener("push",event=>{
 let d={};try{d=event.data?.json()||{};}catch{}
 if(!d||typeof d!=="object")d={};
 const title=typeof d.title==="string"?d.title.slice(0,100):"みぴか研究所";
 const body=typeof d.body==="string"?d.body.slice(0,300):"新しいお知らせを確認してください。";
 event.waitUntil(self.registration.showNotification(title,{body,icon:new URL("apple-touch-icon.png",scopeURL).href,tag:typeof d.tag==="string"?d.tag.slice(0,160):"mipika-update",data:{url:safeTarget(d.url)}}));
});
self.addEventListener("notificationclick",event=>{
 event.notification.close();
 const target=safeTarget(event.notification.data?.url);
 event.waitUntil((async()=>{const clients=await self.clients.matchAll({type:"window",includeUncontrolled:true});const match=clients.find(c=>c.url===target);if(match)return match.focus();return self.clients.openWindow(target);})());
});
