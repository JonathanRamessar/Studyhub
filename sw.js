const CACHE = "studyhub-v1";
const ASSETS = ["./","./index.html","./manifest.json","./manifest.webmanifest","./data/bio1300__final.json","./icon-192.png","./icon-512.png","./apple-touch-icon.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  // network-first for manifest + data so new exams/edits show up; cache fallback offline
  if (u.pathname.endsWith("manifest.json") || u.pathname.includes("/data/")) {
    e.respondWith(fetch(e.request).then(res=>{const c=res.clone();caches.open(CACHE).then(ca=>ca.put(e.request,c));return res;}).catch(()=>caches.match(e.request)));
    return;
  }
  e.respondWith(caches.match(e.request,{ignoreSearch:true}).then(r=>r||fetch(e.request).then(res=>{const c=res.clone();caches.open(CACHE).then(ca=>ca.put(e.request,c));return res;}).catch(()=>caches.match("./index.html"))));
});
