"""Windows 单窗口客户端。WebView2 只承载打包进来的本地页面。"""
import ctypes
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

from controller import Controller
from profiles import Profiles

ROOT = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "HNIUClient" / "v2"
TEST = "--self-test" in sys.argv
TITLE = "HNIU 校园网认证客户端  v2.0"
REPORT = Path(tempfile.gettempdir()) / "HNIU-v2-selftest.json"


def document(test=False):
    html = (ROOT/"app.html").read_text(encoding="utf-8")
    js = (ROOT/"app.js").read_text(encoding="utf-8")
    if test:
        from smoke import SCRIPT
        js = """window.onerror=(message,url,line)=>window.chrome.webview.postMessage(JSON.stringify({name:'js-error',data:[message,line]}));\n""" + js + "\n" + SCRIPT
    return html.replace("/*APP_CSS*/", (ROOT/"app.css").read_text(encoding="utf-8")).replace("/*APP_JS*/",js)


def host():
    ctypes.windll.ole32.CoInitializeEx(None, 2)
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:
        ctypes.windll.user32.SetProcessDPIAware()
    import clr
    lib = ROOT / "lib"
    loader = ctypes.WinDLL(str(lib / "WebView2Loader.dll"))
    for name in ("System.Windows.Forms", "System.Drawing", str(lib/"Hniu.Tray.dll"),
                 str(lib/"Microsoft.Web.WebView2.Core.dll"),
                 str(lib/"Microsoft.Web.WebView2.WinForms.dll")):
        clr.AddReference(name)
    from System import Boolean
    from System.Drawing import Size, Icon, Color
    from System.Threading import EventWaitHandle, EventResetMode, Mutex
    from System.Windows.Forms import (Application, Form, DockStyle, Timer, NotifyIcon,
        FormWindowState, CloseReason, MouseButtons,
        FormStartPosition, Screen, MessageBox, AutoScaleMode)
    from Hniu import TrayMenu
    from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties

    Application.EnableVisualStyles()
    key = r"Local\HNIU.LiYH.v2." + (str(os.getpid())+"." if TEST else "")
    wake = EventWaitHandle(False, EventResetMode.AutoReset, key+"Restore")
    mutex = Mutex(False, key+"Instance")
    try:
        if not mutex.WaitOne(0):
            wake.Set()
            return 0
    except Exception as ex:
        if type(ex).__name__ != "AbandonedMutexException":
            raise
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if TEST else None
    base = Path(tmp.name) if TEST else LOCAL
    base.mkdir(parents=True, exist_ok=True)
    store = Profiles(base if TEST else None)
    form = Form()
    form.AutoScaleMode = getattr(AutoScaleMode, "None")
    form.Text = TITLE
    form.BackColor = Color.FromArgb(246,248,253)
    form.StartPosition = FormStartPosition.CenterScreen
    form.Icon = Icon(str(ROOT/"icons"/"app.ico"))
    area = Screen.PrimaryScreen.WorkingArea
    dpi = form.CreateGraphics()
    scale = dpi.DpiX / 96.0
    dpi.Dispose()
    form.MinimumSize = Size(min(area.Width, int(440*scale)),min(area.Height,int(430*scale)))
    form.Size = Size(min(int(988*scale),area.Width-12),min(int(744*scale),area.Height-12))
    if TEST:
        form.Opacity = 0
        form.ShowInTaskbar = False
    web = WebView2()
    props = CoreWebView2CreationProperties()
    props.UserDataFolder = str(base/"WebView2")
    props.IsInPrivateModeEnabled = Boolean(True)
    web.CreationProperties = props
    web.Dock = DockStyle.Fill
    web.AllowExternalDrop = False
    form.Controls.Add(web)
    tray = NotifyIcon()
    icons = {k:Icon(str(ROOT/"icons"/(k+".ico"))) for k in ("idle","ok","warn","busy")}
    menu = TrayMenu(str(ROOT/"icons"))
    timer = Timer()
    timer.Interval = 160
    state = dict(ready=False, closing=False, passed=False, start=time.monotonic(), zoom=None,
                 tray=None, hidden=False, test_tray=False, error=False)

    def zoom():
        if not state["ready"] or form.WindowState == FormWindowState.Minimized:
            return
        factor = form.DeviceDpi / 96.0
        chosen = store.prefs["scale"]
        desired = 1 if chosen == "auto" else float(chosen)/factor
        height, width = form.ClientSize.Height/factor, form.ClientSize.Width/factor
        # 屏幕较小时优先保证表单与保存栏可用。更窄的窗口自动切换单列。
        allowed = min(width/735, height/610) if width > 670 else min(width/355, height/550)
        value = round(max(0.70,min(desired,allowed)),3)
        if state["zoom"] != value:
            web.ZoomFactor = value
            state["zoom"] = value

    def indicator(data):
        online = data["state"] == "online"
        working = data["busy"] in ("login","logout")
        if working or data["state"] == "checking":
            key,label = "busy",{"login":"正在登录","logout":"正在注销"}.get(data["busy"],"检测中")
        elif online:
            if data["latency"] or data["pending"] or model.eco and not model.next_ext:
                key,label = "ok","已认证"
            else:
                key,label = "warn","已认证，外网检测未通过"
        elif data["state"] == "unknown":
            key,label = "warn","网关无响应"
        elif data["paused"] == "rejected":
            key,label = "warn","认证失败"
        else:
            key,label = "idle","已注销" if data["paused"] == "logout" else "未登录"
        if key != state["tray"]:
            tray.Icon = icons[key]
            state["tray"] = key
        tray.Text = "HNIU 校园网 · " + label + (" · 重连已暂停" if data["paused"] else "")
        summary = label
        if key == "ok" and data["session"].get("provider"):
            summary += " · " + data["session"]["provider"]
        elif online and key == "warn":
            summary = "外网检测未通过"
        interval = store.prefs["interval"]
        hint = ("重连已关闭" if not interval else "重连已暂停" if data["paused"]
                else f"重连间隔 {interval} 分钟")
        menu.UpdateStatus(key, summary, hint)
        login_item.Text = "登录默认账号" if store.active else "登录校园网"
        login_item.Enabled = not online and not working
        logout_item.Enabled = online and not working

    def send(name, data):
        if state["closing"] or not state["ready"]:
            return
        if name == "status":
            indicator(data)
        if name == "configuration":
            menu.SetTheme(data["prefs"]["theme"])
            zoom()
        if name != "samples" or model.visible:
            web.CoreWebView2.PostWebMessageAsJson(json.dumps(dict(name=name,data=data),ensure_ascii=False))

    if TEST:
        from smoke import FakeNetwork
        model = Controller(store,send,io=FakeNetwork())
    else:
        model = Controller(store,send)

    def restore(*args):
        form.Show()
        if form.WindowState == FormWindowState.Minimized:
            form.WindowState = FormWindowState.Normal
        model.visibility(True)
        state["hidden"] = False
        form.Activate()
        zoom()

    def open_page(page):
        restore()
        send("page",page)

    def tray_login():
        open_page("home")
        if store.active:
            model.action("login")
        else:
            send("error","请填写账号和密码后登录。")

    def hide():
        send("hidden",None)
        form.Hide()
        model.visibility(False)
        state["hidden"] = True

    def exit_app(*args):
        state["closing"] = True
        form.Close()

    def close(sender,e):
        if not state["closing"] and e.CloseReason == CloseReason.UserClosing and store.prefs["tray"] and tray.Visible:
            e.Cancel = True
            hide()
            return
        state["closing"] = True
        timer.Stop()
        tray.Visible = False
        model.stop()

    def add_item(key, label, handler):
        item = menu.AddAction(key, label)
        item.Click += lambda sender, event: handler()
        return item
    add_item("open","打开客户端",restore)
    login_item = add_item("login","登录默认账号",tray_login)
    logout_item = add_item("logout","注销下线",lambda:model.action("logout"))
    settings_item = add_item("settings","设置",lambda:open_page("settings"))
    menu.AddDivider()
    add_item("exit","退出客户端",exit_app)
    tray.ContextMenuStrip = menu
    tray.Text = "HNIU 校园网 · 正在启动"
    tray.Icon = icons["busy"]
    tray.MouseClick += lambda sender,e: restore() if e.Button == MouseButtons.Left else None
    form.FormClosing += close

    def resized(*args):
        if not state["ready"] or state["closing"]:
            return
        visible = form.Visible and form.WindowState != FormWindowState.Minimized
        if not visible:
            send("hidden",None)
        model.visibility(visible)
        if visible:
            zoom()
    form.Resize += resized

    def fail(label):
        if state["error"]:
            return
        state["error"] = True
        if TEST:
            REPORT.write_text(json.dumps(dict(ok=False,error=label),ensure_ascii=False),encoding="utf-8")
        else:
            MessageBox.Show(label,TITLE)
        exit_app()

    def message(sender,e):
        if state["closing"] or e.Source != "about:blank":
            return
        try:
            event = json.loads(e.TryGetWebMessageAsString())
            name, data = event["name"],event.get("data")
            if TEST and sys.stdout:
                print("event", name, data if name=="js-error" else "", flush=True)
            if TEST and name=="js-error":
                fail(str(data))
                return
            if name == "ready":
                state["ready"] = True
                tray.Visible = not TEST
            if TEST and name == "exercise":
                hide()
                menu.Opacity = 0
                menu.Show(form.Location)
                opened = menu.Visible and settings_item.Bounds.Bottom <= menu.Height
                settings_item.PerformClick()
                state["test_tray"] = opened and form.Visible and model.visible
                menu.Close()
                return
            if TEST and name == "complete":
                ok = bool(data.get("ok") and state["test_tray"] and len(store.accounts)==2)
                result = dict(ok=ok, result=data, tray=state["test_tray"],accounts=len(store.accounts),
                              runtime=str(web.CoreWebView2.Environment.BrowserVersionString))
                REPORT.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
                state["passed"] = ok
                exit_app()
                return
            model.action(name,data)
        except Exception:
            if TEST:
                fail(traceback.format_exc())
            else:
                send("error","未能完成操作，请重新检测。")

    def initialized(sender,event):
        if TEST and sys.stdout:
            print("webview",event.IsSuccess,flush=True)
        if not event.IsSuccess:
            fail("WebView2 初始化失败。请安装或修复 Microsoft Edge WebView2 运行时。")
            return
        core = web.CoreWebView2
        opts = core.Settings
        opts.AreDevToolsEnabled = False
        opts.AreDefaultContextMenusEnabled = False
        opts.AreBrowserAcceleratorKeysEnabled = False
        opts.IsZoomControlEnabled = False
        opts.IsStatusBarEnabled = False
        opts.AreHostObjectsAllowed = False
        opts.IsPasswordAutosaveEnabled = False
        opts.IsGeneralAutofillEnabled = False
        def block(sender,args):
            if TEST and sys.stdout:
                print("navigation",str(args.Uri)[:60],flush=True)
            if state.get("navigated") or not str(args.Uri).startswith(("data:text/html","about:blank")):
                args.Cancel = True
            else:
                state["navigated"] = True
        def popup(sender,args):
            args.Handled = True
        core.NavigationStarting += block
        core.NewWindowRequested += popup
        if TEST and sys.stdout:
            core.NavigationCompleted += lambda s,e: print("loaded",e.IsSuccess,e.WebErrorStatus,flush=True)
        core.NavigateToString(document(TEST))

    def shown(*args):
        try:
            web.EnsureCoreWebView2Async(None)
        except Exception:
            fail(traceback.format_exc() if TEST else "无法加载界面，请检查 WebView2 运行时。")
    web.CoreWebView2InitializationCompleted += initialized
    web.WebMessageReceived += message
    form.Shown += shown

    def tick(*args):
        if state["closing"]:
            return
        try:
            if wake and wake.WaitOne(0):
                restore()
            if state["ready"]:
                model.tick()
                desired = 750 if model.eco and not model.job else 160
                if timer.Interval != desired:
                    timer.Interval = desired
            if (TEST or not state["ready"]) and time.monotonic()-state["start"]>32:
                fail("客户端启动或自检超时，请检查 WebView2。")
        except Exception:
            fail(traceback.format_exc() if TEST else "界面运行异常，请重新打开客户端。")
    timer.Tick += tick
    timer.Start()
    try:
        Application.Run(form)
    finally:
        timer.Dispose()
        tray.Dispose()
        menu.Dispose()
        for icon in icons.values():
            icon.Dispose()
        form.Dispose()
        if mutex:
            mutex.ReleaseMutex()
            mutex.Dispose()
            wake.Dispose()
        if tmp:
            tmp.cleanup()
    return int(state["error"] or (TEST and not state["passed"]))


if __name__ == "__main__":
    try:
        sys.exit(host())
    except Exception:
        if TEST:
            REPORT.write_text(json.dumps(dict(ok=False,error=traceback.format_exc())),encoding="utf-8")
            raise
        ctypes.windll.user32.MessageBoxW(None,"无法启动，请确认已安装 Microsoft Edge WebView2 和 .NET Framework 4.8。",TITLE,16)
        sys.exit(1)
