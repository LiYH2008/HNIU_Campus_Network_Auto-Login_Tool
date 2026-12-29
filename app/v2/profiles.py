"""持久化只存已确认的设置与凭据，v1.3 数据仅首次导入。"""
import json
import os
from pathlib import Path
import sys
import tempfile
import uuid
import winreg

import portal

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
ENTRY = "HNIU校园网认证客户端"
BASE = dict(auto=False, interval=0, tray=True, eco=True, scale="auto", theme="system",
            floating=True, transparency=6, ball_position=None)
PROVIDERS = dict(portal.CARRIERS)


def startup_command():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, ENTRY)[0]
    except FileNotFoundError:
        return ""


def set_startup_command(command):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if command:
            winreg.SetValueEx(key, ENTRY, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, ENTRY)
            except FileNotFoundError:
                pass


def startup_target():
    path = '"' + sys.executable + '"'
    if not getattr(sys, "frozen", False):
        path += ' "' + str(Path(__file__).with_name("client.py")) + '"'
    return path


def masked(user):
    return user[:2] + "•••" + user[-2:] if len(user) > 5 else (user[:1] + "•••" if user else "未获取")


def clean_user(user, provider):
    user = user.strip()
    for suffix in PROVIDERS.values():
        if suffix and user.lower().endswith(suffix):
            if PROVIDERS.get(provider) != suffix:
                raise ValueError("账号后缀与运营商不一致，请核对运营商。")
            user = user[:-len(suffix)]
            break
    if provider not in PROVIDERS or not (1 <= len(user) <= 100) or any(c.isspace() for c in user):
        raise ValueError("请填写有效的学号或工号，并选择运营商。")
    return user


class Profiles:
    def __init__(self, folder=None):
        self.testing = folder is not None
        self.path = Path(folder or portal.CONFIG_DIR) / "profile-v2.dat"
        self.accounts, self.active, self.prefs = [], "", BASE.copy()
        self.warning = ""
        self.readonly = False
        self.boot = False
        self.other_boot = False
        try:
            if not self.testing:
                command = startup_command()
                self.boot = command == startup_target()
                self.other_boot = bool(command and not self.boot)
            if self.path.exists():
                data = json.loads(portal.dpapi_unprotect(self.path.read_bytes()))
                if data.get("version") != 2:
                    raise ValueError()
                # Older v2 profiles have no desktop meter fields.
                self.prefs.update({k: data["prefs"].get(k,v) for k,v in BASE.items()})
                if type(self.prefs["transparency"]) is not int or not 0 <= self.prefs["transparency"] <= 80:
                    self.prefs["transparency"] = BASE["transparency"]
                pos = self.prefs["ball_position"]
                if not (isinstance(pos,list) and len(pos)==2 and all(type(n) is int and abs(n)<100000 for n in pos)):
                    self.prefs["ball_position"] = None
                self.accounts = data["accounts"]
                for row in self.accounts:
                    if not all(isinstance(row[k], str) and row[k] for k in ("id","user","password","provider")):
                        raise ValueError()
                    clean_user(row["user"], row["provider"])
                self.active = data["active"] if self.get(data["active"]) else ""
            elif not self.testing:
                self.import_v1(portal.load_profile() or {})
        except Exception:
            self.accounts, self.active, self.prefs = [], "", BASE.copy()
            self.warning = "无法读取本地配置。为保留原文件，本次不会覆盖已存账号。"
            self.readonly = True

    def import_v1(self, old):
        if not old:
            return
        self.prefs["theme"] = "dark" if old.get("dark_mode") else "light"
        scale = str(old.get("scale_mode", "auto"))
        if scale in ("1.0", "1.25", "1.5"):
            self.prefs["scale"] = scale
        if old.get("remember") and old.get("account") and old.get("password"):
            carrier = next((name for name, s in portal.CARRIERS if s == old.get("suffix", "")), "校园网")
            user = clean_user(old["account"], carrier)
            minutes = old.get("guard_minutes", portal.load_guard_minutes())
            self.prefs["interval"] = minutes if minutes in (0, 1, 5, 10) else 0
            self.success(dict(user=user, password=old["password"], provider=carrier,
                              remember=True, auto=bool(old.get("auto"))))
        else:
            self.commit(self.accounts, self.active, self.prefs)

    def get(self, key):
        return next((a for a in self.accounts if a["id"] == key), None)

    def public(self):
        return dict(prefs=dict(self.prefs, boot=self.boot), active=self.active, otherBoot=self.other_boot,
                    accounts=[dict(id=a["id"], user=a["user"], provider=a["provider"],
                                   label=masked(a["user"])+" · "+a["provider"]) for a in self.accounts],
                    warning=self.warning)

    def credential(self, data=None):
        if data is None:
            row = self.get(self.active)
            if not row:
                raise ValueError("请先登录并记住一个账号。")
            return dict(row, remember=True, auto=self.prefs["auto"])
        provider = data.get("provider")
        user = clean_user(data.get("user", ""), provider)
        secret = data.get("password", "")
        old = self.get(data.get("id"))
        if not secret and old and (old["user"], old["provider"]) == (user, provider):
            secret = old["password"]
        if not secret or len(secret) > 256:
            raise ValueError("请输入认证密码。")
        return dict(user=user, provider=provider, password=secret,
                    remember=bool(data.get("remember")), auto=bool(data.get("auto")))

    def success(self, login):
        rows = self.accounts.copy()
        prefs = self.prefs.copy()
        old = next((a for a in rows if (a["user"], a["provider"]) ==
                    (login["user"], login["provider"])), None)
        if old:
            rows.remove(old)
        active = ""
        if login["remember"]:
            active = old["id"] if old else uuid.uuid4().hex
            rows.insert(0, dict(id=active, user=login["user"], password=login["password"],
                                provider=login["provider"]))
        else:
            prefs["interval"] = 0
        prefs["auto"] = bool(active and login["auto"])
        self.commit(rows, active, prefs)

    def settings(self, data):
        prefs = self.prefs.copy()
        active = data["active"]
        if active and not self.get(active):
            raise ValueError("请选择已保存的账号。")
        rows = self.accounts
        if not data["remember"]:
            rows = [a for a in rows if a["id"] != active]
            active = ""
        if data["scale"] not in ("auto", "1.0", "1.25", "1.5") or data["interval"] not in (0,1,5,10):
            raise ValueError("请检查重连间隔或缩放比例。")
        prefs.update(auto=bool(active and data["auto"]), interval=data["interval"] if active else 0,
                     scale=data["scale"], tray=bool(data["tray"]), eco=bool(data["eco"]))
        transparency = data.get("transparency", prefs["transparency"])
        if type(transparency) is not int or not 0 <= transparency <= 80:
            raise ValueError("透明度应在 0% 到 80% 之间。")
        prefs.update(floating=bool(data.get("floating",prefs["floating"])),transparency=transparency)
        self.commit(rows, active, prefs, bool(data["boot"]))

    def remove(self, key):
        if not self.get(key):
            return
        rows = [row for row in self.accounts if row["id"] != key]
        prefs, active = self.prefs.copy(), self.active
        if key == active:
            prefs.update(auto=False, interval=0)
            active = ""
        self.commit(rows, active, prefs)

    def commit(self, rows, active, prefs, boot=None):
        if self.readonly:
            raise OSError("profile is read-only")
        payload = dict(version=2, accounts=rows, active=active, prefs=prefs)
        encrypted = portal.dpapi_protect(json.dumps(payload, ensure_ascii=False).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        old_command = None
        temp = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
                temp = Path(f.name)
                f.write(encrypted)
                f.flush()
                os.fsync(f.fileno())
            if boot is not None and boot != self.boot and not self.testing:
                old_command = startup_command()
                set_startup_command(startup_target() if boot else "")
            os.replace(temp, self.path)
        except Exception:
            if old_command is not None:
                set_startup_command(old_command)
            raise
        finally:
            if temp:
                temp.unlink(missing_ok=True)
        if boot is not None:
            if boot != self.boot:
                self.other_boot = False
            self.boot = boot
        self.accounts, self.active, self.prefs = rows, active, prefs
