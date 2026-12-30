"use strict";
(() => {
const root=document.getElementById("hniu-connect");
const el=k=>root.querySelector('[data-h="'+k+'"]');
const put=(k,v)=>{el(k).textContent=v??"未获取"};
const show=(k,v)=>el(k).hidden=!v;
const post=(name,data=null)=>window.chrome.webview.postMessage(JSON.stringify({name,data}));
const mask=u=>!u?"未获取":u.length>5?u.slice(0,2)+"•••"+u.slice(-2):u[0]+"•••";
const unknown="未获取";
const media=matchMedia("(prefers-color-scheme: dark)");
let cfg={accounts:[],active:"",prefs:{}},s={state:"checking",card:{},session:{}};
let page="home", reveal=false, dirty=false, confirmAction, notice, editing=false, autoScroll=false;
let previouslyOnline=false;

function toast(text){
 clearTimeout(notice);put("flash",text);
 notice=setTimeout(()=>put("flash",""),4500);
}
function ask(question,explain,fn,action="确定",danger=false){
 if(el("confirm").open)return;
 put("question",question);put("explain",explain);
 put("yes",action);el("confirm").dataset.danger=String(danger);
 confirmAction=fn;el("confirm").showModal();
}
function openRelease(){
 if(el("confirm").open){
  el("confirm").addEventListener("close",openRelease,{once:true});
  return;
 }
 el("release").showModal();
 el("notes").scrollTop=0;
}
el("newVersion").onclick=openRelease;
el("dismiss").onclick=()=>el("release").close();
el("upgrade").onclick=()=>{el("release").close();post("openRelease")};
el("no").onclick=()=>{confirmAction=null;el("confirm").close()};
el("confirm").oncancel=()=>{confirmAction=null};
el("yes").onclick=()=>{const fn=confirmAction;confirmAction=null;el("confirm").close();fn?.()};
function appearance(){
 const mode=cfg.prefs.theme||"system";
 const dark=mode==="system"?(cfg.dark??media.matches):mode==="dark";
 document.documentElement.dataset.skin=dark?"dark":"light";
 show("sun",dark);show("moon",!dark);
 el("theme").title=dark?"切换浅色":"切换深色";
 el("theme").setAttribute("aria-label",el("theme").title);
 root.querySelectorAll("[data-mode]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.mode===mode)));
}
el("theme").onclick=()=>post("theme",document.documentElement.dataset.skin==="dark"?"light":"dark");
root.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{
 if(cfg.prefs.theme!==b.dataset.mode)post("theme",b.dataset.mode);
});

function options(key,empty,value){
 const select=el(key);
 select.replaceChildren(new Option(empty,""));
 for(const a of cfg.accounts)select.add(new Option(a.label,a.id));
 select.value=cfg.accounts.some(a=>a.id===value)?value:"";
}
function fillLogin(id){
 const row=cfg.accounts.find(a=>a.id===id);
 options("picker","使用其他账号",id);
 show("picker",cfg.accounts.length>0);
 el("user").value=row?.user||"";
 el("password").value="";
 el("provider").value=row?.provider||"校园网";
 el("rememberLogin").checked=!!row;
 el("autoLogin").checked=!!row&&id===cfg.active&&cfg.prefs.auto;
 hidePassword();passwordHint();editing=false;
 show("formerr",false);
}
function hidePassword(){
 el("showPass").setAttribute("aria-pressed","false");
 el("showPass").setAttribute("aria-label","显示密码");
 el("showPass").title="显示密码";
 el("password").type="password";
}
function passwordHint(){
 const row=cfg.accounts.find(a=>a.id===el("picker").value);
 const same=row&&el("user").value.trim()===row.user&&el("provider").value===row.provider;
 el("password").placeholder=same?"已保存，留空沿用":"请输入校园网密码";
 return !!same;
}
el("picker").onchange=()=>{fillLogin(el("picker").value);editing=true};
el("showPass").onclick=()=>{
 if(el("password").type==="text"){hidePassword();return}
 el("password").type="text";
 el("showPass").setAttribute("aria-pressed","true");
 el("showPass").setAttribute("aria-label","隐藏密码");
 el("showPass").title="隐藏密码";
};
root.querySelector(".hn-form").oninput=()=>{editing=true;passwordHint();show("formerr",false)};
el("rememberLogin").onchange=()=>{if(!el("rememberLogin").checked)el("autoLogin").checked=false};
el("autoLogin").onchange=()=>{if(el("autoLogin").checked)el("rememberLogin").checked=true};

function meterDraft(preview){
 const floating=el("floating").checked,transparency=Number(el("transparency").value);
 put("fadeValue",transparency+"%");
 el("transparency").disabled=!floating;
 if(preview)post("meterPreview",{floating,transparency});
}
el("floating").onchange=el("transparency").oninput=()=>{
 meterDraft(true);
 syncDraft();
};
function syncDraft(changed=true){
 const has=!!el("active").value,remember=has&&el("remember").checked;
 if(!remember){el("auto").checked=false;el("interval").value="0"}
 el("remember").disabled=!has;el("auto").disabled=!remember;
 el("interval").disabled=!remember;el("eco").disabled=!el("tray").checked;
 el("remove").disabled=!has;
 put("guardHint",remember?"主动注销后暂停":"请先登录并记住账号");
 put("accountsNote","已保存 "+cfg.accounts.length+" 个账号。切换默认账号不会中断当前连接。");
 if(changed)dirty=true;
 put("saveStatus",dirty?(has&&!remember?"保存后将移除所选账号。":"有未保存的更改"):"");
}
function loadDraft(){
 options("active","不使用默认账号",cfg.active);
 put("bootNote",cfg.otherBoot?"当前指向其他版本，勾选并保存后改用 v2.0.5":"登录 Windows 后打开客户端");
 for(const k of ["auto","boot","tray","eco","floating"])el(k).checked=cfg.prefs[k];
 el("transparency").value=cfg.prefs.transparency;
 meterDraft(page==="settings"&&dirty);
 el("remember").checked=!!cfg.active;
 el("scale").value=cfg.prefs.scale;el("interval").value=String(cfg.prefs.interval);
 dirty=false;syncDraft(false);
}
for(const key of ["remember","auto","tray","eco","boot","interval","scale","active"]){
 el(key).onchange=()=>{
  if(key==="active")el("remember").checked=!!el("active").value;
  syncDraft();
 };
}
el("save").onclick=()=>{
 const data={active:el("active").value,scale:el("scale").value,interval:Number(el("interval").value)};
 for(const k of ["auto","boot","tray","eco","remember","floating"])data[k]=el(k).checked;
 data.transparency=Number(el("transparency").value);
 if(data.active&&!data.remember)ask("移除所选账号？","保存后将删除本机保存的账号和密码，并关闭自动登录与重连。",()=>post("save",data),"移除并保存",true);
 else post("save",data);
};
el("remove").onclick=()=>{
 const id=el("active").value;
 if(id)ask("移除 "+el("active").selectedOptions[0].text+"？","将删除本机保存的账号和密码，当前网络连接不受影响。"+(dirty?"未保存的设置将被放弃。":""),()=>post("remove",id),"移除账号",true);
};
el("cancel").onclick=()=>{loadDraft();nav("home")};
el("addAccount").onclick=()=>{
 if(s.state==="online"){
  ask("切换登录账号？","需要注销当前会话。注销后可输入新账号，原有凭据继续保留。",()=>{
   loadDraft();nav("home");fillLogin("");editing=true;post("logout");
  },"注销并切换");
 }else nav("home",true,()=>{fillLogin("");editing=true;el("user").focus()});
};
function nav(next,notify=true,after=null){
 if(!["home","settings","detail"].includes(next))return;
 if(page==="settings"&&dirty&&next!==page){
  ask("放弃未保存的更改？","界面主题已单独保存，其他选项将恢复上次保存的值。",()=>{loadDraft();nav(next,notify,after)},"放弃更改",true);
  return;
 }
 if(next!==page&&next==="settings")loadDraft();
 if(next!==page){reveal=false;hidePassword()}
 page=next;
 root.querySelectorAll("[data-page]").forEach(n=>n.hidden=n.dataset.page!==next);
 root.querySelectorAll("[data-nav]").forEach(n=>{
  if(n.dataset.nav===next)n.setAttribute("aria-current","page");else n.removeAttribute("aria-current");
 });
 window.scrollTo(0,0);render();
 if(notify)post("page",page);
 after?.();
}
root.querySelectorAll("[data-nav],[data-link]").forEach(n=>n.onclick=()=>nav(n.dataset.nav||n.dataset.link));
function diagnose(){
 nav("detail",false);
 autoScroll=true;
 post("diagnose");
}
for(const key of ["diagnose","diagnoseDetail","again"])el(key).onclick=diagnose;
el("refresh").onclick=el("retry").onclick=()=>post("manual");
el("privacy").onclick=()=>{reveal=!reveal;render()};
el("logout").onclick=()=>post("logout");
function error(text){
 if(page==="settings")put("saveStatus",text);
 else if(page==="home"&&!el("auth").hidden){put("formerr",text);show("formerr",true)}
 else toast(text);
}
el("login").onclick=()=>{
 if(el("login").disabled)return;
 const data={id:el("picker").value,user:el("user").value.trim(),password:el("password").value,
    provider:el("provider").value,remember:el("rememberLogin").checked,auto:el("autoLogin").checked};
 if(!data.user){error("请填写学号或工号。");el("user").focus();return}
 const saved=passwordHint();
 if(!data.password&&!saved){error("请填写认证密码。");el("password").focus();return}
 const submit=()=>{hidePassword();show("formerr",false);post("login",data)};
 if(saved&&!data.remember)ask("不再记住此账号？","登录成功后将移除此账号已保存的凭据。",submit,"继续登录");
 else submit();
};
document.addEventListener("keydown",event=>{
 if(el("release").open||el("confirm").open||event.target.tagName==="SELECT")return;
 if(event.key==="Escape"&&page!=="home"){
  if(page==="settings")loadDraft();
  nav("home");
 }
 if(event.key==="Enter"&&page==="home"&&event.target.matches("input")&&!el("auth").hidden){
  event.preventDefault();el("login").click();
 }
});
window.addEventListener("blur",hidePassword);

function formatKb(k){
 if(k==null)return unknown;
 const names=["KB","MB","GB","TB"];let i=0;
 while(k>=1024&&i<3){k/=1024;i++}
 return (i?k.toFixed(2):String(k))+" "+names[i];
}
function duration(){
 let value=unknown;
 if(s.state==="online"&&s.session.duration!=null&&s.session.stamp!=null){
  const n=s.session.duration+Math.max(0,Math.floor(Date.now()/1000-s.session.stamp));
  value=[Math.floor(n/3600),Math.floor(n/60)%60,n%60].map(i=>String(i).padStart(2,"0")).join(":");
 }
 put("duration",value);put("time",value);
}
function plot(samples){
 if(page!=="home"||s.state!=="online"||document.hidden)return;
 const max=Math.max(1024,...samples.flatMap(r=>r.slice(1)))*1.14;
 for(const [key,i] of [["down",1],["up",2]]){
  const b=samples.at(-1)?.[i];
  put(key,b==null?"—":b>=1048576?(b/1048576).toFixed(2):b>=1024?(b/1024).toFixed(1):b);
  el(key).nextElementSibling.textContent=b==null?"":b>=1048576?"MB/s":b>=1024?"KB/s":"B/s";
  let path="";
  samples.forEach(([age,...v],index)=>{
   const x=Math.max(0,420-age*7),y=87-v[i-1]/max*85;
   path+=(index?" L":"M")+x+" "+y;
  });
  el(key+"line").setAttribute("d",path);
  if(i===1)el("area").setAttribute("d",path?path+" L420 90 H"+Math.max(0,420-samples[0][0]*7)+" Z":"");
 }
}
function render(){
 const online=s.state==="online",checking=s.state==="checking",missing=s.state==="unknown";
 const rejected=!online&&!missing&&s.paused==="rejected",out=!online&&s.paused==="logout";
 const limited=online&&!s.pending&&!s.latency,authBusy=["login","logout"].includes(s.busy);
 const prefs=cfg.prefs,session=s.session,card=s.card;
 const retry=s.retry?s.retry+" 秒后重试":"";
 const guard=retry||(!prefs.interval?"已关闭":s.paused?"已暂停":missing?"等待网关恢复":"每 "+prefs.interval+" 分钟");
 root.dataset.tone=limited||missing||rejected?"warn":online?"ok":"idle";
 let title=checking?"正在检测校园网":missing?"认证网关无响应":online?(limited?"外网检测未通过":"已连接校园网"):
          rejected?"认证失败":out?"已注销":"等待登录";
 if(authBusy)title=s.busy==="login"?"正在登录…":"正在注销…";
 put("title",title);
 const caption=online?(session.provider||"校园网已认证"):missing?"请连接校园 Wi-Fi 或有线网络。":
     checking?"正在确认网关和当前会话…":rejected?"请核对账号、密码和运营商。":out?"本次会话已结束。":"认证网关可用，请选择运营商后登录。";
 put("caption",caption);show("uid",online&&session.user);put("uid",mask(session.user));
 show("logout",online);show("retry",limited||missing);
 const note=online?(s.paused?"自动重连已暂停":s.pending&&!s.latency?"正在检测外网…":limited?"校园网已认证":"外网检测通过"):
          out||rejected?"自动重连已暂停":missing?"已暂停自动认证":s.busy?"正在检测…":"";
 put("note",retry?"自动重连失败，"+retry:note);el("note").parentElement.hidden=!online&&!missing&&!note&&!retry;
 show("auth",!online);show("speeds",online);show("facts",online);show("check",!online);
 put("factsTitle",online?"本次连接":"连接检查");
 show("help",!!s.note&&(!online||!!s.paused));put("help",s.note||"");
 el("refresh").setAttribute("aria-busy",String(!!s.busy));
 for(const key of ["login","refresh","retry","diagnose","again","diagnoseDetail"])el(key).disabled=!!s.busy;
 for(const key of ["logout","save","provider","picker","user","password","rememberLogin","autoLogin","addAccount"])el(key).disabled=authBusy;
 put("login",s.busy==="login"?"正在登录…":s.busy==="probe"?"正在检测…":missing?"检测网络并登录":"登录校园网");
 put("guard",guard);put("autoState",guard);
 put("latency",s.latency?s.latency+" ms":s.pending?"检测中…":"未响应");
 el("latency").className=s.latency?"ok":s.pending?"":"caution";
 put("traffic",session.rx==null||session.tx==null?unknown:formatKb(session.rx+session.tx));
 put("rx",formatKb(session.rx));put("tx",formatKb(session.tx));duration();
 put("account",reveal?session.user||unknown:mask(session.user));put("isp",session.provider||unknown);
 put("privacy",reveal?"隐藏完整信息":"显示完整信息");
 put("ip",!card.ip?unknown:reveal?card.ip:card.ip.split(".")[0]+".••.••."+card.ip.split(".")[3]);
 put("external",!session.wan?unknown:reveal?session.wan:session.wan.split(".")[0]+".••.••.••");
 put("mac",!card.mac?unknown:reveal?card.mac.match(/.{1,2}/g).join(":"):card.mac.slice(0,2)+":••:••:••:••:"+card.mac.slice(-2));
 put("v6",!session.v6?unknown:reveal?session.v6:session.v6.split(":")[0]+":••••");
 put("adapter",card.name||unknown);put("vlan",session.vlan);
 put("sourceName",card.name||"本机网卡");
 el("sourceName").title=card.name||"本机网卡";
 put("vlans",(session.subVlan??"—")+" / "+(session.nativeVlan??"—"));
 put("port",(session.port??"—")+" / "+(session.group??"—"));
 put("devices",session.devices);put("balance",session.balance==null?unknown:(session.balance/100).toFixed(2)+" 元");
 put("flow6",formatKb(session.rx6)+" / "+formatKb(session.tx6));
 put("total",formatKb(session.total)+" / "+(session.limit>=4294967295?"不限":formatKb(session.limit)));
 const checks={
  nic:[s.count?"有可用网卡":checking?"检测中":"未检测到",s.count?"ok":""],
  gateway:[missing?"无响应":checking?"检测中":"可用",missing?"caution":checking?"":"ok"],
  pass:[missing||checking?"未知":online?"已认证":rejected?"认证失败":"未登录",online?"ok":rejected?"caution":""],
  wan:[!online?"未检测":s.latency?"通过 · "+s.latency+" ms":s.pending?"检测中":"未通过",s.latency?"ok":limited?"caution":""]
 };
 for(const [key,[text,tone]] of Object.entries(checks))for(const k of [key,"detail"+key]){
  put(k,text);el(k).className=tone;
 }
 const received=session.stamp==null?"":new Date(session.stamp*1000).toLocaleTimeString("zh-CN",{hour12:false});
 const stats=received?"更新于 "+received:online?"等待更新":missing?"获取失败":checking?"读取中…":"暂无会话";
 put("updated","认证服务器统计 · "+stats);
 el("updated").title="显示本机最近成功读取本次会话统计的时间，服务器流量计数可能延迟。";
 put("last",s.updated?"上次检测 "+s.updated:"");
 put("finding",s.note||(limited?"认证正常，测试站点暂未响应。":""));
 show("report",s.diagnostics);
 if(s.diagnostics){
  el("checks").replaceChildren();
  for(const [label,value,level] of s.checks){
   const div=document.createElement("div"),dt=document.createElement("dt"),dd=document.createElement("dd");
   dt.textContent=label;dd.textContent=value;dd.className=level==="warn"?"caution":level;
   div.append(dt,dd);el("checks").append(div);
  }
  if(autoScroll&&!s.busy){el("report").scrollIntoView({block:"center",behavior:"smooth"});autoScroll=false}
 }
 plot(s.samples||[]);
}
window.chrome.webview.addEventListener("message",event=>{
 const {name,data}=event.data;
 if(name==="update"){
  put("releaseTitle","发现新版本 "+data.version);
  put("notes",data.notes);
  show("newVersion",true);
  openRelease();
  return;
 }
 if(name==="configuration"){
  const old=cfg.active;cfg=data;appearance();
  show("warning",!!cfg.warning);put("warning",cfg.warning);
  if(data.source!=="theme"){
   if(["start","login"].includes(data.source)||!editing||old!==cfg.active||data.source==="remove"){
    fillLogin(cfg.active);
   }
   loadDraft();
   if(data.source==="save")put("saveStatus","设置已保存");
   if(data.source==="remove")put("saveStatus","账号已移除");
  }
  render();
 }else if(name==="palette"){
  cfg.dark=data;appearance();
 }else if(name==="meterToggle"){
  cfg.prefs.floating=el("floating").checked=data;
  meterDraft(page==="settings"&&dirty);
 }else if(name==="status"){
  s=data;
  if(s.state==="online"&&!previouslyOnline){hidePassword();el("password").value=""}
  previouslyOnline=s.state==="online";
  render();
 }else if(name==="samples"){s.samples=data;plot(data)}
 else if(name==="page")nav(data);
 else if(name==="error")error(data);
 else if(name==="hidden"){hidePassword();reveal=false;render()}
});
setInterval(()=>{if(!document.hidden&&s.state==="online")duration()},1000);
post("ready");
})();
