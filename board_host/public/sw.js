const OFFLINE="board-offline-v1";
self.addEventListener("install",event=>{
  event.waitUntil(caches.open(OFFLINE).then(c=>c.addAll(["/offline.html","/icon.png"])).then(()=>self.skipWaiting()));
});
self.addEventListener("activate",event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==OFFLINE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
});
// Pages always come from the live server; the saved offline page is shown only when the phone has no connection.
self.addEventListener("fetch",event=>{
  if(event.request.mode!=="navigate")return;
  event.respondWith(fetch(event.request).catch(()=>caches.match("/offline.html")));
});
self.addEventListener("push",event=>{
  let tag;try{tag=event.data.json().id}catch{}
  event.waitUntil(self.registration.showNotification("New task assigned",{body:"Open your task board to view the assignment.",icon:"/icon.png",tag}));
});
self.addEventListener("notificationclick",event=>{
  event.notification.close();
  event.waitUntil(self.clients.openWindow("/"));
});
