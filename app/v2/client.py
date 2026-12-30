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
import updates
from profiles import Profiles

ROOT = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "HNIUClient" / "v2"
TEST = "--self-test" in sys.argv
TITLE = "HNIU 校园网认证客户端  v" + updates.VERSION
REPORT = Path(tempfile.gettempdir()) / "HNIU-v2-selftest.json"


def document(test=False, dark=False):
    html = (ROOT/"app.html").read_text(encoding="utf-8")
    html = html.replace('lang="zh-CN"><head>', 'lang="zh-CN" data-skin="'+('dark' if dark else 'light')+'"><head>')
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
    from Hniu import TrayMenu, FloatingBall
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
    def surface_color(dark):
        return Color.FromArgb(13,19,33) if dark else Color.FromArgb(244,246,253)
    form.BackColor = surface_color(TrayMenu.ResolveDark(store.prefs["theme"]))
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
    web.DefaultBackgroundColor = form.BackColor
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
    ball = FloatingBall()
    ball.ContextMenuStrip = menu
    position = store.prefs["ball_position"]
    ball.Place(*(position or (0,0)), bool(position))
    timer = Timer()
    timer.Interval = 160
    state = dict(ready=False, closing=False, passed=False, start=time.monotonic(), zoom=None,
                 tray=None, hidden=False, test_tray=False, error=False,
                 ball_tone="busy",ball_text="检测中",meter_checks=[],dark=None,next_theme=0,theme_checks=[])

    def sync_theme():
        dark = TrayMenu.ResolveDark(store.prefs["theme"])
        state["next_theme"] = time.monotonic()+3
        if state["dark"] == dark:
            return False
        state["dark"] = dark
        form.BackColor = web.DefaultBackgroundColor = surface_color(dark)
        ball.SetDark(dark)
        menu.SetTheme("dark" if dark else "light")
        # 支持深色标题栏的 Windows 版本使用 20，较早版本使用 19。
        flag = ctypes.c_int(int(dark))
        hwnd = ctypes.c_void_p(form.Handle.ToInt64())
        for key in (20,19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,key,ctypes.byref(flag),4)==0:
                break
        return True

    def reading(samples):
        if not model.meter_visible:
            return
        down,up = (-1,-1)
        if model.state=="online" and samples and samples[-1][0] < 5:
            down,up = samples[-1][1:]
        ball.SetReading(state["ball_tone"],state["ball_text"],float(down),float(up))

    def show_meter(visible, transparency):
        ball.SetTransparency(int(transparency))
        model.meter(visible)
        ball_item.Text = "关闭悬浮球" if visible else "开启悬浮球"
        if visible:
            reading(model.samples())
            if not TEST and not ball.Visible:
                ball.Show()
        else:
            ball.Hide()

    def persist_meter(**changes):
        try:
            store.commit(store.accounts,store.active,dict(store.prefs,**changes))
        except OSError:
            send("error","无法保存悬浮球设置，请检查配置目录权限。")

    def toggle_meter(*args):
        visible = not model.meter_visible
        persist_meter(floating=visible)
        show_meter(visible,store.prefs["transparency"])
        send("meterToggle",visible)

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
        retry = data["retry"]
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
        if retry:
            key,label = "warn","网关无响应" if data["state"] == "unknown" else "重连失败"
        state["ball_tone"] = key
        state["ball_text"] = ("已连接" if key=="ok" else "外网异常" if online and key=="warn"
                              else "待重连" if retry and data["state"]=="offline" else
                              "无响应" if label=="网关无响应" else label)
        reading(data["samples"])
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
        if retry:
            hint = f"{retry} 秒后重试"
            tray.Text = f"HNIU 校园网 · {label} · {hint}"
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
            sync_theme()
            data["dark"] = state["dark"]
            if data["source"] != "theme":
                show_meter(data["prefs"]["floating"],data["prefs"]["transparency"])
            zoom()
        if name == "samples":
            reading(data)
        if name != "samples" or (model.visible and model.page=="home"):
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
    ball_item = add_item("floating","关闭悬浮球",toggle_meter)
    menu.AddDivider()
    add_item("exit","退出客户端",exit_app)
    tray.ContextMenuStrip = menu
    tray.Text = "HNIU 校园网 · 正在启动"
    tray.Icon = icons["busy"]
    tray.MouseClick += lambda sender,e: restore() if e.Button == MouseButtons.Left else None
    ball.OpenHome += lambda sender,e: open_page("home")
    ball.PositionSaved += lambda sender,e: persist_meter(ball_position=[ball.Left,ball.Top])
    ball.CloseRequested += toggle_meter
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
            if name == "openRelease":
                if not TEST and update_found:
                    os.startfile(updates.LATEST)
                return
            if name == "meterPreview":
                show_meter(bool(data["floating"]),data["transparency"])
                return
            if TEST and name == "simulate-update":
                send("update", dict(version="v2.10.0", notes="<b>日志</b>"))
                return
            if TEST and name == "exercise":
                hide()
                ball_item.PerformClick()
                state["meter_checks"].append(not model.meter_visible and not store.prefs["floating"])
                ball_item.PerformClick()
                state["meter_checks"].append(model.meter_visible and store.prefs["floating"])
                menu.Opacity = 0
                menu.Show(form.Location)
                opened = menu.Visible and settings_item.Bounds.Bottom <= menu.Height
                settings_item.PerformClick()
                state["test_tray"] = opened and form.Visible and model.visible
                menu.Close()
                return
            if TEST and name == "verify-meter":
                state["meter_checks"].append(ball.Transparency==data)
                return
            if TEST and name == "verify-theme":
                dark=TrayMenu.ResolveDark(data)
                state["theme_checks"].append(store.prefs["theme"]==data and state["dark"]==dark
                        and ball.Dark==dark and (menu.BackColor.GetBrightness()<0.5)==dark
                        and (form.BackColor.GetBrightness()<0.5)==dark
                        and Profiles(base).prefs["theme"]==data)
                return
            if TEST and name == "complete":
                meter_ok = (state["meter_checks"]==[True]*4 and ball.Transparency==28
                            and Profiles(base).prefs["transparency"]==28
                            and ball.Upload!="—" and ball.Download!="—")
                theme_ok=state["theme_checks"]==[True]*3
                ok = bool(data.get("ok") and state["test_tray"] and meter_ok and theme_ok and len(store.accounts)==2)
                result = dict(ok=ok, result=data, tray=state["test_tray"],meter=meter_ok,theme=theme_ok,accounts=len(store.accounts),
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
        core.NavigateToString(document(TEST,state["dark"]))

    def shown(*args):
        try:
            sync_theme()
            web.EnsureCoreWebView2Async(None)
        except Exception:
            fail(traceback.format_exc() if TEST else "无法加载界面，请检查 WebView2 运行时。")
    web.CoreWebView2InitializationCompleted += initialized
    web.WebMessageReceived += message
    form.Shown += shown

    next_update = 0
    update_found = False
    was_online = False
    checking_update = False

    def update_done(result, error):
        nonlocal checking_update, next_update, update_found
        checking_update = False
        next_update = time.monotonic() + (1800 if error else 21600)
        if result:
            update_found = True
            send("update", result)

    def poll_update():
        nonlocal checking_update, was_online
        online = model.state == "online"
        if not checking_update and (time.monotonic() >= next_update or (online and not was_online)):
            checking_update = True
            model.post(updates.check_update, update_done)
        was_online = online

    def tick(*args):
        if state["closing"]:
            return
        try:
            if wake and wake.WaitOne(0):
                restore()
            if state["ready"]:
                if store.prefs["theme"]=="system" and time.monotonic()>=state["next_theme"] and sync_theme():
                    send("palette",state["dark"])
                model.tick()
                if not TEST and not update_found:
                    poll_update()
                desired = 750 if not model.monitoring and not model.job else 160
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
        ball.Dispose()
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
