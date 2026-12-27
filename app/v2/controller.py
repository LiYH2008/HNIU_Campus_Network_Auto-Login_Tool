"""单线程会话状态机。线程只返回结果，过期的任务不能再写状态。"""
import queue
import threading
import time

import network
import portal
from profiles import PROVIDERS


def background(work, done):
    def run():
        try:
            value, error = work(), None
        except Exception as exc:
            value, error = None, exc
        done(value, error)
    threading.Thread(target=run, daemon=True).start()


class Controller:
    def __init__(self, store, send, io=network, launch=background, clock=time.monotonic):
        self.store, self.send, self.io, self.launch, self.now = store, send, io, launch, clock
        self.events = queue.SimpleQueue()
        self.number = self.link = 0
        self.job = self.cancel = None
        self.deadline = 0
        self.info = {}
        self.session = {}
        self.state = "checking"
        self.message = self.last_check = self.last_success = ""
        self.paused = ""
        self.visible = True
        self.page = "home"
        self.startup = store.prefs["auto"]
        self.next_check = self.next_sample = self.next_ext = self.next_signature = 0
        self.next_guard = self.now() + self.interval
        self.previous = self.latency = None
        self.history = []
        self.testing_link = self.sampling = self.inspecting = False
        self.signature = None
        self.closing = False
        self.diagnosing = False
        self.confirm_after = 0

    @property
    def interval(self):
        return self.store.prefs["interval"] * 60

    @property
    def eco(self):
        return not self.visible and self.store.prefs["eco"]

    def post(self, work, callback):
        self.launch(work, lambda result, error: self.events.put((callback, result, error)))

    def stop(self):
        self.closing = True
        self.invalidate()

    def invalidate(self):
        if self.cancel:
            self.cancel.set()
        self.job = self.cancel = None
        self.number += 1

    def start(self, kind, timeout, work, callback):
        self.invalidate()
        self.job = kind
        self.deadline = deadline = self.now() + timeout
        self.cancel = cancel = threading.Event()
        seq = self.number

        def done(value, error):
            if seq != self.number or cancel.is_set() or self.closing:
                return
            if self.now() >= deadline:
                self.timeout()
                return
            self.invalidate()
            callback(value, error)
        self.post(lambda: work(cancel, deadline), done)
        self.publish()

    def timeout(self):
        kind = self.job
        self.invalidate()
        if kind in ("login","logout"):
            self.paused = "timeout"
            self.message = "操作超时，正在重新核对认证状态。"
            self.state = "unknown"
            self.probe("verify")
        else:
            self.on_probe({}, TimeoutError(), "timeout")

    def reset_link(self):
        self.link += 1
        self.testing_link = self.sampling = False
        self.previous = self.latency = None
        self.history.clear()
        self.next_sample = self.next_ext = 0

    def probe(self, reason="manual", login=None):
        if self.job:
            return
        if reason == "diagnose":
            self.page = "detail"
            self.diagnosing = True
        self.start("probe", 8, self.io.probe,
                   lambda res, err: self.on_probe(res, err, reason, login))

    def on_probe(self, info, error, reason, login=None):
        self.last_check = time.strftime("%H:%M:%S")
        now = self.now()
        old = self.info.get("selected")
        self.info = info if info and not error else {}
        card = self.info.get("selected")
        status = self.info.get("status")
        if not card or old != card or status != self.state:
            self.reset_link()
            self.session = {}
        self.next_check = now + (120 if self.eco else 30)
        if not card or status not in ("online", "offline"):
            self.state = "unknown"
            self.message = "未收到认证网关响应，已暂停提交账号。请检查校园网后重新检测。"
            if self.last_success:
                self.message += " 上次成功检测 " + self.last_success
            if self.next_guard <= now:
                self.next_guard = now + self.interval
            self.publish()
            return
        self.last_success = self.last_check
        self.state = status
        automatic = self.startup or reason == "guard"
        if reason != "diagnose" or status == "online":
            self.startup = False
        if status == "online":
            current = network.session(self.info["response"], self.session)
            if self.session and current["user"] != self.session["user"]:
                self.reset_link()
            self.session = current
            if self.paused == "logout":
                self.message = "网关仍显示在线，自动重连已暂停。可再次注销。"
            elif self.paused in ("timeout", "storage"):
                self.message = "已重新确认在线，自动重连暂停。"
            else:
                self.message = "已检测到在线会话，无需重复登录。" if login else ""
                self.paused = ""
            if not self.eco and (reason in ("diagnose", "manual") or now >= self.next_ext):
                self.check_external()
        else:
            if self.paused == "logout":
                self.message = "已主动注销，重新登录后恢复原设置。"
            elif self.paused == "unsupported":
                self.message = "当前认证方式暂不支持，请在浏览器打开校园网门户。"
            elif self.paused == "rejected":
                self.message = "认证未通过，请检查账号、密码和运营商。"
            elif self.paused == "timeout":
                self.message = "当前未登录，自动重试已暂停，请手动登录。"
            else:
                self.message = ""
            if automatic and not self.paused and not login and reason != "diagnose" and self.store.active:
                login = self.store.credential()
            if login:
                self.begin_login(login)
                return
        self.publish()

    def begin_login(self, login):
        card = self.info["selected"]
        self.message = ""
        self.start("login", 15, lambda c,d: self.io.authenticate("login", card, login, c, d),
                   lambda res, err: self.auth_returned(login, res, err))

    def login(self, draft=None):
        if self.job in ("login","logout") or self.state == "online":
            return
        login = self.store.credential(draft)
        self.invalidate()
        self.startup = False
        self.diagnosing = False
        self.probe("prelogin", login)

    def logout(self):
        if self.job in ("login","logout") or self.state != "online":
            return
        self.invalidate()
        self.startup = False
        self.paused = "logout"
        self.message = ""
        card = self.info["selected"]
        account = self.session.get("user")
        if not account:
            account = self.session.get("user","") + PROVIDERS.get(self.session.get("provider"),"")
        self.start("logout", 15, lambda c,d: self.io.authenticate("logout", card, account, c,d),
                   lambda res, err: self.auth_returned(None, res, err))

    def auth_returned(self, login, result, error):
        if error or not result or result.get("result") not in (1,"1","ok"):
            if login and isinstance(error, portal.Unsupported):
                self.state = "offline"
                self.paused = "unsupported"
                self.message = str(error)
                self.publish()
                return
            if login and isinstance(error, portal.Rejected):
                self.state = "offline"
                self.paused = "rejected"
                self.message = "认证未通过，请检查账号、密码和运营商。自动重试已暂停。"
                self.publish()
                return
            self.message = "请求未完成，正在向网关核实结果。"
            self.paused = "timeout" if login else "logout"
            self.probe("verify")
            return
        self.reset_link()
        self.info["response"] = {}
        self.session = {}
        self.state = self.info["status"] = "online" if login else "offline"
        if login:
            self.paused = ""
            self.message = ""
            self.session = network.session({}, login)
            try:
                self.store.success(login)
                self.configuration("login")
            except OSError:
                self.store.warning = "认证成功，但未能保存本次账号。请检查配置目录权限。"
                self.paused = "storage"
                self.configuration("warning")
            self.next_guard = self.now() + self.interval
            if not self.eco:
                self.check_external()
        else:
            self.paused = "logout"
            self.message = "已主动注销，重新登录后恢复原设置。"
        self.confirm_after = self.now()+2
        self.publish()

    def check_external(self):
        if self.testing_link or self.state != "online" or self.eco:
            return
        card, seq = self.info["selected"], self.link
        self.testing_link = True
        self.next_ext = self.now()+15
        def done(ms, err):
            if seq != self.link:
                return
            self.testing_link = False
            self.latency = ms if not err else None
            self.publish()
        self.post(lambda: self.io.external(card), done)

    def sample(self):
        self.next_sample = self.now()+1
        if self.sampling:
            return
        self.sampling = True
        seq, card = self.link, self.info["selected"]
        def done(values, err):
            if seq != self.link:
                return
            self.sampling = False
            if err or not values or self.eco:
                self.previous = None
                return
            now = self.now()
            previous = self.previous
            self.previous = (now, *values)
            if previous and 0.15 < now-previous[0] < 5:
                duration = now-previous[0]
                rx, tx = values[0]-previous[1], values[1]-previous[2]
                if min(rx,tx) >= 0:
                    self.history = [x for x in self.history if now-x[0]<=60]
                    self.history.append((now, rx/duration, tx/duration))
                    self.send("samples", self.samples())
                    return
            self.history.clear()
            self.send("samples", [])
        self.post(lambda: self.io.counters(card), done)

    def samples(self):
        return [[round(self.now()-t, 2), round(r), round(s)] for t,r,s in self.history]

    def inspect_link(self):
        self.next_signature = self.now() + (15 if self.eco else 4)
        if self.inspecting:
            return
        self.inspecting = True
        def done(sig, err):
            self.inspecting = False
            if err:
                return
            changed = self.signature is not None and self.signature != sig
            self.signature = sig
            if changed:
                self.invalidate()
                self.reset_link()
                self.session, self.info = {}, {}
                self.state = "checking"
                self.message = "网络发生变化，正在确认校园网状态。"
                self.probe("network")
        self.post(self.io.signature, done)

    def tick(self):
        if self.closing:
            return
        now = self.now()
        if self.job and now >= self.deadline:
            self.timeout()
        while not self.events.empty():
            fn, result, error = self.events.get_nowait()
            fn(result, error)
        if now >= self.next_signature:
            self.inspect_link()
        if not self.job:
            if self.confirm_after and now >= self.confirm_after:
                self.confirm_after = 0
                self.probe("verify")
            elif self.interval and self.store.active and not self.paused and now >= self.next_guard:
                self.next_guard = now + self.interval
                self.probe("guard")
            elif now >= self.next_check and (not self.eco or self.startup):
                self.probe("periodic")
        if self.state == "online" and not self.eco:
            if now >= self.next_sample and self.page == "home":
                self.sample()
            if now >= self.next_ext:
                self.check_external()

    def visibility(self, show):
        if show == self.visible:
            return
        self.visible = show
        if show:
            self.publish()
            self.next_check = self.next_signature = 0
        elif self.eco:
            self.previous = None
            self.history.clear()

    def configuration(self, source):
        self.send("configuration", dict(self.store.public(), source=source))

    def publish(self):
        card = self.info.get("selected") or {}
        self.send("status", dict(state=self.state, busy=self.job, paused=self.paused,
                  note=self.message, card=card, count=len(self.info.get("cards", [])),
                  session=self.session, updated=self.last_check, latency=self.latency,
                  pending=self.testing_link, samples=self.samples(), diagnostics=self.diagnosing,
                  checks=network.diagnostics(self.info,self.latency,self.testing_link) if self.diagnosing else []))

    def action(self, name, data=None):
        try:
            if name == "ready":
                self.configuration("start")
                self.publish()
                self.probe("startup")
            elif name == "login":
                self.login(data)
            elif name == "logout":
                self.logout()
            elif name in ("manual", "diagnose"):
                if name == "diagnose" and self.job == "probe":
                    self.invalidate()
                self.probe(name)
            elif name == "page" and data in ("home","settings","detail"):
                self.page = data
                if data == "detail":
                    self.probe("detail")
            elif name == "theme" and data in ("light","dark","system"):
                self.store.commit(self.store.accounts, self.store.active, dict(self.store.prefs,theme=data))
                self.configuration("theme")
            elif name in ("save", "remove"):
                if self.job in ("login","logout"):
                    raise ValueError("请等待认证操作结束。")
                if name == "save":
                    self.store.settings(data)
                else:
                    self.store.remove(data)
                recheck = bool(self.job)
                self.invalidate()
                self.startup = False
                self.next_guard = self.now()+self.interval
                self.configuration(name)
                self.publish()
                if recheck:
                    self.probe("verify")
        except ValueError as e:
            self.send("error", str(e))
        except (KeyError, OSError, TypeError):
            self.send("error", "无法更新本地配置，请检查目录权限和开机启动权限。")
