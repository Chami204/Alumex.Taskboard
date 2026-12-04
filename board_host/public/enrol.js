const header=document.querySelector("header"),button=header.querySelector("button"),status=header.querySelector("span");
const frame=document.querySelector("iframe");
// Inside the iPhone app (Capacitor) the board uses Apple's native push; everywhere else it uses web push.
const cap=window.Capacitor;
const nativeApp=!!(cap && cap.isNativePlatform && cap.isNativePlatform());
const plugins=(cap && cap.Plugins)||{};
let peer=null,token="",key="",registration;
const ready=(!nativeApp && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window)
  ? navigator.serviceWorker.register("/sw.js").then(()=>navigator.serviceWorker.ready).catch(()=>null)
  : Promise.resolve(null);
function reset(){header.hidden=true;peer=null;token="";status.textContent="";}
window.addEventListener("message", e=>{
  if(e.origin!==location.origin || e.data?.type!=="board-alert-identity")return;
  if(!e.data.token){reset();return}
  if(token!==e.data.token)status.textContent="";
  peer=e.source;token=e.data.token;key=e.data.public_key;header.hidden=false;
  button.textContent="Enable alerts for "+e.data.user;
  if(e.data.ack)status.textContent="Device registered.";
  if(e.data.error)status.textContent=e.data.error;
});

async function nativeSubscription(){
  const P=plugins.PushNotifications;
  if(!P)throw Error("Update the Task Board app to enable alerts.");
  let perm=await P.checkPermissions();
  if(perm.receive!=="granted")perm=await P.requestPermissions();
  if(perm.receive!=="granted")throw Error("Allow notifications in iPhone Settings → Task Board → Notifications.");
  const handles=[];
  try{
    const deviceToken=await new Promise((resolve,reject)=>{
      handles.push(P.addListener("registration",t=>resolve(t.value)));
      handles.push(P.addListener("registrationError",e=>reject(Error("Alert registration failed: "+(e.error||"unknown error")))));
      setTimeout(()=>reject(Error("Alert registration timed out. Check the internet connection and try again.")),20000);
      P.register();
    });
    return {apns:String(deviceToken)};
  }finally{
    for(const h of handles)(await h)?.remove?.();
  }
}

async function webSubscription(){
  if(!("Notification" in window))throw Error("On iPhone, add this address to the Home Screen and open that icon.");
  if(await Notification.requestPermission()!=="granted")throw Error("Allow notifications in phone settings.");
  registration=await ready;if(!registration)throw Error("Open the installed web app on a supported phone.");
  const bytes=Uint8Array.from(atob(key.replace(/-/g,"+").replace(/_/g,"/")), c=>c.charCodeAt(0));
  let sub=await registration.pushManager.getSubscription();
  if(!sub)sub=await registration.pushManager.subscribe({applicationServerKey:bytes,userVisibleOnly:true});
  return sub.toJSON();
}

button.onclick=async()=>{
  const recipient=peer, session=token;
  try {
    const subscription=nativeApp?await nativeSubscription():await webSubscription();
    if(recipient!==peer || session!==token)return;
    status.textContent="Registering device…";
    recipient.postMessage({type:"board-alert-device",token:session,subscription},location.origin);
  }catch(error){status.textContent=error.message}
};

// ---- iPhone app only: alert taps reopen the board; downloads go to the share sheet (Save to Files, etc.) ----
if(nativeApp){
  plugins.PushNotifications?.addListener("pushNotificationActionPerformed",()=>{
    if(location.pathname!=="/")location.href="/";
  });

  const toast=document.createElement("div");
  toast.setAttribute("role","status");
  toast.style.cssText="position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:#124E63;color:#fff;padding:10px 16px;border-radius:8px;font:15px system-ui;display:none;z-index:9;max-width:90vw";
  document.body.appendChild(toast);
  const say=(text,ms=4000)=>{toast.textContent=text;toast.style.display="block";clearTimeout(say.t);if(ms)say.t=setTimeout(()=>toast.style.display="none",ms);};

  async function saveFile(url,name){
    const FS=plugins.Filesystem,Share=plugins.Share;
    if(!FS||!Share){say("Downloads need the latest Task Board app.");return}
    try{
      say("Preparing "+name+"…",0);
      const response=await fetch(url,{credentials:"same-origin"});
      if(!response.ok)throw Error("HTTP "+response.status);
      const blob=await response.blob();
      const data=await new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(String(r.result).split(",")[1]);r.onerror=()=>reject(r.error);r.readAsDataURL(blob);});
      const safe=(name||"download").replace(/[\/\\:*?"<>|]/g,"_").slice(0,120);
      const {uri}=await FS.writeFile({path:safe,data,directory:"CACHE"});
      toast.style.display="none";
      await Share.share({title:safe,url:uri});
    }catch(error){
      if(/cancel/i.test(error?.message||""))toast.style.display="none";
      else say("Could not download "+name+". Try again.");
    }
  }

  function hookDownloads(){
    let w,d;try{w=frame.contentWindow;d=w.document;}catch{return}
    if(!w||!d)return;
    const proto=w.HTMLAnchorElement.prototype;
    if(!proto.__taskBoardDownloads){
      const original=proto.click;
      proto.click=function(){
        if(this.hasAttribute("download")&&this.href){saveFile(this.href,this.getAttribute("download")||"download");return}
        return original.call(this);
      };
      proto.__taskBoardDownloads=true;
    }
    if(d.__taskBoardDownloads)return;
    d.__taskBoardDownloads=true;
    d.addEventListener("click",e=>{
      const a=e.target.closest&&e.target.closest("a[download]");
      if(a&&a.href){e.preventDefault();saveFile(a.href,a.getAttribute("download")||"download");}
    },true);
  }
  frame.addEventListener("load",hookDownloads);
  hookDownloads();
}
