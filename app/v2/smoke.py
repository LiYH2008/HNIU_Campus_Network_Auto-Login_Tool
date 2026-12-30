"""仅 --self-test 使用。所有网络、配置及开机自启写入均隔离。"""


class FakeNetwork:
    def __init__(self):
        self.card = dict(ip="192.0.2.4", mac="020000000042", name="Test", routed=True)
        self.online = False
        self.uid = ""
        self.n = 0

    def signature(self):
        return ((self.card["ip"], self.card["mac"]),)

    def probe(self, *args):
        return dict(cards=[self.card],selected=self.card,proxy=False,
                    status="online" if self.online else "offline",
                    response=dict(result=int(self.online),uid=self.uid,actt=25,oltime=864060,actuf=5600,actdf=34))

    def authenticate(self, kind, card, creds, *args):
        self.online = kind=="login"
        self.uid = creds["user"]+"@unicom" if self.online else ""
        return dict(result=1)

    def external(self, card):
        return 27

    def counters(self, card):
        self.n += 100
        return self.n, self.n*2


SCRIPT = r"""
(async()=>{
 const el=k=>document.querySelector('[data-h="'+k+'"]');
 const nav=k=>document.querySelector('[data-nav="'+k+'"]').click();
 const post=(name,data)=>window.chrome.webview.postMessage(JSON.stringify({name,data}));
 const delay=n=>new Promise(r=>setTimeout(r,n));
 const tests=[];
 async function expect(name,fn){
  for(let n=0;n<70;n++){
   if(fn()){tests.push(name);return}
   await delay(80);
  }
  throw new Error(name+" "+el("title").textContent);
 }
 async function login(i){
  await expect("offline"+i,()=>!el("login").disabled&&!el("auth").hidden);
  el("user").value="demo"+i;
  el("password").value="offline";
  el("provider").value="中国联通";
  el("rememberLogin").checked=true;
  el("login").click();
  await expect("login"+i,()=>!el("logout").hidden&&!el("logout").disabled);
 }
 try{
  await expect("ready",()=>el("title").textContent==="等待登录");
  await login(1);
  el("diagnose").click();
  await expect("diagnostics",()=>!el("report").hidden&&el("checks").children.length>=4&&!el("again").disabled);
  await expect("server-stats",()=>el("rx").textContent==="5.47 MB"&&el("tx").textContent==="34 KB"&&
   el("duration").textContent.startsWith("00:00:2")&&el("updated").textContent.includes("认证服务器统计 · 更新于"));
  nav("home");
  el("logout").click();
  await expect("logout",()=>el("title").textContent==="已注销");
  el("picker").value="";el("picker").dispatchEvent(new Event("change"));
  await login(2);
  el("theme").click();
  await delay(250);
  post("exercise",null);
  await expect("restore",()=>!document.querySelector('[data-page="settings"]').hidden);
  await expect("meter-toggle",()=>el("floating").checked);
  el("transparency").value="43";
  el("transparency").dispatchEvent(new Event("input"));
  await expect("meter-preview",()=>el("fadeValue").textContent==="43%");
  for (const mode of ["light","dark","system"]){
   const btn=document.querySelector('[data-mode="'+mode+'"]');
   btn.click();
   await expect(mode,()=>btn.getAttribute("aria-pressed")==="true"&&
        (mode==="system"||document.documentElement.dataset.skin===mode)&&el("fadeValue").textContent==="43%");
   post("verify-theme",mode);
  }
  post("verify-meter",43);
  el("cancel").click();
  post("verify-meter",6);
  nav("settings");
  el("transparency").value="28";
  el("transparency").dispatchEvent(new Event("input"));
  el("interval").value="5";
  el("scale").value="1.25";
  el("save").click();
  await expect("preferences",()=>el("saveStatus").textContent==="设置已保存");
  await expect("meter-saved",()=>el("transparency").value==="28");
  nav("home");
  await expect("guard",()=>el("guard").textContent==="每 5 分钟");
  await expect("samples",()=>el("down").textContent==="100"||Number(el("down").textContent)>0);
  post("simulate-update");
  await expect("release",()=>el("release").open&&el("notes").textContent==="<b>日志</b>"&&!el("notes").children.length);
  el("dismiss").click();
  await expect("dismiss",()=>!el("release").open&&!el("newVersion").hidden);
  el("newVersion").click();
  await expect("reopen",()=>el("release").open);
  el("upgrade").click();
  await expect("upgrade",()=>!el("release").open);
  post("complete",{ok:true,tests});
 }catch(e){post("complete",{ok:false,tests,error:String(e)})}
})();
"""
