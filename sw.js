const version='folio-shell-2';
const shell=['/','/app.js','/review.js','/folio.css','/reading.css','/reading.js','/manifest.webmanifest','/icon-180.png','/icon-192.png','/icon-512.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(version).then(c=>c.addAll(shell)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 for(const key of await caches.keys())if(key.startsWith('folio-shell-')&&key!==version)await caches.delete(key);
 await self.clients.claim()
})()));
// Only the public interface can be read offline. No credentials, notes or books.
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.origin!==location.origin||!shell.includes(u.pathname)||u.search)return;
 e.respondWith((async()=>{
  try{
   const response=await fetch(e.request);
   if(response.ok)await (await caches.open(version)).put(e.request,response.clone());
   return response;
  }catch{return await caches.match(e.request)||Response.error()}
 })());
});
