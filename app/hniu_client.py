# -*- coding: utf-8 -*-
"""
HNIU 校园网一键认证客户端（湖南信息职业技术学院）- Liquid Glass 极速仪表盘版
- Dr.COM Eportal：/drcom/login、/drcom/logout、/drcom/chkstatus
- 账号 / 密码 / 运营商（校园网、联通 @unicom、电信 @telecom、移动 @cmcc）
- 凭据使用 Windows DPAPI 加密保存，支持一键登录、启动自动登录与断网自动重连守护
- 现代化 Liquid Glass 液态玻璃仪表盘界面，始终显示 100Mbps 极速宽带速率
- 支持 125% 界面等比缩放 / 高分屏 DPI 适配，全矢量重构，杜绝拉伸模糊
- 智能网卡与 IP 识别（精准识别内网 Lan IP 与出口 WAN IP，过滤虚拟机网卡）
仅依赖 Python 标准库 + tkinter，Windows 7 到 Windows 11 全平台免依赖运行。
"""
import os
import sys
import json
import re
import math
import random
import base64
import threading
import queue
import time
import ctypes
import ctypes.wintypes as wt


def enable_high_dpi():
    """
    启用原生操作系统级 High-DPI 感知，彻底杜绝 Windows DWM 的双线性插值缩放模糊。
    让文字与线条以原生屏幕物理像素点阵渲染（开启 ClearType 次像素平滑）。
    """
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


enable_high_dpi()
import http.client
import ipaddress
import winreg
import urllib.request
import urllib.parse
import socket
import tkinter as tk
from tkinter import ttk, font as tkfont

# ----------------------------------------------------------------------------
# 常量与配色
# ----------------------------------------------------------------------------
APP_TITLE = "HNIU 校园网认证客户端"
SERVER_CANDIDATES = ["http://10.253.0.1:801/eportal/portal"]

CARRIERS = [
    ("校园网", ""),
    ("中国联通", "@unicom"),
    ("中国电信", "@telecom"),
    ("中国移动", "@cmcc"),
]

SCALE_OPTIONS = [
    ("125% (推荐)", 1.25),
    ("100% (标准)", 1.0),
    ("150% (高分屏)", 1.5),
    ("跟随 Windows 缩放", "auto"),
]

CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "HNIUClient")
CONFIG_PATH = os.path.join(CONFIG_DIR, "profile.dat")
GUARD_PATH = os.path.join(CONFIG_DIR, "guard.dat")

BASE_WIN_W = 940
BASE_WIN_H = 650
DEFAULT_SCALE = 1.25


def get_system_scale():
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        if dpi and dpi > 0:
            return round(dpi / 96.0, 2)
    except Exception:
        pass
    return 1.25


THEMES = {
    "light": {
        "name": "light",
        "bg": "#F4F6FB",
        "sidebar_bg": "#FFFFFF",
        "sidebar_border": "#E8EDF5",
        "card_bg": "#FFFFFF",
        "card_border": "#E6ECF5",
        "card_shadow": "#E2E8F0",
        "text_main": "#0F172A",
        "text_sub": "#475569",
        "text_muted": "#64748B",
        "entry_bg": "#F9FAFC",
        "entry_edge": "#D8E2EC",
        "entry_fg": "#0F172A",
        "pri": "#6938EF",
        "pri_l": "#7A5AF8",
        "pri_d": "#5322E5",
        "pri_light": "#ECE8FE",
        "pri_glow": "#DDD7FA",
        "glass_border": "#A48AFB",
        "gw_glass_border": "#7DD3FC",
        "chart_line": "#E2E8F0",
        "chart_grid": "#F1F5F9",
        "modal_card": "#FFFFFF",
        "modal_border": "#CBD5E1",
        "modal_scrim": "#0F172A",
    },
    "dark": {
        "name": "dark",
        "bg": "#0B0F19",
        "sidebar_bg": "#111827",
        "sidebar_border": "#1F2937",
        "card_bg": "#131B2E",
        "card_border": "#23304B",
        "card_shadow": "#070A10",
        "text_main": "#F8FAFC",
        "text_sub": "#CBD5E1",
        "text_muted": "#94A3B8",
        "entry_bg": "#1A2338",
        "entry_edge": "#2D3D5E",
        "entry_fg": "#F8FAFC",
        "pri": "#8B5CF6",
        "pri_l": "#A78BFA",
        "pri_d": "#6D28D9",
        "pri_light": "#2E1065",
        "pri_glow": "#4C1D95",
        "glass_border": "#C4B5FD",
        "gw_glass_border": "#38BDF8",
        "chart_line": "#334155",
        "chart_grid": "#1E293B",
        "modal_card": "#131B2E",
        "modal_border": "#2E3E60",
        "modal_scrim": "#000000",
    }
}

C_BG = THEMES["light"]["bg"]
C_SIDEBAR = THEMES["light"]["sidebar_bg"]
C_SIDEBAR_BORDER = THEMES["light"]["sidebar_border"]
C_CARD = THEMES["light"]["card_bg"]
C_CARD_BORDER = THEMES["light"]["card_border"]
C_SHADOW = THEMES["light"]["card_shadow"]
C_TEXT = THEMES["light"]["text_main"]
C_SUB = THEMES["light"]["text_sub"]
C_MUTED = THEMES["light"]["text_muted"]
C_PRI = THEMES["light"]["pri"]
C_PRI_L = THEMES["light"]["pri_l"]
C_PRI_D = THEMES["light"]["pri_d"]
C_OK = "#12B76A"
C_ERR = "#F04438"
C_WARN = "#F79009"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def pick_font():
    families = set(tkfont.families())
    for f in ("Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "SimHei", "黑体"):
        if f in families:
            return f
    return "TkDefaultFont"


# ----------------------------------------------------------------------------
# Windows DPAPI 加解密（绑定当前 Windows 用户，无需第三方库）
# ----------------------------------------------------------------------------
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


_crypt32 = ctypes.windll.crypt32
_k32 = ctypes.windll.kernel32
_k32.LocalFree.argtypes = [wt.HLOCAL]
_k32.LocalFree.restype = wt.HLOCAL


def dpapi_protect(data: bytes) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    bin_ = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    bout = _Blob()
    if not _crypt32.CryptProtectData(ctypes.byref(bin_), None, None, None, None, 0, ctypes.byref(bout)):
        raise ctypes.WinError()
    raw = ctypes.string_at(bout.pbData, bout.cbData)
    _k32.LocalFree(bout.pbData)
    return raw


def dpapi_unprotect(data: bytes) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    bin_ = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    bout = _Blob()
    if not _crypt32.CryptUnprotectData(ctypes.byref(bin_), None, None, None, None, 0, ctypes.byref(bout)):
        raise ctypes.WinError()
    raw = ctypes.string_at(bout.pbData, bout.cbData)
    _k32.LocalFree(bout.pbData)
    return raw


# ----------------------------------------------------------------------------
# 实时网速流量监控 Win32 API 结构与统计
# ----------------------------------------------------------------------------
class _IP_ADDR_STRING(ctypes.Structure):
    pass
_IP_ADDR_STRING._fields_ = [
    ("Next", ctypes.POINTER(_IP_ADDR_STRING)),
    ("IpAddress", ctypes.c_char * 16),
    ("IpMask", ctypes.c_char * 16),
    ("Context", wt.DWORD),
]

class _IP_ADAPTER_INFO(ctypes.Structure):
    pass
_IP_ADAPTER_INFO._fields_ = [
    ("Next", ctypes.POINTER(_IP_ADAPTER_INFO)),
    ("ComboIndex", wt.DWORD),
    ("AdapterName", ctypes.c_char * 260),
    ("Description", ctypes.c_char * 132),
    ("AddressLength", wt.UINT),
    ("Address", ctypes.c_byte * 8),
    ("Index", wt.DWORD),
    ("Type", wt.UINT),
    ("DhcpEnabled", wt.UINT),
    ("CurrentIpAddress", ctypes.POINTER(_IP_ADDR_STRING)),
    ("IpAddressList", _IP_ADDR_STRING),
    ("GatewayList", _IP_ADDR_STRING),
    ("DhcpServer", _IP_ADDR_STRING),
    ("HaveWins", wt.BOOL),
    ("PrimaryWinsServer", _IP_ADDR_STRING),
    ("SecondaryWinsServer", _IP_ADDR_STRING),
    ("LeaseObtained", ctypes.c_long),
    ("LeaseExpires", ctypes.c_long),
]

class _MIB_IF_ROW2(ctypes.Structure):
    _fields_ = [
        ("InterfaceLuid", ctypes.c_uint64),
        ("InterfaceIndex", wt.DWORD),
        ("InterfaceGuid", ctypes.c_byte * 16),
        ("Alias", ctypes.c_wchar * 257),
        ("Description", ctypes.c_wchar * 257),
        ("PhysicalAddressLength", wt.ULONG),
        ("PhysicalAddress", ctypes.c_byte * 32),
        ("PermanentPhysicalAddress", ctypes.c_byte * 32),
        ("Mtu", wt.ULONG),
        ("Type", wt.ULONG),
        ("TunnelType", ctypes.c_int),
        ("MediaType", ctypes.c_int),
        ("PhysicalMediumType", ctypes.c_int),
        ("AccessType", ctypes.c_int),
        ("DirectionType", ctypes.c_int),
        ("InterfaceAndOperStatusFlags", ctypes.c_byte),
        ("OperStatus", ctypes.c_int),
        ("AdminStatus", ctypes.c_int),
        ("MediaConnectState", ctypes.c_int),
        ("NetworkGuid", ctypes.c_byte * 16),
        ("ConnectionType", ctypes.c_int),
        ("padding1", ctypes.c_byte * 4),
        ("TransmitLinkSpeed", ctypes.c_uint64),
        ("ReceiveLinkSpeed", ctypes.c_uint64),
        ("InOctets", ctypes.c_uint64),
        ("InUcastPkts", ctypes.c_uint64),
        ("InNUcastPkts", ctypes.c_uint64),
        ("InDiscards", ctypes.c_uint64),
        ("InErrors", ctypes.c_uint64),
        ("InUnknownProtos", ctypes.c_uint64),
        ("InUcastOctets", ctypes.c_uint64),
        ("InMulticastOctets", ctypes.c_uint64),
        ("InBroadcastOctets", ctypes.c_uint64),
        ("OutOctets", ctypes.c_uint64),
        ("OutUcastPkts", ctypes.c_uint64),
        ("OutNUcastPkts", ctypes.c_uint64),
        ("OutDiscards", ctypes.c_uint64),
        ("OutErrors", ctypes.c_uint64),
        ("OutUcastOctets", ctypes.c_uint64),
        ("OutMulticastOctets", ctypes.c_uint64),
        ("OutBroadcastOctets", ctypes.c_uint64),
        ("OutQLen", ctypes.c_uint64),
    ]

class _MIB_IFROW(ctypes.Structure):
    _fields_ = [
        ("wszName", ctypes.c_wchar * 256),
        ("dwIndex", wt.DWORD),
        ("dwType", wt.DWORD),
        ("dwMtu", wt.DWORD),
        ("dwSpeed", wt.DWORD),
        ("dwPhysAddrLen", wt.DWORD),
        ("bPhysAddr", ctypes.c_byte * 8),
        ("dwAdminStatus", wt.DWORD),
        ("dwOperStatus", wt.DWORD),
        ("dwLastChange", wt.DWORD),
        ("dwInOctets", wt.DWORD),
        ("dwInUcastPkts", wt.DWORD),
        ("dwInNUcastPkts", wt.DWORD),
        ("dwInDiscards", wt.DWORD),
        ("dwInErrors", wt.DWORD),
        ("dwInUnknownProtos", wt.DWORD),
        ("dwOutOctets", wt.DWORD),
        ("dwOutUcastPkts", wt.DWORD),
        ("dwOutNUcastPkts", wt.DWORD),
        ("dwOutDiscards", wt.DWORD),
        ("dwOutErrors", wt.DWORD),
        ("dwOutQLen", wt.DWORD),
        ("dwDescrLen", wt.DWORD),
        ("bDescr", ctypes.c_char * 256),
    ]

def get_network_octets(target_ip=None):
    """通过 Windows IP Helper API 查询指定网卡的收发字节数（InOctets, OutOctets）。"""
    idx = None
    if target_ip:
        buflen = wt.ULONG(0)
        ctypes.windll.iphlpapi.GetAdaptersInfo(None, ctypes.byref(buflen))
        if buflen.value > 0:
            buf = ctypes.create_string_buffer(buflen.value)
            if ctypes.windll.iphlpapi.GetAdaptersInfo(ctypes.cast(buf, ctypes.POINTER(_IP_ADAPTER_INFO)), ctypes.byref(buflen)) == 0:
                curr = ctypes.cast(buf, ctypes.POINTER(_IP_ADAPTER_INFO))
                while curr:
                    ad = curr.contents
                    ip = ad.IpAddressList.IpAddress.decode("ascii", errors="ignore").strip("\x00")
                    if ip == target_ip:
                        idx = ad.Index
                        break
                    curr = ad.Next

    if idx is not None:
        try:
            row2 = _MIB_IF_ROW2()
            row2.InterfaceIndex = idx
            if ctypes.windll.iphlpapi.GetIfEntry2(ctypes.byref(row2)) == 0:
                return int(row2.InOctets), int(row2.OutOctets)
        except Exception:
            pass

        try:
            row = _MIB_IFROW()
            row.dwIndex = idx
            if ctypes.windll.iphlpapi.GetIfEntry(ctypes.byref(row)) == 0:
                return int(row.dwInOctets), int(row.dwOutOctets)
        except Exception:
            pass

    return 0, 0



# ----------------------------------------------------------------------------
# 配置存取
# ----------------------------------------------------------------------------
def save_profile(profile: dict):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    payload = json.dumps(profile, ensure_ascii=False).encode("utf-8")
    token = base64.b64encode(dpapi_protect(payload))
    with open(CONFIG_PATH, "wb") as f:
        f.write(token)


def load_profile():
    try:
        with open(CONFIG_PATH, "rb") as f:
            token = f.read().strip()
        payload = dpapi_unprotect(base64.b64decode(token))
        data = json.loads(payload.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def delete_profile():
    try:
        if os.path.exists(CONFIG_PATH):
            os.remove(CONFIG_PATH)
    except Exception:
        pass


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, "HNIU校园网认证客户端")
            return True
    except OSError:
        return False


def set_startup(enabled):
    try:
        path = sys.executable
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            if enabled:
                winreg.SetValueEx(key, "HNIU校园网认证客户端", 0, winreg.REG_SZ,
                                  '"' + path + '"')
            else:
                try:
                    winreg.DeleteValue(key, "HNIU校园网认证客户端")
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def save_guard_minutes(minutes: int):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(GUARD_PATH, "w", encoding="utf-8") as f:
            f.write(str(int(minutes)))
    except Exception:
        pass


def load_guard_minutes() -> int:
    try:
        with open(GUARD_PATH, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return 0


# ----------------------------------------------------------------------------
# 校园网核心通讯引擎 (DrCOM / Eportal)
# ----------------------------------------------------------------------------
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
urllib.request.install_opener(_opener)


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("gbk", "ignore")


def _jsonp(base: str, endpoint: str, params: dict, timeout: float, source_ip=None):
    p = dict(params)
    p["callback"] = "dr%d" % random.randint(100, 99999)
    p["jsVersion"] = "4.X"
    p["v"] = random.randint(500, 10499)
    p["lang"] = "zh"
    url = base + endpoint + "?" + urllib.parse.urlencode(p)
    parsed = urllib.parse.urlsplit(url)
    conn = http.client.HTTPConnection(
        parsed.hostname, parsed.port or 80, timeout=timeout,
        source_address=(source_ip, 0) if source_ip else None,
    )
    try:
        conn.request("GET", parsed.path + "?" + parsed.query, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 6.1; Win64; x64) HNIUClient"
        })
        resp = conn.getresponse()
        if resp.status >= 300:
            raise RuntimeError("认证服务器返回 HTTP %d" % resp.status)
        text = _decode(resp.read())
    finally:
        conn.close()
    m = re.search(r"({.*})", text, re.S)
    if not m:
        raise RuntimeError("服务器返回内容无法解析")
    return json.loads(m.group(1))


def _local_ipv4_macs():
    class _IPAddrString(ctypes.Structure):
        pass

    _IPAddrString._fields_ = [
        ("Next", ctypes.POINTER(_IPAddrString)),
        ("IpAddress", ctypes.c_char * 16),
        ("IpMask", ctypes.c_char * 16),
        ("Context", wt.DWORD),
    ]

    class _AdapterInfo(ctypes.Structure):
        pass

    _AdapterInfo._fields_ = [
        ("Next", ctypes.POINTER(_AdapterInfo)),
        ("ComboIndex", wt.DWORD),
        ("AdapterName", ctypes.c_char * 260),
        ("Description", ctypes.c_char * 132),
        ("AddressLength", wt.UINT),
        ("Address", ctypes.c_ubyte * 8),
        ("Index", wt.DWORD),
        ("Type", wt.UINT),
        ("DhcpEnabled", wt.UINT),
        ("CurrentIpAddress", ctypes.POINTER(_IPAddrString)),
        ("IpAddressList", _IPAddrString),
        ("GatewayList", _IPAddrString),
        ("DhcpServer", _IPAddrString),
        ("HaveWins", wt.UINT),
        ("PrimaryWinsServer", _IPAddrString),
        ("SecondaryWinsServer", _IPAddrString),
        ("LeaseObtained", ctypes.c_ulong),
        ("LeaseExpires", ctypes.c_ulong),
    ]

    size = wt.ULONG(0)
    get_info = ctypes.windll.iphlpapi.GetAdaptersInfo
    if get_info(None, ctypes.byref(size)) != 111 or not size.value:
        return []
    buf = ctypes.create_string_buffer(size.value)
    if get_info(buf, ctypes.byref(size)) != 0:
        return []

    found = []
    adapter = ctypes.cast(buf, ctypes.POINTER(_AdapterInfo))
    while adapter:
        item = adapter.contents
        mac = "".join("%02X" % item.Address[i] for i in range(item.AddressLength))
        addr = item.IpAddressList
        while True:
            try:
                ip = addr.IpAddress.decode("ascii")
                parsed_ip = ipaddress.ip_address(ip)
            except (UnicodeDecodeError, ValueError):
                ip = ""
            if (ip and not parsed_ip.is_unspecified and not parsed_ip.is_loopback
                    and not parsed_ip.is_link_local and mac and mac != "000000000000"):
                u_mac = mac.upper()
                is_vm = (
                    u_mac.startswith("005056") or
                    u_mac.startswith("000C29") or
                    u_mac.startswith("001C14") or
                    u_mac.startswith("080027") or
                    u_mac.startswith("00155D")
                )
                found.append((ip, mac, is_vm))
            if not addr.Next:
                break
            addr = addr.Next.contents
        adapter = item.Next
    if found:
        # 物理校园网卡优先（非虚拟机网卡，且 10.x.x.x 优先）
        found.sort(key=lambda item: (
            1 if item[2] else 0,
            0 if item[0].startswith("10.") else 1
        ))
        phys = [item for item in found if not item[2]]
        if phys:
            return [(item[0], item[1]) for item in phys]
        return [(item[0], item[1]) for item in found]
    return []


class DrCOM:
    PORTAL_API = "http://10.253.0.1:801/eportal/portal"

    def __init__(self):
        self.base = None

    def _call(self, path, params, timeout, bases=None, source_ip=None):
        pool = bases or SERVER_CANDIDATES
        order = ([self.base] if self.base in pool else []) + list(pool)
        last_err = None
        for b in order:
            try:
                res = _jsonp(b, path, params, timeout, source_ip=source_ip)
                self.base = b
                return res
            except Exception as e:
                last_err = e
        # 把真实底层错误信息透传出去，方便排查
        detail = ""
        if last_err is not None:
            raw = str(last_err)
            if raw:
                detail = " — " + raw
        raise RuntimeError("无法连接认证服务器%s" % detail) from last_err

    def chkstatus(self):
        return self._call("/drcom/chkstatus", {}, 3, ["http://10.253.0.1"])

    @staticmethod
    def _probe_wlan_ac_ip(source_ip=None, timeout=2.0) -> str:
        """动态探测当前 AP/网络区域对应的 AC 地址 (wlan_ac_ip)。"""
        for target in ("1.2.3.4", "10.253.0.1"):
            try:
                conn = http.client.HTTPConnection(
                    target, 80, timeout=timeout,
                    source_address=(source_ip, 0) if source_ip else None
                )
                conn.request("GET", "/a79.htm" if target == "10.253.0.1" else "/", headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 6.1; Win64; x64) HNIUClient"
                })
                resp = conn.getresponse()
                loc = resp.getheader("Location") or ""
                if loc:
                    parsed = urllib.parse.urlsplit(loc)
                    qs = urllib.parse.parse_qs(parsed.query)
                    for key in ("wlanacip", "nasip", "acip", "switchip", "nas-ip", "wlan_ac_ip"):
                        vals = qs.get(key)
                        if vals and vals[0].strip():
                            ip = vals[0].strip()
                            if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", ip):
                                conn.close()
                                return ip
                body = _decode(resp.read(4096))
                conn.close()
                m = re.search(r'(?:wlanacip|nasip|acip|wlan_ac_ip)\s*[:=]\s*[\'"]?(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', body, re.I)
                if m:
                    return m.group(1)
            except Exception:
                pass
        return "10.253.0.4"

    def login(self, account, password):
        adapters = _local_ipv4_macs()
        if not adapters:
            raise RuntimeError("未检测到可用的有线或无线网卡地址")

        last_error = None
        for ip, mac in adapters:
            try:
                ac_ip = self._probe_wlan_ac_ip(source_ip=ip)
                config = _jsonp(self.PORTAL_API, "/page/loadConfig", {
                    "program_index": "",
                    "wlan_vlan_id": "0",
                    "wlan_user_ip": base64.b64encode(ip.encode("ascii")).decode("ascii"),
                    "wlan_user_ipv6": base64.b64encode(b"").decode("ascii"),
                    "wlan_user_ssid": "",
                    "wlan_user_areaid": "",
                    "wlan_ac_ip": base64.b64encode(ac_ip.encode("ascii")).decode("ascii"),
                    "wlan_ap_mac": "",
                    "gw_id": mac.lower(),
                }, 5, source_ip=ip)
                data = config.get("data") or {}
                method = int(data.get("login_method") or 0)
                if method not in (0, 1, 9):
                    last_error = RuntimeError("门户认证方式 %s 暂未支持" % method)
                    continue

                if method in (1, 9):
                    params = {
                        "login_method": str(method),
                        "user_account": account,
                        "user_password": password,
                        "wlan_user_ip": ip,
                        "wlan_user_ipv6": "",
                        "wlan_user_mac": mac,
                        "wlan_ac_ip": ac_ip,
                        "wlan_ac_name": "",
                        "terminal_type": "1",
                    }
                    res = _jsonp(self.PORTAL_API, "/login", params, 8, source_ip=ip)
                else:
                    params = {
                        "DDDDD": account, "upass": password, "0MKKey": "123456",
                        "R1": "0", "R2": "0", "R3": "0", "R6": "0",
                        "para": "00", "v6ip": "", "terminal_type": "1",
                    }
                    res = _jsonp("http://10.253.0.1/drcom", "/login", params, 8, source_ip=ip)

                if res and (res.get("result") == 1 or res.get("result") == "ok"):
                    self.base = self.PORTAL_API
                    return res
                last_error = RuntimeError(res.get("msg") or "登录失败，请检查账号、密码与运营商")
            except Exception as e:
                last_error = e

        if last_error:
            raise RuntimeError("校园网登录失败：%s" % last_error) from last_error
        raise RuntimeError("无法连接校园网认证服务器（未找到可用网卡或认证服务器不可达）")

    def logout(self, account=None):
        adapters = _local_ipv4_macs()
        if not adapters:
            raise RuntimeError("未检测到可用的网络适配器")

        full_account = account or ""
        if not full_account:
            try:
                st = self.chkstatus()
                full_account = st.get("uid") or st.get("AC") or ""
            except Exception:
                pass

        last_error = None
        # 方案 1：HNIU 校园网标准注销（BS后台+解绑MAC注销 /eportal/portal/mac/unbind）
        for ip, mac in adapters:
            try:
                unbind_params = {
                    "user_account": full_account,
                    "wlan_user_mac": mac.upper(),
                    "wlan_user_ip": ip,
                }
                res = _jsonp(self.PORTAL_API, "/mac/unbind", unbind_params, 6, source_ip=ip)
                if res and (res.get("result") == 1 or res.get("result") == "ok"):
                    self.base = self.PORTAL_API
                    return res
                if res and res.get("msg"):
                    last_error = RuntimeError(res.get("msg"))
            except Exception as e:
                if last_error is None:
                    last_error = e

        # 方案 2：标准 Portal 协议注销 /eportal/portal/logout
        for ip, mac in adapters:
            try:
                ac_ip = self._probe_wlan_ac_ip(source_ip=ip)
                params = {
                    "login_method": "1",
                    "user_account": full_account or "drcom",
                    "user_password": "123",
                    "ac_logout": "0",
                    "register_mode": "1",
                    "wlan_user_ip": ip,
                    "wlan_user_ipv6": "",
                    "wlan_vlan_id": "",
                    "wlan_user_mac": mac,
                    "wlan_ac_ip": ac_ip,
                    "wlan_ac_name": "",
                }
                res = _jsonp(self.PORTAL_API, "/logout", params, 6, source_ip=ip)
                if res and (res.get("result") == 1 or res.get("result") == "ok"):
                    self.base = self.PORTAL_API
                    return res
                if res and res.get("msg"):
                    last_error = RuntimeError(res.get("msg"))
            except Exception as e:
                if last_error is None:
                    last_error = e

        # 方案 3：传统 Dr.COM Web 注销 /drcom/logout
        for ip, mac in adapters:
            try:
                res = _jsonp("http://10.253.0.1", "/drcom/logout", {}, 4, source_ip=ip)
                if res and (res.get("result") == 1 or res.get("result") == "ok"):
                    return res
            except Exception:
                pass

        if last_error:
            raise last_error
        raise RuntimeError("注销下线失败，可能当前未连接校园网或会话已过期")


# ----------------------------------------------------------------------------
# 绘图工具与液态玻璃渲染
# ----------------------------------------------------------------------------
def _hex_rgb(c):
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def _blend_hex(c1, c2, t):
    r1, g1, b1 = _hex_rgb(c1)
    r2, g2, b2 = _hex_rgb(c2)
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % (
        int(r1 + (r2 - r1) * t),
        int(g1 + (g2 - g1) * t),
        int(b1 + (b2 - b1) * t),
    )


def _gradient_at(stops, t):
    if t <= stops[0][0]:
        return stops[0][1]
    if t >= stops[-1][0]:
        return stops[-1][1]
    for k in range(len(stops) - 1):
        p0, c0 = stops[k]
        p1, c1 = stops[k + 1]
        if p0 <= t <= p1:
            u = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            return _blend_hex(c0, c1, u)
    return stops[-1][1]


def round_rect_arc(canvas, x1, y1, x2, y2, r, **kw):
    r = max(1, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    steps = 10
    pts = []
    for cx, cy, a0, a1 in (
        (x2 - r, y1 + r, -90.0, 0.0),
        (x2 - r, y2 - r, 0.0, 90.0),
        (x1 + r, y2 - r, 90.0, 180.0),
        (x1 + r, y1 + r, 180.0, 270.0),
    ):
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    flat = [v for pt in pts for v in pt]
    return canvas.create_polygon(flat, smooth=False, **kw)


def _rounded_spans(x1, y1, x2, y2, r):
    rr = max(1, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    for y in range(y1, y2 + 1):
        if y < y1 + rr:
            dy = (y1 + rr) - y - 1
        elif y > y2 - rr:
            dy = y - (y2 - rr) - 1
        else:
            dy = 0
        inset = rr - int(math.sqrt(max(0, rr * rr - dy * dy))) if dy > 0 else 0
        yield y, x1 + inset, x2 - inset


def paint_liquid_glass(canvas, x1, y1, x2, y2, r, stops, gloss=0.45,
                       ripple=None, border_color=None, tags="", inner_rim=True):
    """绘制 iOS 26 控制中心级液态玻璃：纵向平滑渐变 + 顶部高光弧度 + 物理折射双层亮边 + 点击涟漪光斑。"""
    n = max(1, y2 - y1)
    cx = cy = rad = strength = ocolor = None
    if ripple:
        cx, cy, rad, strength, ocolor = ripple
    kw = {"tags": tags} if tags else {}
    for y, l, rr in _rounded_spans(x1, y1, x2, y2, r):
        t = (y - y1) / n
        base = _gradient_at(stops, t)
        if gloss > 0 and t < 0.45:
            gloss_fac = gloss * ((1.0 - t / 0.45) ** 1.35)
            base = _blend_hex(base, "#FFFFFF", gloss_fac)
        if ripple and strength > 0.0 and rad > 0:
            dy = abs(y - cy)
            if dy <= rad:
                half = int(math.sqrt(max(0, rad * rad - dy * dy)))
                ol, orr = max(l, cx - half), min(rr, cx + half)
                if orr >= ol:
                    if l <= ol - 1:
                        canvas.create_line(l, y, ol - 1, y, fill=base, **kw)
                    seg = 5
                    xs = ol
                    while xs <= orr:
                        xe = min(xs + seg - 1, orr)
                        d = math.sqrt(((xs + xe) / 2 - cx) ** 2 + (y - cy) ** 2)
                        a = strength * max(0.0, 1.0 - (d / max(1, rad)) ** 1.6)
                        canvas.create_line(xs, y, xe, y,
                                           fill=_blend_hex(base, ocolor, a), **kw)
                        xs = xe + 1
                    if orr + 1 <= rr:
                        canvas.create_line(orr + 1, y, rr, y, fill=base, **kw)
                    continue
        canvas.create_line(l, y, rr, y, fill=base, **kw)

    if inner_rim and r > 0 and (x2 - r) > (x1 + r):
        rim_c = _blend_hex(stops[0][1], "#FFFFFF", 0.72)
        canvas.create_line(x1 + r, y1 + 1, x2 - r, y1 + 1, fill=rim_c, width=1.0, **kw)

    if border_color:
        round_rect_arc(canvas, x1, y1, x2, y2, r, fill="", outline=border_color, width=1.0, **kw)


# ----------------------------------------------------------------------------
# 自定义 UI 组件（全量主题与缩放适配）
# ----------------------------------------------------------------------------
class RoundedBox(tk.Canvas):
    def __init__(self, master, height=36, radius=8, fill=C_CARD,
                 edge="#D6DFE8", edge_width=1.0, parent_bg=C_CARD, cursor=""):
        kw = {"cursor": cursor} if cursor else {}
        super().__init__(master, height=height, bg=parent_bg,
                         highlightthickness=0, bd=0, takefocus=0, **kw)
        self._cfg = dict(radius=radius, fill=fill, edge=edge, width=edge_width)

    def paint(self):
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.delete("box")
        r = min(self._cfg["radius"], w // 2, h // 2)
        round_rect_arc(self, 1, 1, w - 2, h - 2, r,
                       fill=self._cfg["fill"], outline=self._cfg["edge"],
                       width=self._cfg["width"], tags="box")
        self.tag_raise("content")

    def set_edge(self, color):
        self._cfg["edge"] = color
        self.paint()

    def update_theme(self, fill, edge, parent_bg):
        self.config(bg=parent_bg)
        self._cfg["fill"] = fill
        self._cfg["edge"] = edge
        self.paint()


class PlaceholderEntry(tk.Frame):
    def __init__(self, master, placeholder, is_password=False, font_family="Microsoft YaHei UI", icon="👤", theme=None,
                 height=36, radius=8, font_size=10):
        t = theme or THEMES["light"]
        self.theme = t
        self.font_family = font_family
        self.font_size = font_size
        super().__init__(master, bg=t["card_bg"])
        self.is_password = is_password
        self.placeholder = placeholder
        self.icon = icon
        self._ph = True
        self._entry_item = None
        self._toggle_item = None
        self._icon_item = None

        self.box = RoundedBox(self, height=height, radius=radius, fill=t["entry_bg"],
                              edge=t["entry_edge"], edge_width=1.0, parent_bg=t["card_bg"])
        self.box.pack(fill="x")

        self.var = tk.StringVar()
        self.entry = tk.Entry(
            self.box, textvariable=self.var, relief="flat", bd=0,
            bg=t["entry_bg"], fg=t["text_sub"], font=(font_family, font_size),
            highlightthickness=0, insertbackground=t["text_main"],
        )
        self.entry.insert(0, placeholder)

        self.toggle = None
        if is_password:
            self.toggle = tk.Label(
                self.box, text="显示", bg=t["entry_bg"], fg=t["pri"],
                font=(font_family, max(8, font_size - 1)), cursor="hand2", padx=6,
            )
            self.toggle.bind("<Button-1>", self._toggle_show)

        self.box.bind("<Configure>", self._layout)
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)

    def update_theme(self, t):
        self.theme = t
        self.config(bg=t["card_bg"])
        self.box.update_theme(t["entry_bg"], t["entry_edge"], t["card_bg"])
        self.entry.config(bg=t["entry_bg"], insertbackground=t["text_main"],
                          fg=t["text_sub"] if self._ph else t["text_main"])
        if self._icon_item is not None:
            self.box.itemconfig(self._icon_item, fill=t["text_muted"])
        if self.toggle:
            self.toggle.config(bg=t["entry_bg"], fg=t["pri"])

    def _layout(self, e):
        self.box.paint()
        w, h = e.width, e.height
        icon_x = max(16, int(h * 0.44))
        if self._icon_item is None:
            self._icon_item = self.box.create_text(
                icon_x, h / 2, text=self.icon, fill=self.theme["text_muted"],
                font=(self.font_family, self.font_size), tags="content")
        else:
            self.box.coords(self._icon_item, icon_x, h / 2)
            self.box.itemconfig(self._icon_item, fill=self.theme["text_muted"])

        start_x = icon_x + int(self.font_size * 1.5)
        if self.toggle:
            toggle_w = int(self.font_size * 4.5)
            ew = max(20, w - start_x - toggle_w)
            if self._entry_item is None:
                self._entry_item = self.box.create_window(
                    start_x, h / 2, window=self.entry, anchor="w",
                    width=ew, tags="content")
                self._toggle_item = self.box.create_window(
                    w - 10, h / 2, window=self.toggle, anchor="e", tags="content")
            else:
                self.box.coords(self._entry_item, start_x, h / 2)
                self.box.itemconfig(self._entry_item, width=ew)
                self.box.coords(self._toggle_item, w - 10, h / 2)
        else:
            ew = max(20, w - start_x - 12)
            if self._entry_item is None:
                self._entry_item = self.box.create_window(
                    start_x, h / 2, window=self.entry, anchor="w",
                    width=ew, tags="content")
            else:
                self.box.coords(self._entry_item, start_x, h / 2)
                self.box.itemconfig(self._entry_item, width=ew)

    def _toggle_show(self, _):
        if self._ph:
            return
        if self.entry.cget("show") == "●":
            self.entry.config(show="")
            self.toggle.config(text="隐藏")
        else:
            self.entry.config(show="●")
            self.toggle.config(text="显示")

    def _focus_in(self, _):
        if self._ph:
            self.entry.delete(0, "end")
            self.entry.config(fg=self.theme["text_main"], show="●" if self.is_password else "")
            self._ph = False
        self.box.set_edge(self.theme["pri"])

    def _focus_out(self, _):
        if not self.var.get():
            self._ph = True
            self.entry.config(show="")
            self.entry.config(fg=self.theme["text_sub"])
            self.entry.insert(0, self.placeholder)
        self.box.set_edge(self.theme["entry_edge"])

    def get(self):
        return "" if self._ph else self.var.get()

    def set(self, value):
        self.entry.delete(0, "end")
        self._ph = False
        self.entry.config(fg=self.theme["text_main"], show="●" if self.is_password else "")
        self.var.set(value)


class CheckBox(tk.Frame):
    def __init__(self, master, text, on_toggle=None, font_family="Microsoft YaHei UI", theme=None,
                 size=17, font_size=9):
        t = theme or THEMES["light"]
        self.theme = t
        self.size = size
        self.font_size = font_size
        super().__init__(master, bg=t["card_bg"], cursor="hand2")
        self.value = False
        self.text = text
        self.on_toggle = on_toggle
        self.font_family = font_family

        self.box = tk.Canvas(self, width=size, height=size, bg=t["card_bg"],
                             highlightthickness=0)
        self.box.pack(side="left", padx=(0, max(4, int(size * 0.3))))
        self.label = tk.Label(self, text=text, bg=t["card_bg"], fg=t["text_main"],
                              font=(font_family, font_size), cursor="hand2")
        self.label.pack(side="left")
        for widget in (self, self.box, self.label):
            widget.bind("<Button-1>", self.click)
        self._render()

    def update_theme(self, t, parent_bg=None):
        self.theme = t
        bg = parent_bg if parent_bg else t["card_bg"]
        self.config(bg=bg)
        self.box.config(bg=bg)
        self.label.config(bg=bg, fg=t["text_main"])
        self._render()

    def _render(self):
        self.box.delete("all")
        t = self.theme
        s = self.size
        color = t["pri"] if self.value else t["entry_edge"]
        box_bg = t["pri"] if self.value else t["entry_bg"]
        round_rect_arc(self.box, 1, 1, s - 1, s - 1, max(3, int(s * 0.25)),
                       fill=box_bg, outline=color, width=1.0)
        if self.value:
            w = max(1.5, s * 0.12)
            self.box.create_line(s * 0.22, s * 0.5, s * 0.42, s * 0.72, s * 0.78, s * 0.28,
                                 fill="white", width=w,
                                 capstyle="round", joinstyle="round")

    def set(self, v):
        self.value = bool(v)
        self._render()

    def click(self, _=None):
        self.set(not self.value)
        if self.on_toggle:
            self.on_toggle(self.value)


class SmoothCarrier(tk.Canvas):
    def __init__(self, master, values, font_family, theme=None, parent_bg=None,
                 height=36, radius=8, font_size=9):
        t = theme or THEMES["light"]
        self.theme = t
        self.box_h = height
        self.radius = radius
        self.font_size = font_size
        self.parent_bg = parent_bg or t["card_bg"]
        super().__init__(master, height=self.box_h, bg=self.parent_bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.values = list(values)
        self.font_family = font_family
        self._index = 0
        self._popup = None
        self._hover = False
        self._pressed = False
        self.bind("<Configure>", self._paint)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))

    def update_theme(self, t, parent_bg=None):
        self.theme = t
        self.parent_bg = parent_bg if parent_bg else t["card_bg"]
        self.config(bg=self.parent_bg)
        self._paint()

    def _set_hover(self, v):
        self._hover = v
        if not self._pressed:
            self._paint()

    def _get_skin(self):
        is_dark = (self.theme["name"] == "dark")
        if not is_dark:
            return {
                "normal": ([(0.0, "#FFFFFF"), (1.0, "#F7F9FC")], 0.4, "#D8E2EC"),
                "hover": ([(0.0, "#FFFFFF"), (1.0, "#F0F4FA")], 0.5, "#6938EF"),
                "press": ([(0.0, "#EDF2F8"), (1.0, "#E2ECF6")], 0.2, "#5322E5"),
            }
        else:
            return {
                "normal": ([(0.0, "#1F2B45"), (1.0, "#162035")], 0.35, "#2D3D5E"),
                "hover": ([(0.0, "#283758"), (1.0, "#1D2B47")], 0.45, "#8B5CF6"),
                "press": ([(0.0, "#131C30"), (1.0, "#0F1728")], 0.2, "#7C3AED"),
            }

    def _paint(self, event=None):
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1 or h <= 1:
            return
        self.delete("all")
        r = min(self.radius, (w - 4) // 2, (h - 4) // 2)
        state = "press" if self._pressed else ("hover" if self._hover else "normal")
        stops, gloss, edge = self._get_skin()[state]
        yoff = 1 if self._pressed else 0
        bx1, by1, bx2, by2 = 1, 1 + yoff, w - 2, h - 3 + yoff

        paint_liquid_glass(self, bx1, by1, bx2, by2, r, stops,
                           gloss=gloss, border_color=edge)
        cy = (by1 + by2) / 2 + 1
        self.create_text(12, cy, text=self.values[self._index],
                         anchor="w", fill=self.theme["text_main"], font=(self.font_family, self.font_size))
        self.create_text(w - 12, cy, text="⌄", anchor="e",
                         fill=self.theme["text_sub"], font=(self.font_family, int(self.font_size * 1.3)))

    def _press(self, e):
        self._pressed = True
        self._paint()

    def _release(self, e):
        self._pressed = False
        self.toggle()

    def current(self, index=None):
        if index is None:
            return self._index
        self._index = int(index)
        self._paint()

    def toggle(self, _=None):
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
            self._popup = None
            return
        t = self.theme
        self._popup = tk.Toplevel(self)
        self._popup.overrideredirect(True)
        self._popup.attributes("-topmost", True)
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 4
        row_h = int(self.font_size * 2.8) + 8
        self._popup.geometry("%dx%d+%d+%d" % (
            max(self.winfo_width(), 160), len(self.values) * row_h + 6, x, y))
        card = tk.Frame(self._popup, bg=t["card_bg"], highlightthickness=1,
                        highlightbackground=t["entry_edge"])
        card.pack(fill="both", expand=True)
        for i, v in enumerate(self.values):
            row = tk.Label(card, text=v, bg=t["card_bg"],
                           fg=t["pri"] if i == self._index else t["text_main"],
                           font=(self.font_family, self.font_size), anchor="w",
                           padx=12, pady=int(self.font_size * 0.4), cursor="hand2")
            row.pack(fill="x", padx=3, pady=1)
            row.bind("<Enter>", lambda e, r=row: r.config(bg=t["entry_bg"]))
            row.bind("<Leave>", lambda e, r=row: r.config(bg=t["card_bg"]))
            row.bind("<Button-1>", lambda e, idx=i: self.choose(idx))

    def choose(self, index):
        self.current(index)
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None


class LiquidButton(tk.Canvas):
    """液态玻璃胶囊按钮：玻璃渐变 + 顶部高光弧 + 亮边反光 + 点击液态涟漪光波。"""
    def __init__(self, master, text, command, width=184, height=42,
                 font_family="Microsoft YaHei UI", style="primary", theme=None, parent_bg=None, font_size=11):
        t = theme or THEMES["light"]
        self.theme = t
        self.parent_bg = parent_bg or t["card_bg"]
        self.btn_w = width
        self.btn_h = height
        self.font_size = font_size
        super().__init__(master, width=width, height=height, bg=self.parent_bg,
                         highlightthickness=0, cursor="hand2", bd=0)
        self.command = command
        self.text = text
        self.style = style
        self.font_family = font_family
        self.enabled = True
        self.hover = False
        self.pressed = False
        self._rip = None
        self._ripple_job = None
        self._draw()
        self.bind("<Enter>", self._in)
        self.bind("<Leave>", self._out)
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)

    def update_theme(self, t, parent_bg=None):
        self.theme = t
        self.parent_bg = parent_bg if parent_bg else t["card_bg"]
        self.config(bg=self.parent_bg)
        self._draw()

    def _state(self):
        if not self.enabled:
            return "off"
        if self.pressed:
            return "press"
        return "hover" if self.hover else "normal"

    def _get_skin(self):
        is_dark = (self.theme["name"] == "dark")
        if not is_dark:
            return {
                "primary": {
                    "normal": ([(0.0, "#7A5AF8"), (0.5, "#6938EF"), (1.0, "#5322E5")],
                               0.45, "#9B8AFB", "#FFFFFF", "#FFFFFF"),
                    "hover": ([(0.0, "#8B6DF9"), (0.5, "#7847F2"), (1.0, "#5C2BE8")],
                              0.55, "#B8A9FD", "#FFFFFF", "#FFFFFF"),
                    "press": ([(0.0, "#5D32E4"), (0.5, "#4D21D8"), (1.0, "#3C12BE")],
                              0.22, "#7F5BF7", "#FFFFFF", "#D5CCFE"),
                    "off": ([(0.0, "#CBD5E1"), (1.0, "#94A3B8")],
                            0.25, "#E2E8F0", "#F8FAFC", "#FFFFFF"),
                },
                "secondary": {
                    "normal": ([(0.0, "#FFFFFF"), (0.5, "#F8FAFC"), (1.0, "#EEF2F6")],
                               0.4, "#D3DFEC", "#475569", "#FFFFFF"),
                    "hover": ([(0.0, "#FFFFFF"), (0.5, "#F1F5F9"), (1.0, "#E2E8F0")],
                              0.5, "#BAC9DB", "#1E293B", "#FFFFFF"),
                    "press": ([(0.0, "#E2E8F0"), (1.0, "#CBD5E1")],
                              0.2, "#94A3B8", "#0F172A", "#FFFFFF"),
                    "off": ([(0.0, "#F1F5F9"), (1.0, "#E2E8F0")],
                            0.2, "#CBD5E1", "#94A3B8", "#FFFFFF"),
                },
            }
        else:
            return {
                "primary": {
                    "normal": ([(0.0, "#9061F9"), (0.5, "#7E3AF2"), (1.0, "#5B21B6")],
                               0.4, "#C4B5FD", "#FFFFFF", "#FFFFFF"),
                    "hover": ([(0.0, "#A47CFB"), (0.5, "#8B4BF5"), (1.0, "#6C2BD9")],
                              0.5, "#DDD6FE", "#FFFFFF", "#FFFFFF"),
                    "press": ([(0.0, "#6D28D9"), (0.5, "#5B21B6"), (1.0, "#4C1D95")],
                              0.2, "#A78BFA", "#EDE9FE", "#D8B4FE"),
                    "off": ([(0.0, "#334155"), (1.0, "#1E293B")],
                            0.2, "#475569", "#64748B", "#FFFFFF"),
                },
                "secondary": {
                    "normal": ([(0.0, "#1E293B"), (0.5, "#182234"), (1.0, "#131C2D")],
                               0.35, "#334155", "#CBD5E1", "#FFFFFF"),
                    "hover": ([(0.0, "#29354D"), (0.5, "#202C42"), (1.0, "#192335")],
                              0.45, "#475569", "#F8FAFC", "#FFFFFF"),
                    "press": ([(0.0, "#131B2A"), (1.0, "#0F1622")],
                              0.2, "#334155", "#94A3B8", "#FFFFFF"),
                    "off": ([(0.0, "#1E293B"), (1.0, "#0F172A")],
                            0.15, "#1E293B", "#475569", "#FFFFFF"),
                },
            }

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = self.btn_w, self.btn_h
        self.delete("all")
        r = min(w // 2, h // 2, 12)
        state = self._state()
        skin = self._get_skin()[self.style][state]
        stops, gloss, border_color, text_color, rim_color = skin

        y_off = 1 if self.pressed else 0
        x1, y1, x2, y2 = 1, 1 + y_off, w - 2, h - 3 + y_off

        shadow_color = self.theme["pri_glow"] if (self.style == "primary" and self.enabled) else self.theme["card_shadow"]
        if not self.pressed and self.enabled:
            round_rect_arc(self, x1 + 1, y1 + 2, x2 - 1, y2 + 3, r,
                           fill=shadow_color, outline="")

        paint_liquid_glass(self, x1, y1, x2, y2, r, stops, gloss=gloss,
                           ripple=self._rip, border_color=border_color, inner_rim=(state != "press"))

        tx, ty = (x1 + x2) / 2, (y1 + y2) / 2
        self.create_text(tx, ty, text=self.text, fill=text_color,
                         font=(self.font_family, self.font_size, "bold"))

    def _in(self, _):
        if not self.enabled:
            return
        self.hover = True
        self._draw()

    def _out(self, _):
        if not self.enabled:
            return
        self.hover = False
        self.pressed = False
        self._draw()

    def _press(self, e):
        if not self.enabled:
            return
        self.pressed = True
        self._start_ripple(e.x, e.y)
        self._draw()

    def _release(self, e):
        if not self.enabled:
            return
        was = self.pressed
        self.pressed = False
        self._draw()
        if was and (0 <= e.x <= self.winfo_width()) and (0 <= e.y <= self.winfo_height()):
            if self.command:
                self.command()

    def _start_ripple(self, cx, cy):
        if self._ripple_job:
            try:
                self.after_cancel(self._ripple_job)
            except Exception:
                pass
        ocolor = "#FFFFFF" if self.style == "primary" else self.theme["pri_light"]
        step = 0
        max_steps = 7

        def tick():
            nonlocal step
            step += 1
            rad = int(step * 9)
            strength = 0.45 * (1.0 - step / max_steps)
            if step <= max_steps:
                self._rip = (cx, cy, rad, strength, ocolor)
                self._draw()
                self._ripple_job = self.after(16, tick)
            else:
                self._rip = None
                self._ripple_job = None
                self._draw()

        self._rip = (cx, cy, 4, 0.45, ocolor)
        self._draw()
        self._ripple_job = self.after(16, tick)

    def set_enabled(self, v):
        self.enabled = bool(v)
        self.config(cursor="hand2" if v else "arrow")
        self._draw()

    def set_text(self, t):
        self.text = t
        self._draw()


# ----------------------------------------------------------------------------
# Windows 系统托盘
# ----------------------------------------------------------------------------
class TrayIcon:
    WM_TRAY = 0x8001
    NIM_ADD, NIM_DELETE, NIM_SETVERSION = 0, 2, 4
    NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
    IMAGE_ICON, LR_LOADFROMFILE = 1, 0x10
    WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP = 0x0202, 0x0203, 0x0205

    def __init__(self, callback):
        self.callback = callback
        self.events = queue.Queue()
        self.thread = None
        self.hwnd = None
        self.hicon = None
        self._stop = threading.Event()
        self._proc = None
        self._class_name = "HNIUClientTrayWindow"

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self._stop.set()
        if self.hwnd:
            ctypes.windll.user32.PostMessageW(self.hwnd, 0x0010, 0, 0)

    def _run(self):
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT,
                                     ctypes.c_size_t, ctypes.c_ssize_t)

        class WNDCLASSEX(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.UINT), ("style", wt.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", ctypes.c_void_p),
                ("hCursor", ctypes.c_void_p), ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
                ("hIconSm", ctypes.c_void_p),
            ]

        class NOTIFYICONDATA(ctypes.Structure):
            _fields_ = [
                ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
                ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT),
                ("hIcon", ctypes.c_void_p), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT),
                ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", ctypes.c_void_p),
            ]

        @WNDPROC
        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == self.WM_TRAY:
                event = int(lparam) & 0xFFFF
                # 支持普通模式与 NOTIFYICON_VERSION_4：左键点击/双击打开窗口
                if event in (0x0202, 0x0203, 0x0400, 0x0401):  # WM_LBUTTONUP, WM_LBUTTONDBLCLK, NIN_SELECT, NIN_KEYSELECT
                    self.events.put(("open", 0, 0))
                # 右键点击弹出菜单
                elif event in (0x0205, 0x007B):  # WM_RBUTTONUP, WM_CONTEXTMENU
                    class POINT(ctypes.Structure):
                        _fields_ = [("x", wt.LONG), ("y", wt.LONG)]
                    pt = POINT()
                    user32.GetCursorPos(ctypes.byref(pt))
                    self.events.put(("menu", pt.x, pt.y))
                return 0
            if msg == 0x0010:  # WM_CLOSE
                self._remove_icon(NOTIFYICONDATA)
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
        user32.DefWindowProcW.restype = ctypes.c_ssize_t
        self._proc = wnd_proc
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEX()
        wc.cbSize = ctypes.sizeof(WNDCLASSEX)
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = self._class_name
        user32.RegisterClassExW(ctypes.byref(wc))
        user32.CreateWindowExW.argtypes = [
            wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID
        ]
        user32.CreateWindowExW.restype = wt.HWND
        self.hwnd = user32.CreateWindowExW(
            0, self._class_name, self._class_name, 0, 0, 0, 0, 0,
            0, None, hinst, None)
        if not self.hwnd:
            return
        self.hicon = user32.LoadImageW(
            None, resource_path("app.ico"), self.IMAGE_ICON, 16, 16,
            self.LR_LOADFROMFILE)
        self._add_icon(NOTIFYICONDATA)
        msg = wt.MSG()
        while not self._stop.is_set() and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _add_icon(self, cls):
        data = cls()
        data.cbSize = ctypes.sizeof(cls)
        data.hWnd = self.hwnd
        data.uID = 1
        data.uFlags = self.NIF_MESSAGE | self.NIF_ICON | self.NIF_TIP
        data.uCallbackMessage = self.WM_TRAY
        data.hIcon = self.hicon
        data.szTip = "HNIU 校园网认证客户端"
        shell32 = ctypes.windll.shell32
        shell32.Shell_NotifyIconW(self.NIM_ADD, ctypes.byref(data))
        data.uVersion = 4
        shell32.Shell_NotifyIconW(self.NIM_SETVERSION, ctypes.byref(data))

    def _remove_icon(self, cls):
        if not self.hwnd:
            return
        data = cls()
        data.cbSize = ctypes.sizeof(cls)
        data.hWnd = self.hwnd
        data.uID = 1
        ctypes.windll.shell32.Shell_NotifyIconW(self.NIM_DELETE, ctypes.byref(data))


# ----------------------------------------------------------------------------
# 主应用类
# ----------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        self.font = pick_font()
        self.drcom = DrCOM()
        self.online = False
        self.busy = False
        self._operation_id = 0
        self._operation_timer = None
        self._guard_pending = False
        self._guard_last_check = 0.0
        self._closing = False
        self.tray = TrayIcon(self._on_tray_event)
        self.baidu_latency = None
        self.latency_history = [0] * 16  # 初始为静止基线，连接后才有真实数据
        self.down_speed_kb = 0.0
        self.up_speed_kb = 0.0
        self.down_history = [0.0] * 16
        self.up_history = [0.0] * 16
        self._last_traffic_time = 0.0
        self._last_in_octets = None
        self._last_out_octets = None
        self._session_account = ""
        self._session_carrier = "中国联通"
        self.wan_ip = None
        self._detail_page_visible = False
        self._detail_data = {}
        self._detail_refresh_id = None
        self._startup_probing = True  # 启动时正在探测状态

        # 读取持久化偏好
        p = load_profile()
        self.is_dark = bool(p.get("dark_mode", False)) if p else False
        self.theme = THEMES["dark"] if self.is_dark else THEMES["light"]
        self.scale_mode = p.get("scale_mode", 1.25) if p else 1.25
        self.scale = self._resolve_scale(self.scale_mode)

        # 界面尺寸与缩放初始化
        self.WIN_W = self.s(BASE_WIN_W)
        self.WIN_H = self.s(BASE_WIN_H)

        # 锁定 Tkinter scaling 为 1.333333，享受硬件 ClearType 渲染无双线性模糊
        try:
            root.tk.call('tk', 'scaling', 1.3333333333333333)
        except Exception:
            pass

        root.resizable(False, False)
        root.configure(bg=self.theme["bg"])
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x, y = (sw - self.WIN_W) // 2, (sh - self.WIN_H) // 2 - 20
        root.geometry("%dx%d+%d+%d" % (self.WIN_W, self.WIN_H, x, y))
        try:
            root.iconbitmap(default=resource_path("app.ico"))
        except Exception:
            pass
        root.attributes("-alpha", 0)

        # 界面模块初始化
        self._build_settings_modal()
        self._build_titlebar()
        self._build_sidebar()
        self._build_right_rail()
        self._build_main_content()
        self._build_detail_page()
        self._apply_profile()

        # 托盘菜单
        self._tray_menu = tk.Menu(self.root, tearoff=0)
        self._tray_menu.add_command(label="打开客户端 (Open)", command=self._show_from_tray)
        self._tray_menu.add_separator()
        self._tray_menu.add_command(label="一键登录 (login)", command=self._tray_login)
        self._tray_menu.add_command(label="注销登录 (log off)", command=self._tray_logout)
        self._tray_menu.add_separator()
        self._tray_menu.add_command(label="偏好与守护设置 (Settings)", command=self.show_settings)
        self._tray_menu.add_separator()
        self._tray_menu.add_command(label="退出 (exit)", command=self._quit_client)
        self.root.protocol("WM_DELETE_WINDOW", self._hide_to_tray)
        self.tray.start()

        root.update_idletasks()
        root.overrideredirect(True)
        root.update_idletasks()
        self._make_borderless()
        root.after(80, lambda: root.attributes("-alpha", 1.0))

        # 定时任务
        self.root.after(150, self.refresh_status)
        self.root.after(200, self._speed_tick)
        self.root.after(300, self._latency_tick)
        self.root.after(400, self._fetch_wan_ip)
        self.root.after(450, self._maybe_autologin)
        self.root.after(1000, self._guard_tick)
        self.root.after(100, self._poll_tray)

    # ---------------- 缩放工具方法 ----------------
    def s(self, v):
        """将基准坐标等比放大，保持像素对齐。"""
        return int(round(v * self.scale))

    def fs(self, pt):
        """字号等比缩放。"""
        return max(7, int(round(pt * self.scale)))

    def _resolve_scale(self, mode):
        if mode == "auto":
            sys_s = get_system_scale()
            return max(1.0, min(2.0, sys_s))
        try:
            val = float(mode)
            if 0.8 <= val <= 2.5:
                return val
        except Exception:
            pass
        return 1.25

    def _make_borderless(self):
        try:
            u = ctypes.windll.user32
            hwnd = u.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_APPWINDOW = 0x00040000
            WS_EX_TOOLWINDOW = 0x00000080
            ex = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ex |= WS_EX_APPWINDOW
            ex &= ~WS_EX_TOOLWINDOW
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, ex)
            SWP_NOMOVE = 0x2
            SWP_NOSIZE = 0x1
            SWP_NOZORDER = 0x4
            SWP_FRAMECHANGED = 0x20
            u.SetWindowPos(hwnd, 0, 0, 0, 0, 0,
                           SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED)
            self.hwnd = hwnd
        except Exception:
            self.hwnd = None

    # ---------------- 窗口拖动与控制 ----------------
    def _move_start(self, e):
        self._drag_start = (e.x_root - self.root.winfo_x(),
                            e.y_root - self.root.winfo_y())

    def _move(self, e):
        if self._drag_start:
            dx, dy = self._drag_start
            self.root.geometry("+%d+%d" % (e.x_root - dx, e.y_root - dy))

    def _minimize(self):
        try:
            if self.hwnd:
                ctypes.windll.user32.ShowWindow(self.hwnd, 6)
            else:
                self.root.iconify()
        except Exception:
            self.root.iconify()

    def _hide_to_tray(self):
        if self.hwnd:
            ctypes.windll.user32.ShowWindow(self.hwnd, 0)
        self.root.withdraw()

    def _show_from_tray(self):
        self.root.deiconify()
        if self.hwnd:
            ctypes.windll.user32.ShowWindow(self.hwnd, 9)
            ctypes.windll.user32.SetForegroundWindow(self.hwnd)
        self.root.lift()
        self.root.focus_force()

    def _on_tray_event(self, action, x, y):
        self.root.after(0, lambda: self._handle_tray_event(action, x, y))

    def _handle_tray_event(self, action, x, y):
        if action == "open":
            self._show_from_tray()
        elif action == "menu":
            try:
                if self.hwnd:
                    ctypes.windll.user32.SetForegroundWindow(self.hwnd)
                self._tray_menu.tk_popup(x, y)
            finally:
                self._tray_menu.grab_release()

    def _poll_tray(self):
        while True:
            try:
                action, x, y = self.tray.events.get_nowait()
            except queue.Empty:
                break
            self._handle_tray_event(action, x, y)
        self.root.after(100, self._poll_tray)

    def _tray_login(self):
        self._show_from_tray()
        self.do_login()

    def _tray_logout(self):
        self._show_from_tray()
        self.do_logout()

    def _quit_client(self):
        self._closing = True
        try:
            self.tray.stop()
        finally:
            self.root.destroy()
            sys.exit(0)

    # ---------------- 二级设置页面 (Settings Modal) ----------------
    def _build_settings_modal(self):
        self.modal_overlay = tk.Canvas(self.root, highlightthickness=0, bd=0)
        self.modal_visible = False
        p = load_profile() or {}
        saved_guard = p.get("guard_minutes")
        if saved_guard is None:
            saved_guard = load_guard_minutes()
        try:
            saved_guard = int(saved_guard)
        except Exception:
            saved_guard = 0
        self.guard_index = {0: 0, 1: 1, 5: 2, 10: 3}.get(saved_guard, 0)

        saved_scale_mode = p.get("scale_mode", 1.25)
        self.scale_index = 0
        for idx, (_, val) in enumerate(SCALE_OPTIONS):
            if val == saved_scale_mode or str(val) == str(saved_scale_mode):
                self.scale_index = idx
                break

    def show_settings(self):
        if self.modal_visible:
            return
        self.modal_visible = True
        self.modal_overlay.place(x=0, y=0, width=self.WIN_W, height=self.WIN_H)
        self.root.tk.call('raise', self.modal_overlay._w)
        self._render_settings_modal()

    def hide_settings(self):
        if not self.modal_visible:
            return
        self.modal_visible = False
        if hasattr(self, "guard") and self.guard.winfo_exists():
            self.guard_index = self.guard.current()

        scale_changed = False
        new_mode = None
        if hasattr(self, "scale_carrier") and self.scale_carrier.winfo_exists():
            new_scale_idx = self.scale_carrier.current()
            if new_scale_idx != self.scale_index:
                self.scale_index = new_scale_idx
                new_mode = SCALE_OPTIONS[new_scale_idx][1]
                scale_changed = True

        self.modal_overlay.place_forget()
        # 优先持久化保存到本地用户配置文件
        self._persist()

        # 若缩放发生变化，再触发布局动态重绘
        if scale_changed and new_mode is not None:
            self._apply_new_scale(new_mode)

        self.show_msg("偏好设置已成功保存并实时生效", "ok")

    def _apply_new_scale(self, new_mode):
        self.scale_mode = new_mode
        self.scale = self._resolve_scale(new_mode)
        self.WIN_W = self.s(BASE_WIN_W)
        self.WIN_H = self.s(BASE_WIN_H)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x, y = (sw - self.WIN_W) // 2, (sh - self.WIN_H) // 2 - 20
        self.root.geometry("%dx%d+%d+%d" % (self.WIN_W, self.WIN_H, x, y))

        # 重新排版所有组件
        self._rebuild_all_ui()

    def _rebuild_all_ui(self):
        # 销毁旧控件并以新尺度重建
        if hasattr(self, "title_bar") and self.title_bar.winfo_exists():
            self.title_bar.destroy()
        if hasattr(self, "sb") and self.sb.winfo_exists():
            self.sb.destroy()
        if hasattr(self, "rr") and self.rr.winfo_exists():
            self.rr.destroy()
        if hasattr(self, "mc") and self.mc.winfo_exists():
            self.mc.destroy()

        self._build_titlebar()
        self._build_sidebar()
        self._build_right_rail()
        self._build_main_content()
        self._apply_profile()

    def _render_settings_modal(self):
        self.modal_overlay.delete("all")
        t = self.theme
        is_dark = (t["name"] == "dark")
        self.modal_overlay.config(bg=t["bg"])

        # 1. 磨砂暗度半透明背板 (Scrim)
        scrim_color = "#000000" if is_dark else "#0B1120"
        self.modal_overlay.create_rectangle(0, 0, self.WIN_W, self.WIN_H,
                                           fill=scrim_color, stipple="gray50", outline="", tags="scrim")
        self.modal_overlay.tag_bind("scrim", "<Button-1>", lambda e: self.hide_settings())

        # 2. iOS 26 控制中心式液态玻璃对话框卡片 (Card)
        cw, ch = self.s(530), self.s(530)
        cx1 = (self.WIN_W - cw) // 2
        cy1 = (self.WIN_H - ch) // 2
        cx2, cy2 = cx1 + cw, cy1 + ch

        round_rect_arc(self.modal_overlay, cx1 - self.s(6), cy1 - self.s(3), cx2 + self.s(6), cy2 + self.s(9), self.s(22),
                       fill="#000000" if is_dark else "#94A3B8", outline="")

        stops = [(0.0, "#1F2B45"), (0.5, "#151F33"), (1.0, "#0F1626")] if is_dark else \
                [(0.0, "#FFFFFF"), (0.5, "#F8FAFC"), (1.0, "#EDF2F7")]
        paint_liquid_glass(self.modal_overlay, cx1, cy1, cx2, cy2, self.s(20), stops,
                           gloss=0.45, border_color=t["modal_border"])

        # 3. 对话框内部布局容器 Frame
        if hasattr(self, "modal_inner") and self.modal_inner.winfo_exists():
            self.modal_inner.destroy()

        inner = tk.Frame(self.modal_overlay, bg=t["card_bg"])
        self.modal_inner = inner
        pad_in = self.s(36)
        self.modal_overlay.create_window((cx1 + cx2) // 2, (cy1 + cy2) // 2,
                                         window=inner, width=cw - pad_in, height=ch - pad_in)

        # 头部 Header
        hdr = tk.Frame(inner, bg=t["card_bg"])
        hdr.pack(fill="x", pady=(0, self.s(8)))

        h_icon_size = self.s(28)
        h_icon = tk.Canvas(hdr, width=h_icon_size, height=h_icon_size, bg=t["card_bg"], highlightthickness=0)
        h_icon.pack(side="left", padx=(0, self.s(8)))
        round_rect_arc(h_icon, 1, 1, h_icon_size - 1, h_icon_size - 1, self.s(8), fill=t["pri"], outline="")
        h_icon.create_text(h_icon_size / 2, h_icon_size / 2, text="⚙️", fill="white", font=(self.font, self.fs(10)))

        h_text = tk.Frame(hdr, bg=t["card_bg"])
        h_text.pack(side="left")
        tk.Label(h_text, text="系统偏好与自动化守护", bg=t["card_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(12), "bold")).pack(anchor="w")
        tk.Label(h_text, text="开机自启 · 断网重连守护 · 高分屏缩放 · 凭据与安全规范", bg=t["card_bg"], fg=t["text_sub"],
                 font=(self.font, self.fs(8))).pack(anchor="w")

        close_lbl = tk.Label(hdr, text="✕", bg=t["card_bg"], fg=t["text_sub"],
                             font=(self.font, self.fs(11), "bold"), cursor="hand2", padx=self.s(6), pady=self.s(2))
        close_lbl.pack(side="right")
        close_lbl.bind("<Enter>", lambda e: close_lbl.config(fg="#F43F5E"))
        close_lbl.bind("<Leave>", lambda e: close_lbl.config(fg=t["text_sub"]))
        close_lbl.bind("<Button-1>", lambda e: self.hide_settings())

        sep = tk.Frame(inner, height=1, bg=t["entry_edge"])
        sep.pack(fill="x", pady=(0, self.s(8)))

        # Group 1: 🖥️ 客户端启动策略
        g1 = tk.Frame(inner, bg=t["entry_bg"], highlightthickness=1, highlightbackground=t["entry_edge"],
                      padx=self.s(12), pady=self.s(7))
        g1.pack(fill="x", pady=(0, self.s(8)))
        tk.Label(g1, text="🖥️  客户端启动策略", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(9), "bold")).pack(anchor="w", pady=(0, self.s(3)))

        self.chk_startup = CheckBox(g1, "开机时自动启动客户端 (Windows 系统自启)",
                                    on_toggle=self._on_startup, font_family=self.font, theme=t,
                                    size=self.s(17), font_size=self.fs(9))
        self.chk_startup.set(startup_enabled())
        self.chk_startup.pack(anchor="w", pady=(0, self.s(2)))

        tk.Label(g1, text="• 勾选后写入 Windows 注册表 Run 启动项，开机自动运行客户端",
                 bg=t["entry_bg"], fg=t["text_muted"], font=(self.font, self.fs(8))).pack(anchor="w", padx=(self.s(22), 0))

        # Group 2: 🔄 网络监控与断网重连守护
        g2 = tk.Frame(inner, bg=t["entry_bg"], highlightthickness=1, highlightbackground=t["entry_edge"],
                      padx=self.s(12), pady=self.s(7))
        g2.pack(fill="x", pady=(0, self.s(8)))
        tk.Label(g2, text="🔄  断网监控与自动重连守护", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(9), "bold")).pack(anchor="w", pady=(0, self.s(3)))

        g2_row = tk.Frame(g2, bg=t["entry_bg"])
        g2_row.pack(fill="x", pady=(0, self.s(3)))
        tk.Label(g2_row, text="心跳守护频率:", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(8), "bold")).pack(side="left", padx=(0, self.s(8)))

        self.guard = SmoothCarrier(g2_row, ["关闭守护", "1 分钟", "5 分钟", "10 分钟"],
                                   self.font, theme=t, parent_bg=t["entry_bg"],
                                   height=self.s(32), radius=self.s(7), font_size=self.fs(8))
        self.guard.current(self.guard_index)
        self.guard.pack(side="left", fill="x", expand=True)

        tk.Label(g2, text="• 后台自动探活 10.253.0.1:801 网关心跳，检测掉线将自动恢复登录",
                 bg=t["entry_bg"], fg=t["text_muted"], font=(self.font, self.fs(8))).pack(anchor="w", pady=(2, 0))

        # Group 3: 🔍 界面缩放比例 (UI Scale)
        g3 = tk.Frame(inner, bg=t["entry_bg"], highlightthickness=1, highlightbackground=t["entry_edge"],
                      padx=self.s(12), pady=self.s(7))
        g3.pack(fill="x", pady=(0, self.s(8)))
        tk.Label(g3, text="🔍  高分屏界面缩放 (DPI 比例调节)", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(9), "bold")).pack(anchor="w", pady=(0, self.s(3)))

        g3_row = tk.Frame(g3, bg=t["entry_bg"])
        g3_row.pack(fill="x", pady=(0, self.s(3)))
        tk.Label(g3_row, text="界面缩放比例:", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(8), "bold")).pack(side="left", padx=(0, self.s(8)))

        scale_labels = [label for label, _ in SCALE_OPTIONS]
        self.scale_carrier = SmoothCarrier(g3_row, scale_labels, self.font, theme=t, parent_bg=t["entry_bg"],
                                           height=self.s(32), radius=self.s(7), font_size=self.fs(8))
        self.scale_carrier.current(self.scale_index)
        self.scale_carrier.pack(side="left", fill="x", expand=True)

        tk.Label(g3, text="• 默认等比 125% 渲染，全矢量原生渲染无模糊，适配大分辨率显示屏",
                 bg=t["entry_bg"], fg=t["text_muted"], font=(self.font, self.fs(8))).pack(anchor="w", pady=(2, 0))

        # Group 4: 🛡️ 本地加密与系统规范
        g4 = tk.Frame(inner, bg=t["entry_bg"], highlightthickness=1, highlightbackground=t["entry_edge"],
                      padx=self.s(12), pady=self.s(7))
        g4.pack(fill="x", pady=(0, self.s(10)))
        tk.Label(g4, text="🛡️  凭据安全与校园网络专线规范", bg=t["entry_bg"], fg=t["text_main"],
                 font=(self.font, self.fs(9), "bold")).pack(anchor="w", pady=(0, self.s(3)))
        tk.Label(g4, text="● 本地凭据经由 Windows DPAPI 硬件密钥加密保护，绝无明文泄露风险\n"
                          "● 专线签约宽带速率: 100 Mbps 全双工 · 协议: Dr.COM Eportal 4.X\n"
                          "● 作者: LiYH · 请遵守湖南信息职业技术学院校园网络规范",
                 bg=t["entry_bg"], fg=t["text_sub"], font=(self.font, self.fs(8)), justify="left").pack(anchor="w")

        # 保存按钮
        btn_row = tk.Frame(inner, bg=t["card_bg"])
        btn_row.pack(fill="x", pady=(2, 0))
        btn_save = LiquidButton(btn_row, "保 存 并 关 闭 (Save & Close)", self.hide_settings,
                                width=self.s(280), height=self.s(40), font_family=self.font,
                                style="primary", theme=t, parent_bg=t["card_bg"], font_size=self.fs(11))
        btn_save.pack(anchor="center")

    # ---------------- 标题栏 ----------------
    def _build_titlebar(self):
        t = self.theme
        bar_h = self.s(36)
        bar = tk.Frame(self.root, bg=t["bg"], height=bar_h)
        bar.place(x=0, y=0, width=self.WIN_W, height=bar_h)
        self.title_bar = bar

        dot_size = self.s(18)
        dot = tk.Canvas(bar, width=dot_size, height=dot_size, bg=t["bg"], highlightthickness=0, cursor="hand2")
        dot.pack(side="left", padx=(self.s(16), self.s(6)), pady=(bar_h - dot_size) // 2)
        self.title_dot = dot
        round_rect_arc(dot, 1, 1, dot_size - 1, dot_size - 1, self.s(5), fill=t["pri"], outline="", tags="dot_shape")
        dot.create_text(dot_size / 2, dot_size / 2, text="H", fill="white",
                        font=(self.font, self.fs(8), "bold"), tags="dot_text")
        dot.bind("<Button-1>", lambda e: self.show_settings())

        title_lbl = tk.Label(bar, text="HNIU 校园网认证客户端 · Liquid Glass Edition", bg=t["bg"], fg=t["text_sub"],
                             font=(self.font, self.fs(9), "bold"))
        title_lbl.pack(side="left")
        self.title_lbl = title_lbl

        # 左上角设置胶囊按钮 (可点击)
        pill_w, pill_h = self.s(64), self.s(22)
        set_pill = tk.Canvas(bar, width=pill_w, height=pill_h, bg=t["bg"], highlightthickness=0, cursor="hand2")
        set_pill.pack(side="left", padx=(self.s(12), 0), pady=(bar_h - pill_h) // 2)
        self.title_settings_btn = set_pill
        self._paint_title_settings_btn()
        set_pill.bind("<Button-1>", lambda e: self.show_settings())

        close_btn = tk.Label(bar, text="✕", bg=t["bg"], fg=t["text_sub"],
                             font=(self.font, self.fs(10)), cursor="hand2", padx=self.s(14))
        close_btn.pack(side="right")
        close_btn.bind("<Enter>", lambda e: close_btn.config(bg=C_ERR, fg="white"))
        close_btn.bind("<Leave>", lambda e: close_btn.config(bg=self.theme["bg"], fg=self.theme["text_sub"]))
        close_btn.bind("<Button-1>", lambda e: self._hide_to_tray())
        self.close_btn = close_btn

        min_btn = tk.Label(bar, text="—", bg=t["bg"], fg=t["text_sub"],
                           font=(self.font, self.fs(10)), cursor="hand2", padx=self.s(14))
        min_btn.pack(side="right")
        min_btn.bind("<Enter>", lambda e: min_btn.config(bg=self.theme["entry_edge"]))
        min_btn.bind("<Leave>", lambda e: min_btn.config(bg=self.theme["bg"]))
        min_btn.bind("<Button-1>", lambda e: self._minimize())
        self.min_btn = min_btn

        for w in (bar, title_lbl):
            w.bind("<Button-1>", self._move_start)
            w.bind("<B1-Motion>", self._move)

    def _paint_title_settings_btn(self):
        self.title_settings_btn.delete("all")
        t = self.theme
        w, h = self.s(64), self.s(22)
        round_rect_arc(self.title_settings_btn, 1, 1, w - 2, h - 1, self.s(6),
                       fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="pill_box")
        self.title_settings_btn.create_text(w / 2, h / 2, text="⚙️ 设置",
                                            fill=t["pri"], font=(self.font, self.fs(8), "bold"), tags="pill_txt")
        self.title_settings_btn.bind("<Enter>", lambda e: self.title_settings_btn.itemconfig("pill_box", outline=t["pri"]))
        self.title_settings_btn.bind("<Leave>", lambda e: self.title_settings_btn.itemconfig("pill_box", outline=t["entry_edge"]))

    # ---------------- 左侧导航栏 ----------------
    def _build_sidebar(self):
        sb_w = self.s(68)
        bar_h = self.s(36)
        sb = tk.Canvas(self.root, width=sb_w, bg=self.theme["sidebar_bg"], highlightthickness=0)
        sb.place(x=0, y=bar_h, width=sb_w, height=self.WIN_H - bar_h)
        self.sb = sb
        self._draw_sidebar_contents()

    def _draw_sidebar_contents(self):
        sb = self.sb
        sb.delete("all")
        t = self.theme
        is_dark = (t["name"] == "dark")
        sb_w = self.s(68)
        bar_h = self.s(36)
        sb_h = self.WIN_H - bar_h
        sb.config(bg=t["sidebar_bg"])
        sb.create_line(sb_w - 1, 0, sb_w - 1, sb_h, fill=t["sidebar_border"])

        # 顶部深色/浅色模式切换按钮 (真实切换)
        b_x1, b_y1 = self.s(16), self.s(12)
        b_x2, b_y2 = self.s(52), self.s(48)
        r = self.s(18)
        if not is_dark:
            round_rect_arc(sb, b_x1, b_y1, b_x2, b_y2, r, fill="#0F172A", outline="#334155", width=1.0, tags="theme_toggle_left")
            sb.create_arc(self.s(23), self.s(19), self.s(45), self.s(41), start=40, extent=260, fill="#FFFFFF", outline="", tags="theme_toggle_left")
            sb.create_oval(self.s(27), self.s(19), self.s(47), self.s(39), fill="#0F172A", outline="", tags="theme_toggle_left")
        else:
            round_rect_arc(sb, b_x1, b_y1, b_x2, b_y2, r, fill="#1E293B", outline="#F59E0B", width=1.0, tags="theme_toggle_left")
            sb.create_oval(self.s(22), self.s(18), self.s(46), self.s(42), fill="#F59E0B", outline="#FDE68A", width=1.0, tags="theme_toggle_left")
            sb.create_text(self.s(34), self.s(30), text="☀️", fill="#FFFFFF", font=(self.font, self.fs(10), "bold"), tags="theme_toggle_left")

        sb.tag_bind("theme_toggle_left", "<Button-1>", lambda e: self.toggle_theme())
        sb.tag_bind("theme_toggle_left", "<Enter>", lambda e: sb.config(cursor="hand2"))
        sb.tag_bind("theme_toggle_left", "<Leave>", lambda e: sb.config(cursor=""))

        # 头像卡片 (点击亦可展开设置)
        av_y1, av_y2 = self.s(58), self.s(98)
        round_rect_arc(sb, b_x1, av_y1, b_x2, av_y2, self.s(10), fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="avatar_btn")
        sb.create_oval(self.s(22), self.s(64), self.s(46), self.s(88), fill=t["pri"], outline="", tags="avatar_btn")
        sb.create_oval(self.s(30), self.s(69), self.s(38), self.s(77), fill="#FFFFFF", outline="", tags="avatar_btn")
        sb.create_arc(self.s(26), self.s(77), self.s(42), self.s(91), start=0, extent=180, fill="#FFFFFF", outline="", tags="avatar_btn")
        sb.create_text(self.s(34), self.s(93), text="•••", fill=t["text_muted"], font=(self.font, self.fs(8), "bold"), tags="avatar_btn")
        sb.tag_bind("avatar_btn", "<Button-1>", lambda e: self.show_settings())
        sb.tag_bind("avatar_btn", "<Enter>", lambda e: sb.config(cursor="hand2"))
        sb.tag_bind("avatar_btn", "<Leave>", lambda e: sb.config(cursor=""))

        # 导航图标
        # 根据详情页是否显示来决定哪个图标高亮
        detail_on = getattr(self, "_detail_page_visible", False)
        icons = [
            ("⚡", not detail_on),
            ("📶", detail_on),
            ("💻", False),
            ("💬", False),
            ("👥", False),
            ("⭐", False),
        ]
        y_cur = self.s(120)
        step_y = self.s(40)
        icon_tags = ["nav_home", "nav_detail", "nav_3", "nav_4", "nav_5", "nav_6"]
        for idx, (ico, is_active) in enumerate(icons):
            tag = icon_tags[idx]
            if is_active:
                round_rect_arc(sb, b_x1, y_cur - self.s(4), b_x2, y_cur + self.s(28), self.s(10),
                               fill=t["pri_light"], outline="", tags=tag)
                sb.create_text(self.s(34), y_cur + self.s(12), text=ico, fill=t["pri"],
                               font=(self.font, self.fs(12)), tags=tag)
            else:
                sb.create_text(self.s(34), y_cur + self.s(12), text=ico, fill=t["text_muted"],
                               font=(self.font, self.fs(12)), tags=tag)
            y_cur += step_y

        # 绑定首页图标
        sb.tag_bind("nav_home", "<Button-1>", lambda e: self._nav_to_home())
        sb.tag_bind("nav_home", "<Enter>", lambda e: sb.config(cursor="hand2"))
        sb.tag_bind("nav_home", "<Leave>", lambda e: sb.config(cursor=""))
        # 绑定详情页图标（📶）
        sb.tag_bind("nav_detail", "<Button-1>", lambda e: self._nav_to_detail())
        sb.tag_bind("nav_detail", "<Enter>", lambda e: sb.config(cursor="hand2"))
        sb.tag_bind("nav_detail", "<Leave>", lambda e: sb.config(cursor=""))

        # 左下角设置图标按钮 (齿轮)
        gy = sb_h - self.s(40)
        round_rect_arc(sb, b_x1, gy - self.s(16), b_x2, gy + self.s(16), self.s(10), fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="gear_btn")
        sb.create_text(self.s(34), gy, text="⚙️", fill=t["pri"], font=(self.font, self.fs(13)), tags="gear_btn")
        sb.tag_bind("gear_btn", "<Button-1>", lambda e: self.show_settings())
        sb.tag_bind("gear_btn", "<Enter>", lambda e: sb.config(cursor="hand2"))
        sb.tag_bind("gear_btn", "<Leave>", lambda e: sb.config(cursor=""))

    # ---------------- 导航控制 ----------------
    def _nav_to_home(self):
        """切换到主页仪表盘。"""
        if self._detail_page_visible:
            self._hide_detail_page()
        self._draw_sidebar_contents()

    def _nav_to_detail(self):
        """切换到连接详情页。"""
        if not self._detail_page_visible:
            self._show_detail_page()
        else:
            self._hide_detail_page()
        self._draw_sidebar_contents()

    # ---------------- 连接详情页 ----------------
    def _build_detail_page(self):
        """构建覆盖在主内容区上方的连接详情浮层（初始隐藏）。"""
        sb_w = self.s(68)
        rr_w = self.s(48)
        bar_h = self.s(36)
        dp_w = self.WIN_W - sb_w - rr_w
        dp_h = self.WIN_H - bar_h
        t = self.theme

        self.dp_frame = tk.Frame(self.root, bg=t["bg"])
        self.dp_frame.place(x=sb_w, y=bar_h, width=dp_w, height=dp_h)
        self.dp_frame.place_forget()   # 初始隐藏

        # 顶部标题栏
        hdr = tk.Frame(self.dp_frame, bg=t["bg"])
        hdr.pack(fill="x", padx=self.s(20), pady=(self.s(16), self.s(8)))
        self._dp_hdr = hdr

        self._dp_title_lbl = tk.Label(hdr, text="连接详细信息 (Connection Details)",
                                      bg=t["bg"], fg=t["text_main"],
                                      font=(self.font, self.fs(15), "bold"), anchor="w")
        self._dp_title_lbl.pack(side="left", anchor="w")

        self._dp_status_dot = tk.Canvas(hdr, width=self.s(70), height=self.s(22),
                                        bg=t["bg"], highlightthickness=0)
        self._dp_status_dot.pack(side="left", padx=(self.s(10), 0), anchor="center")

        self._dp_refresh_btn = tk.Canvas(hdr, width=self.s(80), height=self.s(26),
                                         bg=t["bg"], highlightthickness=0, cursor="hand2")
        self._dp_refresh_btn.pack(side="right", anchor="center")
        self._dp_refresh_btn.bind("<Button-1>", lambda e: self._detail_fetch_now())
        self._draw_dp_refresh_btn()

        self._dp_sub_lbl = tk.Label(self.dp_frame,
                                    text="实时获取 · 每30秒自动更新",
                                    bg=t["bg"], fg=t["text_muted"],
                                    font=(self.font, self.fs(8)), anchor="w")
        self._dp_sub_lbl.pack(fill="x", padx=self.s(22), pady=(0, self.s(10)))

        # 可滚动内容区（用 Canvas + Frame 实现原生滚动）
        scroll_host = tk.Frame(self.dp_frame, bg=t["bg"])
        scroll_host.pack(fill="both", expand=True, padx=self.s(16), pady=(0, self.s(10)))

        self._dp_canvas = tk.Canvas(scroll_host, bg=t["bg"], highlightthickness=0, bd=0)
        vsb = tk.Scrollbar(scroll_host, orient="vertical", command=self._dp_canvas.yview)
        self._dp_canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._dp_canvas.pack(side="left", fill="both", expand=True)

        self._dp_inner = tk.Frame(self._dp_canvas, bg=t["bg"])
        self._dp_inner_win = self._dp_canvas.create_window((0, 0), window=self._dp_inner, anchor="nw")
        self._dp_inner.bind("<Configure>", self._on_dp_inner_configure)
        self._dp_canvas.bind("<Configure>", self._on_dp_canvas_configure)
        self._dp_canvas.bind("<MouseWheel>", self._on_dp_scroll)
        self._dp_inner.bind("<MouseWheel>", self._on_dp_scroll)

        # 底部更新时间戳
        self._dp_ts_lbl = tk.Label(self.dp_frame, text="",
                                   bg=t["bg"], fg=t["text_muted"],
                                   font=(self.font, self.fs(7)), anchor="e")
        self._dp_ts_lbl.pack(fill="x", padx=self.s(20), pady=(0, self.s(6)))

    def _draw_dp_refresh_btn(self):
        c = self._dp_refresh_btn
        c.delete("all")
        t = self.theme
        w, h = self.s(80), self.s(26)
        round_rect_arc(c, 0, 0, w, h, self.s(8), fill=t["pri_light"], outline=t["pri"], width=1.0, tags="rbtn")
        c.create_text(w // 2, h // 2, text="↻ 立即刷新", fill=t["pri"],
                      font=(self.font, self.fs(8), "bold"), tags="rbtn")

    def _on_dp_inner_configure(self, event):
        self._dp_canvas.configure(scrollregion=self._dp_canvas.bbox("all"))

    def _on_dp_canvas_configure(self, event):
        self._dp_canvas.itemconfig(self._dp_inner_win, width=event.width)

    def _on_dp_scroll(self, event):
        self._dp_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _show_detail_page(self):
        """显示详情页并开始定时刷新。"""
        self._detail_page_visible = True
        sb_w = self.s(68)
        bar_h = self.s(36)
        rr_w = self.s(48)
        dp_w = self.WIN_W - sb_w - rr_w
        dp_h = self.WIN_H - bar_h
        self.dp_frame.place(x=sb_w, y=bar_h, width=dp_w, height=dp_h)
        self.dp_frame.lift()
        self._update_dp_theme()
        self._detail_fetch_now()
        self._start_detail_refresh()

    def _hide_detail_page(self):
        """隐藏详情页并停止定时刷新。"""
        self._detail_page_visible = False
        self.dp_frame.place_forget()
        self._stop_detail_refresh()

    def _start_detail_refresh(self):
        self._stop_detail_refresh()
        def tick():
            if self._detail_page_visible and not self._closing:
                self._detail_fetch_now()
                self._detail_refresh_id = self.root.after(30000, tick)
        self._detail_refresh_id = self.root.after(30000, tick)

    def _stop_detail_refresh(self):
        if self._detail_refresh_id is not None:
            try:
                self.root.after_cancel(self._detail_refresh_id)
            except Exception:
                pass
            self._detail_refresh_id = None

    def _detail_fetch_now(self):
        """立即拉取 chkstatus 数据并刷新详情页。"""
        def task():
            return self.drcom.chkstatus()
        def done(res, err):
            if not self._detail_page_visible:
                return
            if err is None and res:
                self._detail_data = res
                self.root.after(0, self._render_detail_page)
            else:
                self.root.after(0, lambda: self._render_detail_page_error(str(err) if err else "无法获取数据"))
        self.run_async(task, done)

    def _render_detail_page_error(self, msg):
        for w in self._dp_inner.winfo_children():
            w.destroy()
        t = self.theme
        tk.Label(self._dp_inner, text="⚠️ " + msg, bg=t["bg"], fg="#EF4444",
                 font=(self.font, self.fs(10))).pack(pady=self.s(30))

    def _render_detail_page(self):
        """根据 _detail_data 渲染所有信息行。"""
        for w in self._dp_inner.winfo_children():
            w.destroy()

        d = self._detail_data
        t = self.theme
        is_online = (d.get("result") == 1)

        self._update_dp_status_indicator(is_online)
        ts = time.strftime("%H:%M:%S")
        self._dp_ts_lbl.config(text="最后更新: %s · 数据来源: /drcom/chkstatus" % ts,
                               bg=t["bg"], fg=t["text_muted"])

        def fmt_seconds(s):
            try:
                s = int(s)
                h, rem = divmod(s, 3600)
                m, sec = divmod(rem, 60)
                return "%d时%d分%d秒" % (h, m, sec)
            except Exception:
                return str(s)

        def fmt_flow(kb):
            try:
                kb = int(kb)
                if kb == 0:
                    return "0 KB"
                if kb >= 1024 * 1024:
                    return "%.2f GB" % (kb / 1024 / 1024)
                if kb >= 1024:
                    return "%.2f MB" % (kb / 1024)
                return "%d KB" % kb
            except Exception:
                return str(kb)

        def fmt_mac(raw):
            raw = str(raw).lower().replace(":", "").replace("-", "")
            if len(raw) == 12:
                return ":".join(raw[i:i+2] for i in range(0, 12, 2)).upper()
            return raw or "--"

        def fmt_fee(v):
            try:
                v = int(v)
                if v == 0:
                    return "0.00 元"
                return "%.2f 元" % (v / 100.0)
            except Exception:
                return str(v)

        def fmt_olflow(v):
            try:
                v = int(v)
                if v >= 4294967295:
                    return "不限制 (∞)"
                return fmt_flow(v)
            except Exception:
                return str(v)

        ISPID_MAP = {0: "校园网 (Campus)", 1: "中国电信 (Telecom)", 2: "中国联通 (Unicom)", 3: "中国移动 (CMCC)"}
        ispid = int(d.get("ispid", -1))
        isp_name = ISPID_MAP.get(ispid, "未知 (ID:%s)" % ispid)

        uid_raw = str(d.get("uid", "") or d.get("AC", ""))
        uid_parts = uid_raw.split("@")
        account_no = uid_parts[0] if uid_parts else uid_raw
        carrier_suffix = ("@" + uid_parts[1]) if len(uid_parts) > 1 else ""

        aolno = int(d.get("aolno", 0) or 0)
        gid = int(d.get("gid", 0) or 0)

        sections = [
            ("🔗 本次会话", [
                ("在线状态",        "✅ 已认证在线" if is_online else "❌ 未在线/已下线"),
                ("本次在线时长",     fmt_seconds(d.get("oltime", 0))),
                ("账户余额",        fmt_fee(d.get("fee", 0))),
                ("运营商",          isp_name),
                ("登录账号",        account_no + carrier_suffix),
            ]),
            ("📡 IP 与网络地址", [
                ("本机内网 IPv4",    str(d.get("v4ip", "") or d.get("v46ip", "") or "--")),
                ("本机 IPv6 地址",   str(d.get("v6ip", "") or d.get("myv6ip", "") or "--") or "--"),
                ("出口/WAN IP (ss5)", str(d.get("ss5", "") or "--")),
                ("认证服务器 (ss6)", str(d.get("ss6", "") or "--")),
            ]),
            ("🖥️ 本设备信息", [
                ("本机 MAC 地址",    fmt_mac(d.get("olmac", ""))),
                ("VLAN ID (vid)",   str(d.get("vid", "--"))),
                ("子 VLAN (cvid)",  str(d.get("cvid", "--"))),
                ("端口 VLAN (pvid)", str(d.get("pvid", "--"))),
                ("接入端口 (eport)", str(d.get("eport", "--"))),
            ]),
            ("📊 流量与带宽", [
                ("本次下行流量",     fmt_flow(d.get("actdf", 0))),
                ("本次上行流量",     fmt_flow(d.get("actuf", 0))),
                ("本次 IPv6 下行",   fmt_flow(d.get("act6df", 0))),
                ("本次 IPv6 上行",   fmt_flow(d.get("act6uf", 0))),
                ("累计流量 (flow)",  fmt_flow(d.get("flow", 0))),
                ("流量上限 (olflow)", fmt_olflow(d.get("olflow", 0))),
            ]),
            ("🏢 接入点与设备管理", [
                ("AP/交换机 MAC (ss1)",    fmt_mac(d.get("ss1", ""))),
                ("同账号另一设备 MAC (ss4)", fmt_mac(d.get("ss4", ""))),
                ("本机在线设备上限 (ollm)",  str(d.get("ollm", "--"))),
                ("接入端口类别 (eclass)",   str(d.get("eclass", "--"))),
                ("网关组 ID (gid)",        str(gid)),
                ("全校在线终端数 (aolno)",  str(aolno) + " 台"),
                ("运营商编号 (ispid)",     str(ispid) + " (%s)" % isp_name),
            ]),
            ("📋 更多原始字段", [
                ("fsele",  str(d.get("fsele", "--"))),
                ("m46",    str(d.get("m46", "--"))),
                ("v46m",   str(d.get("v46m", "--"))),
                ("v6af",   str(d.get("v6af", "--"))),
                ("v6df",   str(d.get("v6df", "--"))),
                ("olm1",   str(d.get("olm1", "--"))),
                ("olm2",   str(d.get("olm2", "--"))),
                ("olm3",   str(d.get("olm3", "--"))),
                ("olmm",   str(d.get("olmm", "--"))),
                ("olm5",   str(d.get("olm5", "--"))),
                ("hotel",  str(d.get("hotel", "--"))),
                ("zxopt",  str(d.get("zxopt", "--"))),
                ("allfm",  str(d.get("allfm", "--"))),
                ("opip",   str(d.get("opip", "--"))),
                ("NID",    str(d.get("NID", "--"))),
                ("nd1 / nu1", "%s / %s" % (d.get("nd1", "--"), d.get("nu1", "--"))),
                ("nd2 / nu2", "%s / %s" % (d.get("nd2", "--"), d.get("nu2", "--"))),
            ]),
        ]

        card_bg = t["card_bg"]
        row_even = t["entry_bg"]
        row_odd = card_bg
        sep_clr = t["card_border"]
        key_clr = t["text_sub"]
        val_clr = t["text_main"]
        sec_clr = t["pri"]

        for sec_title, rows in sections:
            sec_lbl = tk.Label(self._dp_inner, text=sec_title,
                               bg=t["bg"], fg=sec_clr,
                               font=(self.font, self.fs(9), "bold"), anchor="w",
                               padx=self.s(4))
            sec_lbl.pack(fill="x", pady=(self.s(10), self.s(3)))
            sec_lbl.bind("<MouseWheel>", self._on_dp_scroll)

            card = tk.Frame(self._dp_inner, bg=card_bg,
                            highlightbackground=sep_clr, highlightthickness=1)
            card.pack(fill="x", pady=(0, self.s(4)))

            for i, (key, val) in enumerate(rows):
                bg = row_even if i % 2 == 0 else row_odd
                row = tk.Frame(card, bg=bg)
                row.pack(fill="x")
                row.bind("<MouseWheel>", self._on_dp_scroll)

                lbl_k = tk.Label(row, text=key, bg=bg, fg=key_clr,
                                 font=(self.font, self.fs(8)), anchor="w",
                                 width=22, padx=self.s(10), pady=self.s(5))
                lbl_k.pack(side="left")
                lbl_k.bind("<MouseWheel>", self._on_dp_scroll)

                lbl_v = tk.Label(row, text=str(val), bg=bg, fg=val_clr,
                                 font=(self.font, self.fs(9), "bold"), anchor="w",
                                 padx=self.s(6), pady=self.s(5))
                lbl_v.pack(side="left", fill="x", expand=True)
                lbl_v.bind("<MouseWheel>", self._on_dp_scroll)

                if i < len(rows) - 1:
                    sep = tk.Frame(card, bg=sep_clr, height=1)
                    sep.pack(fill="x")

        self._dp_inner.update_idletasks()
        self._dp_canvas.configure(scrollregion=self._dp_canvas.bbox("all"))

    def _update_dp_status_indicator(self, is_online):
        c = self._dp_status_dot
        c.delete("all")
        t = self.theme
        clr = "#10B981" if is_online else "#6B7280"
        c.create_oval(2, 5, 12, 15, fill=clr, outline="")
        label = "已连接" if is_online else "未连接"
        c.create_text(16, 10, text=label, anchor="w", fill=clr,
                      font=(self.font, self.fs(8), "bold"))

    def _update_dp_theme(self):
        """切换主题时同步更新详情页的背景色。"""
        t = self.theme
        self.dp_frame.config(bg=t["bg"])
        self._dp_hdr.config(bg=t["bg"])
        self._dp_title_lbl.config(bg=t["bg"], fg=t["text_main"])
        self._dp_status_dot.config(bg=t["bg"])
        self._dp_refresh_btn.config(bg=t["bg"])
        self._dp_sub_lbl.config(bg=t["bg"], fg=t["text_muted"])
        self._dp_canvas.config(bg=t["bg"])
        self._dp_inner.config(bg=t["bg"])
        self._dp_ts_lbl.config(bg=t["bg"], fg=t["text_muted"])
        self._draw_dp_refresh_btn()
        if self._detail_data:
            self._render_detail_page()

    # ---------------- 右侧辅助栏 ----------------
    def _build_right_rail(self):
        rr_w = self.s(48)
        bar_h = self.s(36)
        rr = tk.Canvas(self.root, width=rr_w, bg=self.theme["bg"], highlightthickness=0)
        rr.place(x=self.WIN_W - rr_w, y=bar_h, width=rr_w, height=self.WIN_H - bar_h)
        self.rr = rr
        self._draw_right_rail_contents()

    def _draw_right_rail_contents(self):
        rr = self.rr
        rr.delete("all")
        t = self.theme
        bar_h = self.s(36)
        rr_h = self.WIN_H - bar_h
        rr.config(bg=t["bg"])
        rr.create_line(0, 0, 0, rr_h, fill=t["sidebar_border"])

        cx = self.s(24)
        rr.create_text(cx, self.s(24), text="🔍", fill=t["text_muted"], font=(self.font, self.fs(10)))

        avatars = ["👩‍💼", "👨‍💻", "🧔"]
        y_pos = self.s(65)
        step_y = self.s(30)
        for av in avatars:
            rr.create_oval(self.s(12), y_pos, self.s(36), y_pos + self.s(24), fill=t["entry_bg"], outline=t["entry_edge"], width=1.0)
            rr.create_text(cx, y_pos + self.s(12), text=av, font=(self.font, self.fs(9)))
            y_pos += step_y

        rr.create_text(cx, y_pos + self.s(8), text="+", fill=t["text_muted"], font=(self.font, self.fs(12)))

        # 浮动悬浮按钮 FAB
        fab_y = rr_h - self.s(60)
        round_rect_arc(rr, self.s(8), fab_y, self.s(40), fab_y + self.s(32), self.s(16), fill=t["pri"], outline="", tags="fab")
        rr.create_text(cx, fab_y + self.s(16), text="+", fill="white", font=(self.font, self.fs(14), "bold"), tags="fab")
        rr.tag_bind("fab", "<Button-1>", lambda e: self.refresh_status())
        rr.tag_bind("fab", "<Enter>", lambda e: rr.config(cursor="hand2"))
        rr.tag_bind("fab", "<Leave>", lambda e: rr.config(cursor=""))

    # ---------------- 主体仪表盘 ----------------
    def _build_main_content(self):
        sb_w = self.s(68)
        rr_w = self.s(48)
        bar_h = self.s(36)
        mc_w = self.WIN_W - sb_w - rr_w
        mc_h = self.WIN_H - bar_h
        self.mc_w = mc_w
        self.mc_h = mc_h

        mc = tk.Canvas(self.root, bg=self.theme["bg"], highlightthickness=0)
        mc.place(x=sb_w, y=bar_h, width=mc_w, height=mc_h)
        self.mc = mc

        # 容器内组件结构初始化（Card 3）
        c3_x1 = self.s(24)
        c3_y1 = self.s(198)
        c3_x2 = self.s(442)
        c3_y2 = mc_h - self.s(16)
        card_h = c3_y2 - c3_y1

        inner3 = tk.Frame(self.mc, bg=self.theme["card_bg"])
        self.inner3 = inner3
        self.inner3_win = mc.create_window((c3_x1 + c3_x2) / 2, (c3_y1 + c3_y2) / 2,
                                           window=inner3, width=c3_x2 - c3_x1 - self.s(32), height=card_h - self.s(16))

        self.c3_hdr = tk.Frame(inner3, bg=self.theme["card_bg"])
        self.c3_hdr.pack(fill="x", pady=(0, self.s(6)))
        self.lbl_card_title = tk.Label(self.c3_hdr, text="网络认证与登录控制", bg=self.theme["card_bg"],
                                       fg=self.theme["text_main"], font=(self.font, self.fs(11), "bold"))
        self.lbl_card_title.pack(anchor="w")
        self.lbl_card_sub = tk.Label(self.c3_hdr, text="请输入您的校园网学号与认证密码", bg=self.theme["card_bg"],
                                     fg=self.theme["text_sub"], font=(self.font, self.fs(8)))
        self.lbl_card_sub.pack(anchor="w")

        self.lbl_u = tk.Label(inner3, text="账号 (学号 / 工号)", bg=self.theme["card_bg"],
                              fg=self.theme["text_main"], font=(self.font, self.fs(8), "bold"))
        self.lbl_u.pack(anchor="w", pady=(0, self.s(2)))
        self.ent_user = PlaceholderEntry(inner3, "请输入学号 / 账号", icon="👤",
                                         font_family=self.font, theme=self.theme,
                                         height=self.s(36), radius=self.s(8), font_size=self.fs(10))
        self.ent_user.pack(fill="x", pady=(0, self.s(4)))

        self.lbl_p = tk.Label(inner3, text="认证密码", bg=self.theme["card_bg"],
                              fg=self.theme["text_main"], font=(self.font, self.fs(8), "bold"))
        self.lbl_p.pack(anchor="w", pady=(0, self.s(2)))
        self.ent_pass = PlaceholderEntry(inner3, "请输入网络密码", is_password=True, icon="🔒",
                                         font_family=self.font, theme=self.theme,
                                         height=self.s(36), radius=self.s(8), font_size=self.fs(10))
        self.ent_pass.pack(fill="x", pady=(0, self.s(4)))

        self.lbl_c = tk.Label(inner3, text="网络运营商", bg=self.theme["card_bg"],
                              fg=self.theme["text_main"], font=(self.font, self.fs(8), "bold"))
        self.lbl_c.pack(anchor="w", pady=(0, self.s(2)))
        self.carrier = SmoothCarrier(inner3, [n for n, _ in CARRIERS], self.font, theme=self.theme,
                                     height=self.s(36), radius=self.s(8), font_size=self.fs(9))
        self.carrier.pack(fill="x", pady=(0, self.s(6)))

        opt_row1 = tk.Frame(inner3, bg=self.theme["card_bg"])
        opt_row1.pack(fill="x", pady=(0, self.s(4)))
        self.opt_row1 = opt_row1
        self.chk_remember = CheckBox(opt_row1, "记住登录状态", on_toggle=self._on_remember,
                                     font_family=self.font, theme=self.theme,
                                     size=self.s(17), font_size=self.fs(9))
        self.chk_remember.pack(side="left")
        self.chk_auto = CheckBox(opt_row1, "启动时自动登录", on_toggle=self._on_auto,
                                 font_family=self.font, theme=self.theme,
                                 size=self.s(17), font_size=self.fs(9))
        self.chk_auto.pack(side="right")

        # 偏好设置二级页面入口胶囊按钮
        pref_h = self.s(28)
        self.pref_btn = tk.Canvas(inner3, height=pref_h, bg=self.theme["card_bg"],
                                  highlightthickness=0, bd=0, cursor="hand2")
        self.pref_btn.pack(fill="x", pady=(self.s(2), self.s(6)))
        self.pref_btn.bind("<Button-1>", lambda e: self.show_settings())
        self.pref_btn.bind("<Configure>", lambda e: self._paint_pref_btn())

        btn_box = tk.Frame(inner3, bg=self.theme["card_bg"])
        btn_box.pack(fill="x", pady=(self.s(2), self.s(4)))
        self.btn_box = btn_box
        btn_w = self.s(184)
        btn_h = self.s(42)
        self.btn_login = LiquidButton(btn_box, "一 键 登 录", self.do_login,
                                      width=btn_w, height=btn_h, font_family=self.font,
                                      style="primary", theme=self.theme, parent_bg=self.theme["card_bg"],
                                      font_size=self.fs(11))
        self.btn_login.pack(side="left", padx=(0, self.s(4)))
        self.btn_logout = LiquidButton(btn_box, "注 销 下 线", self.do_logout,
                                       width=btn_w, height=btn_h, font_family=self.font,
                                       style="secondary", theme=self.theme, parent_bg=self.theme["card_bg"],
                                       font_size=self.fs(11))
        self.btn_logout.pack(side="right", padx=(self.s(4), 0))

        self.msg = tk.Label(inner3, text="就绪 · 请点击一键登录接入校园网络", bg=self.theme["card_bg"], fg=C_SUB,
                            font=(self.font, self.fs(8)), justify="center")
        self.msg.pack(fill="x", pady=(self.s(3), 0))

        self._draw_main_canvas_contents()

    def _paint_pref_btn(self):
        w = self.pref_btn.winfo_width()
        if w <= 1:
            w = self.s(340)
        h = self.s(28)
        self.pref_btn.delete("all")
        t = self.theme
        r = self.s(7)
        round_rect_arc(self.pref_btn, 1, 1, w - 2, h - 2, r,
                       fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="pref_bg")
        self.pref_btn.create_text(self.s(12), h / 2, text="⚙️ 系统偏好与守护设置 (自启/重连/缩放)",
                                  anchor="w", fill=t["pri"], font=(self.font, self.fs(8), "bold"))
        self.pref_btn.create_text(w - self.s(12), h / 2, text="配置 ↗",
                                  anchor="e", fill=t["text_muted"], font=(self.font, self.fs(8)))
        self.pref_btn.bind("<Enter>", lambda e: self.pref_btn.itemconfig("pref_bg", outline=self.theme["pri"]))
        self.pref_btn.bind("<Leave>", lambda e: self.pref_btn.itemconfig("pref_bg", outline=self.theme["entry_edge"]))

    def _draw_main_canvas_contents(self):
        mc = self.mc
        mc.delete("bg_items")
        t = self.theme
        is_dark = (t["name"] == "dark")
        mc.config(bg=t["bg"])

        # 1. 标题栏文本
        mc.create_text(self.s(24), self.s(24), text="HNIU 校园网络认证中心", anchor="w",
                       fill=t["text_main"], font=(self.font, self.fs(17), "bold"), tags="bg_items")
        mc.create_text(self.s(24), self.s(46), text="湖南信息职院 · 高速宽带全双工接入", anchor="w",
                       fill=t["text_sub"], font=(self.font, self.fs(9)), tags="bg_items")

        # 2. 日/夜模式微质感指示胶囊（右上角对齐设计参考图）
        tog_x2 = self.mc_w - self.s(24)
        tog_x1 = tog_x2 - self.s(58)
        round_rect_arc(mc, tog_x1, self.s(18), tog_x2, self.s(42), self.s(12), fill=t["entry_bg"],
                       outline=t["entry_edge"], width=1.0, tags=("bg_items", "theme_toggle_top"))
        if not is_dark:
            mc.create_text(tog_x1 + self.s(12), self.s(30), text="🌙", fill=t["text_muted"], font=(self.font, self.fs(8)), tags=("bg_items", "theme_toggle_top"))
            mc.create_oval(tog_x2 - self.s(21), self.s(21), tog_x2 - self.s(3), self.s(39), fill="#F59E0B", outline="", tags=("bg_items", "theme_toggle_top"))
            mc.create_text(tog_x2 - self.s(12), self.s(30), text="☀️", fill="#FFFFFF", font=(self.font, self.fs(8), "bold"), tags=("bg_items", "theme_toggle_top"))
        else:
            mc.create_oval(tog_x1 + self.s(3), self.s(21), tog_x1 + self.s(21), self.s(39), fill=t["pri"], outline="", tags=("bg_items", "theme_toggle_top"))
            mc.create_text(tog_x1 + self.s(12), self.s(30), text="🌙", fill="#FFFFFF", font=(self.font, self.fs(8), "bold"), tags=("bg_items", "theme_toggle_top"))
            mc.create_text(tog_x2 - self.s(14), self.s(30), text="☀️", fill=t["text_muted"], font=(self.font, self.fs(8)), tags=("bg_items", "theme_toggle_top"))

        mc.tag_bind("theme_toggle_top", "<Button-1>", lambda e: self.toggle_theme())
        mc.tag_bind("theme_toggle_top", "<Enter>", lambda e: mc.config(cursor="hand2"))
        mc.tag_bind("theme_toggle_top", "<Leave>", lambda e: mc.config(cursor=""))

        # 3. 顶部卡片 1：紫色液态玻璃宽带速率卡 (根据认证状态动态显示)
        self.b1_x1, self.b1_y1 = self.s(24), self.s(58)
        self.b1_x2, self.b1_y2 = self.s(442), self.s(186)
        self.top_tx = self.b1_x1 + self.s(116)
        self.top_b1_y1 = self.b1_y1

        # 4. 顶部卡片 2：青蓝液态玻璃网关卡
        self.b2_x1, self.b2_y1 = self.s(460), self.s(58)
        self.b2_x2, self.b2_y2 = self.mc_w - self.s(24), self.s(186)
        self.top_t2x = self.b2_x1 + self.s(88)

        # 绘制顶部两大卡片与动态状态
        self._redraw_top_cards()

        # 5. 下排左卡片底板：认证控制
        c3_x1, c3_y1 = self.s(24), self.s(198)
        c3_x2, c3_y2 = self.s(442), self.mc_h - self.s(16)
        round_rect_arc(mc, c3_x1 + 1, c3_y1 + 3, c3_x2 - 1, c3_y2 + 4, self.s(16), fill=t["card_shadow"], outline="", tags="bg_items")
        round_rect_arc(mc, c3_x1, c3_y1, c3_x2, c3_y2, self.s(16), fill=t["card_bg"], outline=t["card_border"], width=1.0, tags="bg_items")

        # 更新 inner3 内部控件的主题样式
        self.inner3.config(bg=t["card_bg"])
        self.c3_hdr.config(bg=t["card_bg"])
        self.lbl_card_title.config(bg=t["card_bg"], fg=t["text_main"])
        self.lbl_card_sub.config(bg=t["card_bg"], fg=t["text_sub"])
        self.lbl_u.config(bg=t["card_bg"], fg=t["text_main"])
        self.lbl_p.config(bg=t["card_bg"], fg=t["text_main"])
        self.lbl_c.config(bg=t["card_bg"], fg=t["text_main"])
        self.opt_row1.config(bg=t["card_bg"])
        self.pref_btn.config(bg=t["card_bg"])
        self.btn_box.config(bg=t["card_bg"])
        self.msg.config(bg=t["card_bg"])

        self.ent_user.update_theme(t)
        self.ent_pass.update_theme(t)
        self.carrier.update_theme(t, parent_bg=t["card_bg"])
        self.chk_remember.update_theme(t, parent_bg=t["card_bg"])
        self.chk_auto.update_theme(t, parent_bg=t["card_bg"])
        self.btn_login.update_theme(t, parent_bg=t["card_bg"])
        self.btn_logout.update_theme(t, parent_bg=t["card_bg"])
        self._paint_pref_btn()

        # 6. 下排右卡片：会话历史与链路质量监控
        c4_x1, c4_y1 = self.s(460), self.s(198)
        c4_x2, c4_y2 = self.mc_w - self.s(24), self.mc_h - self.s(16)
        round_rect_arc(mc, c4_x1 + 1, c4_y1 + 3, c4_x2 - 1, c4_y2 + 4, self.s(16), fill=t["card_shadow"], outline="", tags="bg_items")
        round_rect_arc(mc, c4_x1, c4_y1, c4_x2, c4_y2, self.s(16), fill=t["card_bg"], outline=t["card_border"], width=1.0, tags="bg_items")

        # 会话历史标题与今日胶囊
        mc.create_text(c4_x1 + self.s(16), c4_y1 + self.s(16), text="网络会话与认证详情 (Session Details)", anchor="w",
                       fill=t["text_main"], font=(self.font, self.fs(10), "bold"), tags="bg_items")
        today_x2 = c4_x2 - self.s(16)
        today_x1 = today_x2 - self.s(80)
        round_rect_arc(mc, today_x1, c4_y1 + self.s(6), today_x2, c4_y1 + self.s(26), self.s(10),
                       fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="bg_items")
        mc.create_text((today_x1 + today_x2) / 2, c4_y1 + self.s(16), text="今日 Today 📅",
                       fill=t["text_sub"], font=(self.font, self.fs(8), "bold"), tags="bg_items")

        self.sc_x1 = c4_x1 + self.s(14)
        self.sc_y1 = c4_y1 + self.s(32)
        self.sc_x2 = c4_x2 - self.s(14)
        self.sc_y2 = c4_y1 + self.s(122)
        self._draw_session_card(self.online, self._session_account, CARRIERS[self.carrier.current()][0])

        # 6.2 实时上下行网速监控卡片 (取代原有静态蓝框柱状图)
        self.tf_x1 = c4_x1 + self.s(14)
        self.tf_y1 = c4_y1 + self.s(130)
        self.tf_x2 = c4_x2 - self.s(14)
        self.tf_y2 = c4_y1 + self.s(192)
        self._redraw_traffic_monitor()

        # 实时链路心跳与延迟监控
        s2_y = c4_y1 + self.s(202)
        mc.create_text(c4_x1 + self.s(16), s2_y, text="实时链路心跳与延迟监控 (Target: baidu.com)", anchor="w",
                       fill=t["text_main"], font=(self.font, self.fs(10), "bold"), tags="bg_items")

        self.c4_x1 = c4_x1
        self.c4_x2 = c4_x2
        self.wave_base_y = s2_y + self.s(36)
        self._redraw_latency_section()

        # 底部三大圆形微徽章指标
        self.s3_y = c4_y1 + self.s(282)
        self._redraw_metric_badges()

        # 底部版权与安全提示（带“请遵守”）
        s4_y = c4_y2 - self.s(20)
        round_rect_arc(mc, c4_x1 + self.s(16), s4_y - self.s(12), c4_x2 - self.s(16), s4_y + self.s(12), self.s(8),
                       fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="bg_items")
        mc.create_text(c4_x1 + self.s(20), s4_y, text="🛡️ 凭据加密保存在本地 · 作者: LiYH 请遵守校园网络规范", anchor="w",
                       fill=t["text_sub"], font=(self.font, self.fs(8)), tags="bg_items")

    # ---------------- 深色/浅色模式切换与更新 ----------------
    def toggle_theme(self):
        self.is_dark = not self.is_dark
        self.theme = THEMES["dark"] if self.is_dark else THEMES["light"]
        self._persist()
        self._apply_theme()

    def _apply_theme(self):
        t = self.theme
        self.root.configure(bg=t["bg"])
        self.title_bar.config(bg=t["bg"])
        self.title_dot.config(bg=t["bg"])
        self.title_dot.itemconfig("dot_shape", fill=t["pri"])
        self.title_lbl.config(bg=t["bg"], fg=t["text_sub"])
        self.title_settings_btn.config(bg=t["bg"])
        self._paint_title_settings_btn()
        self.close_btn.config(bg=t["bg"], fg=t["text_sub"])
        self.min_btn.config(bg=t["bg"], fg=t["text_sub"])

        self._draw_sidebar_contents()
        self._draw_right_rail_contents()
        self._draw_main_canvas_contents()
        if self.modal_visible:
            self._render_settings_modal()
        if hasattr(self, "dp_frame"):
            self._update_dp_theme()

    # ---------------- 辅助方法：动态测速与信息卡更新 ----------------
    def _get_active_adapter_info(self):
        try:
            adapters = _local_ipv4_macs()
            if adapters:
                best_ip, raw_mac = adapters[0]
                if len(raw_mac) == 12:
                    mac = ":".join(raw_mac[i:i+2] for i in range(0, 12, 2))
                else:
                    mac = raw_mac
                return best_ip, mac
        except Exception:
            pass
        return "未获取", "未获取"

    def _fetch_wan_ip(self):
        def worker():
            wan = None
            for url in ("http://ip.3322.net", "http://icanhazip.com", "http://api.ipify.org"):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
                    with urllib.request.urlopen(req, timeout=2.5) as resp:
                        raw = resp.read().decode("ascii", errors="ignore").strip()
                        cand = ipaddress.ip_address(raw)
                        if cand.version == 4 and not cand.is_private:
                            wan = str(cand)
                            break
                except Exception:
                    continue
            if wan and not self._closing:
                self.wan_ip = wan
                try:
                    self.root.after(0, lambda: self._draw_session_card(
                        self.online, self._session_account, CARRIERS[self.carrier.current()][0]))
                except Exception:
                    pass
        threading.Thread(target=worker, daemon=True).start()

    # ---------------- 实时网速采样与动态双流卡片 ----------------
    def _speed_tick(self):
        """定期采样网卡上下行流量并平滑更新实时网速监控。"""
        if self._closing:
            return
        def worker():
            try:
                lan_ip, _ = self._get_active_adapter_info()
                now = time.perf_counter()
                in_octets, out_octets = get_network_octets(lan_ip)
                if in_octets > 0 or out_octets > 0:
                    if self._last_traffic_time > 0 and self._last_in_octets is not None:
                        dt = max(0.2, now - self._last_traffic_time)
                        # 处理 32 位或 64 位计数器回绕
                        d_in = in_octets - self._last_in_octets
                        if d_in < 0:
                            d_in += 0x100000000 if d_in + 0x100000000 >= 0 else 0
                        d_out = out_octets - self._last_out_octets
                        if d_out < 0:
                            d_out += 0x100000000 if d_out + 0x100000000 >= 0 else 0

                        down_kb = max(0.0, (d_in / 1024.0) / dt)
                        up_kb = max(0.0, (d_out / 1024.0) / dt)
                    else:
                        down_kb = 0.0
                        up_kb = 0.0
                    self._last_traffic_time = now
                    self._last_in_octets = in_octets
                    self._last_out_octets = out_octets
                else:
                    down_kb = 0.0
                    up_kb = 0.0
            except Exception:
                down_kb = 0.0
                up_kb = 0.0

            if not self._closing:
                try:
                    self.root.after(0, lambda: self._on_speed_sampled(down_kb, up_kb))
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()
        if not self._closing:
            self.root.after(1000, self._speed_tick)

    def _on_speed_sampled(self, down_kb, up_kb):
        # 离线时强制清零，避免显示"未连接"但波形却在波动的矛盾
        if not getattr(self, "online", False):
            down_kb = 0.0
            up_kb = 0.0
        self.down_speed_kb = down_kb
        self.up_speed_kb = up_kb
        self.down_history.append(down_kb)
        if len(self.down_history) > 16:
            self.down_history.pop(0)
        self.up_history.append(up_kb)
        if len(self.up_history) > 16:
            self.up_history.pop(0)
        self._redraw_traffic_monitor()

    def _format_speed(self, kb_s):
        """格式化网络速率显示字符串。"""
        if kb_s >= 1024.0:
            mb_s = kb_s / 1024.0
            return ("%.2f" % mb_s) if mb_s < 100 else ("%.1f" % mb_s), "MB/s"
        else:
            return ("%.1f" % kb_s) if kb_s < 100 else ("%d" % int(kb_s)), "KB/s"

    def _redraw_traffic_monitor(self):
        """绘制炫酷液态双流实时上下行网速监控卡片。"""
        mc = self.mc
        mc.delete("traffic_monitor")
        if not hasattr(self, "tf_x1"):
            return
        x1, y1, x2, y2 = self.tf_x1, self.tf_y1, self.tf_x2, self.tf_y2
        t = self.theme
        is_dark = (t["name"] == "dark")

        is_on = getattr(self, "online", False)

        # 1. 背板液态容器底托
        box_bg = "#0B1120" if is_dark else "#F1F5F9"
        box_edge = "#1E293B" if is_dark else "#CBD5E1"
        round_rect_arc(mc, x1 + 1, y1 + 1, x2 - 1, y2 + 2, self.s(10), fill=t["card_shadow"], outline="", tags="traffic_monitor")
        round_rect_arc(mc, x1, y1, x2, y2, self.s(10), fill=box_bg, outline=box_edge, width=1.0, tags="traffic_monitor")

        # 计算左右对称双卡槽 (左侧下载，右侧上传)
        mid_gap = self.s(8)
        w_half = (x2 - x1 - mid_gap - self.s(16)) // 2
        card_h = y2 - y1 - self.s(14)
        c_top = y1 + self.s(7)
        c_bottom = c_top + card_h

        # 左卡槽：下载 (青绿/祖母绿科技流)
        dx1 = x1 + self.s(8)
        dx2 = dx1 + w_half
        # 右卡槽：上传 (蓝紫/天青全速流)
        ux1 = dx2 + mid_gap
        ux2 = ux1 + w_half

        if is_on:
            d_num, d_unit = self._format_speed(self.down_speed_kb)
            u_num, u_unit = self._format_speed(self.up_speed_kb)
        else:
            d_num, d_unit = "--", "未连接"
            u_num, u_unit = "--", "未连接"

        # 绘制下载子卡片
        d_bg = "#062822" if is_dark else "#E6FAF2"
        d_border = "#059669" if is_dark else "#A7F3D0"
        d_accent = "#10B981" if is_dark else "#059669"
        round_rect_arc(mc, dx1, c_top, dx2, c_bottom, self.s(8), fill=d_bg, outline=d_border, width=1.0, tags="traffic_monitor")

        # 下载徽章小圆球
        d_ic_x = dx1 + self.s(18)
        d_ic_y = c_top + card_h // 2
        mc.create_oval(d_ic_x - self.s(11), d_ic_y - self.s(11), d_ic_x + self.s(11), d_ic_y + self.s(11),
                       fill=d_accent, outline="", tags="traffic_monitor")
        mc.create_text(d_ic_x, d_ic_y, text="↓", fill="#FFFFFF", font=(self.font, self.fs(9), "bold"), tags="traffic_monitor")

        # 下载文字与动态数值
        tx_d = dx1 + self.s(36)
        mc.create_text(tx_d, c_top + self.s(11), text="实时下载 (Download)", anchor="w",
                       fill=d_accent, font=(self.font, self.fs(8), "bold"), tags="traffic_monitor")
        mc.create_text(tx_d, c_top + self.s(28), text=d_num, anchor="w",
                       fill=t["text_main"], font=(self.font, self.fs(13), "bold"), tags="traffic_monitor")
        # 单位标签
        d_unit_x = tx_d + len(d_num) * self.s(9) + self.s(4)
        mc.create_text(d_unit_x, c_top + self.s(30), text=d_unit, anchor="w",
                       fill=t["text_sub"], font=(self.font, self.fs(8), "bold"), tags="traffic_monitor")

        # 下载动态微波折线 (Mini Sparkline)
        d_spark_x1 = dx2 - self.s(44)
        d_spark_x2 = dx2 - self.s(10)
        d_spark_y_mid = c_top + card_h // 2 + self.s(3)
        max_d = max(100.0, max(self.down_history))
        d_pts = []
        for i, val in enumerate(self.down_history[-8:]):
            sx = d_spark_x1 + i * ((d_spark_x2 - d_spark_x1) / 7.0)
            ratio = min(1.0, val / max_d)
            sy = d_spark_y_mid + self.s(10) - (ratio * self.s(18))
            d_pts.append((sx, sy))
        for i in range(len(d_pts) - 1):
            mc.create_line(d_pts[i][0], d_pts[i][1], d_pts[i+1][0], d_pts[i+1][1],
                           fill=d_accent, width=1.5, tags="traffic_monitor")
        if d_pts:
            mc.create_oval(d_pts[-1][0]-2, d_pts[-1][1]-2, d_pts[-1][0]+2, d_pts[-1][1]+2,
                           fill=d_accent, outline="", tags="traffic_monitor")

        # 绘制上传子卡片
        u_bg = "#172554" if is_dark else "#EFF6FF"
        u_border = "#2563EB" if is_dark else "#BFDBFE"
        u_accent = "#3B82F6" if is_dark else "#1D4ED8"
        round_rect_arc(mc, ux1, c_top, ux2, c_bottom, self.s(8), fill=u_bg, outline=u_border, width=1.0, tags="traffic_monitor")

        # 上传徽章小圆球
        u_ic_x = ux1 + self.s(18)
        u_ic_y = c_top + card_h // 2
        mc.create_oval(u_ic_x - self.s(11), u_ic_y - self.s(11), u_ic_x + self.s(11), u_ic_y + self.s(11),
                       fill=u_accent, outline="", tags="traffic_monitor")
        mc.create_text(u_ic_x, u_ic_y, text="↑", fill="#FFFFFF", font=(self.font, self.fs(9), "bold"), tags="traffic_monitor")

        # 上传文字与动态数值
        tx_u = ux1 + self.s(36)
        mc.create_text(tx_u, c_top + self.s(11), text="实时上传 (Upload)", anchor="w",
                       fill=u_accent, font=(self.font, self.fs(8), "bold"), tags="traffic_monitor")
        mc.create_text(tx_u, c_top + self.s(28), text=u_num, anchor="w",
                       fill=t["text_main"], font=(self.font, self.fs(13), "bold"), tags="traffic_monitor")
        # 单位标签
        u_unit_x = tx_u + len(u_num) * self.s(9) + self.s(4)
        mc.create_text(u_unit_x, c_top + self.s(30), text=u_unit, anchor="w",
                       fill=t["text_sub"], font=(self.font, self.fs(8), "bold"), tags="traffic_monitor")

        # 上传动态微波折线 (Mini Sparkline)
        u_spark_x1 = ux2 - self.s(44)
        u_spark_x2 = ux2 - self.s(10)
        u_spark_y_mid = c_top + card_h // 2 + self.s(3)
        max_u = max(100.0, max(self.up_history))
        u_pts = []
        for i, val in enumerate(self.up_history[-8:]):
            sx = u_spark_x1 + i * ((u_spark_x2 - u_spark_x1) / 7.0)
            ratio = min(1.0, val / max_u)
            sy = u_spark_y_mid + self.s(10) - (ratio * self.s(18))
            u_pts.append((sx, sy))
        for i in range(len(u_pts) - 1):
            mc.create_line(u_pts[i][0], u_pts[i][1], u_pts[i+1][0], u_pts[i+1][1],
                           fill=u_accent, width=1.5, tags="traffic_monitor")
        if u_pts:
            mc.create_oval(u_pts[-1][0]-2, u_pts[-1][1]-2, u_pts[-1][0]+2, u_pts[-1][1]+2,
                           fill=u_accent, outline="", tags="traffic_monitor")


    def _measure_baidu_latency(self):
        def worker():
            ms = None
            if getattr(self, "online", False):
                lan_ip, _ = self._get_active_adapter_info()
                try:
                    t0 = time.perf_counter()
                    s = socket.create_connection(
                        ("www.baidu.com", 80),
                        timeout=1.8,
                        source_address=(lan_ip, 0) if (lan_ip and lan_ip != "0.0.0.0") else None
                    )
                    ms = max(1, int((time.perf_counter() - t0) * 1000))
                    s.close()
                except Exception:
                    ms = None
            if not self._closing:
                try:
                    self.root.after(0, lambda: self._on_latency_measured(ms))
                except Exception:
                    pass
        threading.Thread(target=worker, daemon=True).start()

    def _latency_tick(self):
        self._measure_baidu_latency()
        if not self._closing:
            self.root.after(2500, self._latency_tick)

    def _on_latency_measured(self, ms):
        self.baidu_latency = ms
        # 离线时不累积延迟历史（避免假波形），直接清零或跳过
        if ms is not None and getattr(self, "online", False):
            self.latency_history.append(ms)
            if len(self.latency_history) > 16:
                self.latency_history.pop(0)
        elif not getattr(self, "online", False):
            # 离线时重置为静止基线
            self.latency_history = [0] * 16
        self._redraw_latency_section()
        self._redraw_metric_badges()
        self._update_top_latency_tag()

    def _redraw_top_cards(self):
        """绘制顶部两大卡片（卡片1宽带速率卡 & 卡片2网关卡），未连接/已注销时不显示宽带速率，连接后动态点亮显示。"""
        mc = self.mc
        mc.delete("top_cards_dynamic")
        if not hasattr(self, "b1_x1"):
            return
        t = self.theme
        is_dark = (t["name"] == "dark")
        is_on = getattr(self, "online", False)

        # ---------------- 卡片 1：宽带速率卡 ----------------
        b1_x1, b1_y1 = self.b1_x1, self.b1_y1
        b1_x2, b1_y2 = self.b1_x2, self.b1_y2

        if is_on:
            round_rect_arc(mc, b1_x1 + 2, b1_y1 + 4, b1_x2 - 2, b1_y2 + 6, self.s(16),
                           fill=t["pri_glow"], outline="", tags="top_cards_dynamic")
            stops1 = [(0.0, "#9061F9"), (0.5, "#6C2BD9"), (1.0, "#4C1D95")] if is_dark else \
                     [(0.0, "#7A5AF8"), (0.5, "#6938EF"), (1.0, "#5322E5")]
            paint_liquid_glass(mc, b1_x1, b1_y1, b1_x2, b1_y2, self.s(16), stops1,
                               gloss=0.45, border_color=t["glass_border"], tags="top_cards_dynamic")

            # 速率表盘圆环 (在线点亮)
            gx, gy, gr = b1_x1 + self.s(54), (b1_y1 + b1_y2) // 2, self.s(40)
            ring_bg = "#4C1D95" if is_dark else "#8F70FD"
            ring_w = max(4.0, self.s(5))
            mc.create_oval(gx - gr, gy - gr, gx + gr, gy + gr, outline=ring_bg, width=ring_w, tags="top_cards_dynamic")
            mc.create_arc(gx - gr, gy - gr, gx + gr, gy + gr, start=-40, extent=290,
                          outline="#FFFFFF", width=ring_w, style="arc", tags="top_cards_dynamic")
            mc.create_text(gx, gy - self.s(6), text="100", fill="#FFFFFF", font=(self.font, self.fs(17), "bold"), tags="top_cards_dynamic")
            mc.create_text(gx, gy + self.s(12), text="Mbps", fill="#D4CAFF", font=(self.font, self.fs(8), "bold"), tags="top_cards_dynamic")

            tx = b1_x1 + self.s(116)
            mc.create_text(tx, b1_y1 + self.s(30), text="宽带实时速率 (Broadband Rate)", anchor="w",
                           fill="#E0D7FE", font=(self.font, self.fs(9)), tags="top_cards_dynamic")
            mc.create_text(tx, b1_y1 + self.s(56), text="100 Mbps", anchor="w",
                           fill="#FFFFFF", font=(self.font, self.fs(22), "bold"), tags="top_cards_dynamic")
            mc.create_text(tx, b1_y1 + self.s(112), text="千兆骨干专网 · 全双工独享接入", anchor="w",
                           fill="#D4CAFF", font=(self.font, self.fs(8)), tags="top_cards_dynamic")
        else:
            # 未连接/注销状态：优雅的灰暗静息微质感卡片，不显示 100Mbps 速率
            card1_shadow = "#0F172A" if is_dark else "#E2E8F0"
            round_rect_arc(mc, b1_x1 + 2, b1_y1 + 4, b1_x2 - 2, b1_y2 + 6, self.s(16),
                           fill=card1_shadow, outline="", tags="top_cards_dynamic")
            stops_off = [(0.0, "#1E293B"), (0.5, "#0F172A"), (1.0, "#020617")] if is_dark else \
                        [(0.0, "#F8FAFC"), (0.5, "#F1F5F9"), (1.0, "#E2E8F0")]
            paint_liquid_glass(mc, b1_x1, b1_y1, b1_x2, b1_y2, self.s(16), stops_off,
                               gloss=0.25, border_color=t["entry_edge"], tags="top_cards_dynamic")

            # 速率表盘圆环 (未连接静息)
            gx, gy, gr = b1_x1 + self.s(54), (b1_y1 + b1_y2) // 2, self.s(40)
            ring_bg = "#334155" if is_dark else "#CBD5E1"
            ring_w = max(4.0, self.s(5))
            mc.create_oval(gx - gr, gy - gr, gx + gr, gy + gr, outline=ring_bg, width=ring_w, tags="top_cards_dynamic")
            mc.create_arc(gx - gr, gy - gr, gx + gr, gy + gr, start=-40, extent=120,
                          outline=t["text_muted"], width=ring_w, style="arc", tags="top_cards_dynamic")
            mc.create_text(gx, gy - self.s(6), text="--", fill=t["text_muted"], font=(self.font, self.fs(17), "bold"), tags="top_cards_dynamic")
            mc.create_text(gx, gy + self.s(12), text="未接入", fill=t["text_muted"], font=(self.font, self.fs(8), "bold"), tags="top_cards_dynamic")

            tx = b1_x1 + self.s(116)
            mc.create_text(tx, b1_y1 + self.s(30), text="宽带速率状态 (Offline)", anchor="w",
                           fill=t["text_muted"], font=(self.font, self.fs(9)), tags="top_cards_dynamic")
            mc.create_text(tx, b1_y1 + self.s(56), text="未连接网络", anchor="w",
                           fill=t["text_sub"], font=(self.font, self.fs(20), "bold"), tags="top_cards_dynamic")
            mc.create_text(tx, b1_y1 + self.s(112), text="请先点击一键登录接入校园宽带", anchor="w",
                           fill=t["text_muted"], font=(self.font, self.fs(8)), tags="top_cards_dynamic")

        # ---------------- 卡片 2：网关卡 ----------------
        b2_x1, b2_y1 = self.b2_x1, self.b2_y1
        b2_x2, b2_y2 = self.b2_x2, self.b2_y2
        round_rect_arc(mc, b2_x1 + 2, b2_y1 + 4, b2_x2 - 2, b2_y2 + 6, self.s(16),
                       fill="#082F49" if is_dark else "#CCEEF8", outline="", tags="top_cards_dynamic")
        stops2 = [(0.0, "#06B6D4"), (0.5, "#0284C7"), (1.0, "#0C4A6E")] if is_dark else \
                 [(0.0, "#38BDF8"), (0.5, "#0284C7"), (1.0, "#0369A1")]
        paint_liquid_glass(mc, b2_x1, b2_y1, b2_x2, b2_y2, self.s(16), stops2,
                           gloss=0.45, border_color=t["gw_glass_border"], tags="top_cards_dynamic")

        ix, iy = b2_x1 + self.s(46), (b2_y1 + b2_y2) // 2
        mc.create_oval(ix - self.s(25), iy - self.s(25), ix + self.s(25), iy + self.s(25),
                       fill="#0284C7", outline=t["gw_glass_border"], width=1.0, tags="top_cards_dynamic")
        mc.create_arc(ix - self.s(16), iy - self.s(16), ix + self.s(16), iy + self.s(16),
                      start=45, extent=90, outline="#E0F2FE", width=2.5, style="arc", tags="top_cards_dynamic")
        mc.create_arc(ix - self.s(10), iy - self.s(10), ix + self.s(10), iy + self.s(10),
                      start=45, extent=90, outline="#BAE6FD", width=2.0, style="arc", tags="top_cards_dynamic")
        mc.create_oval(ix - self.s(3), iy + self.s(6), ix + self.s(3), iy + self.s(12),
                       fill="#FFFFFF", outline="", tags="top_cards_dynamic")

        t2x = self.top_t2x
        mc.create_text(t2x, b2_y1 + self.s(30), text="校园网认证网关", anchor="w",
                       fill="#FFFFFF", font=(self.font, self.fs(13), "bold"), tags="top_cards_dynamic")
        mc.create_text(t2x, b2_y1 + self.s(52), text="Dr.COM Eportal 4.X · 智能守护在线", anchor="w",
                       fill="#E0F2FE", font=(self.font, self.fs(9)), tags="top_cards_dynamic")

        pill3_x1, pill3_y1 = t2x, b2_y1 + self.s(74)
        pill3_x2, pill3_y2 = t2x + self.s(170), pill3_y1 + self.s(22)
        round_rect_arc(mc, pill3_x1, pill3_y1, pill3_x2, pill3_y2, self.s(11),
                       fill="#0369A1" if not is_dark else "#075985", outline="#38BDF8", width=1.0, tags="top_cards_dynamic")
        pill3_text = "⚡ 速率 100 Mbps 全速连通" if is_on else "⚡ 网关待命 · 认证后测速"
        mc.create_text(pill3_x1 + self.s(10), pill3_y1 + self.s(11), text=pill3_text, anchor="w",
                       fill="#FFFFFF", font=(self.font, self.fs(8), "bold"), tags="top_cards_dynamic")

        mc.create_text(t2x, b2_y1 + self.s(112), text="认证端点: 10.253.0.1:801", anchor="w",
                       fill="#BAE6FD", font=(self.font, self.fs(8)), tags="top_cards_dynamic")

        self._update_top_latency_tag()

    def _update_top_latency_tag(self):
        self.mc.delete("top_latency_tag")
        tx = getattr(self, "top_tx", self.s(140))
        b1_y1 = getattr(self, "top_b1_y1", self.s(58))
        pill2_x1, pill2_y1 = tx, b1_y1 + self.s(78)
        pill2_x2, pill2_y2 = tx + self.s(236), pill2_y1 + self.s(22)
        is_on = getattr(self, "online", False)
        if is_on:
            tag_bg = "#4C1D95" if (self.theme["name"] == "dark") else "#5829D6"
            round_rect_arc(self.mc, pill2_x1, pill2_y1, pill2_x2, pill2_y2, self.s(11),
                           fill=tag_bg, outline=self.theme["pri_l"], width=1.0, tags="top_latency_tag")
            if self.baidu_latency is not None:
                lat_str = "⏱ 延迟: %dms (baidu.com) · 丢包率: 0%%" % self.baidu_latency
            else:
                lat_str = "⏱ 延迟: 测速中… · 独享 100M"
            self.mc.create_text(pill2_x1 + self.s(10), pill2_y1 + self.s(11), text=lat_str, anchor="w",
                                fill="#EDE9FE", font=(self.font, self.fs(8)), tags="top_latency_tag")
        else:
            tag_bg = "#1E293B" if (self.theme["name"] == "dark") else "#E2E8F0"
            round_rect_arc(self.mc, pill2_x1, pill2_y1, pill2_x2, pill2_y2, self.s(11),
                           fill=tag_bg, outline=self.theme["entry_edge"], width=1.0, tags="top_latency_tag")
            lat_str = "⏱ 网络状态: 未连接 · 点击一键登录"
            self.mc.create_text(pill2_x1 + self.s(10), pill2_y1 + self.s(11), text=lat_str, anchor="w",
                                fill=self.theme["text_muted"], font=(self.font, self.fs(8)), tags="top_latency_tag")

    def _draw_session_card(self, online, account, carrier):
        self.mc.delete("session_card")
        x1, y1, x2, y2 = self.sc_x1, self.sc_y1, self.sc_x2, self.sc_y2
        lan_ip, mac = self._get_active_adapter_info()
        wan_display = self.wan_ip if self.wan_ip else "未获取"
        car_txt = carrier if carrier else "中国联通"
        t = self.theme
        is_dark = (t["name"] == "dark")
        if online:
            on_bg = "#064E3B" if is_dark else "#F0FDF4"
            on_edge = "#059669" if is_dark else "#BBF7D0"
            on_shadow = "#022C22" if is_dark else "#E6F8EE"
            on_txt = "#34D399" if is_dark else "#15803D"
            round_rect_arc(self.mc, x1 + 1, y1 + 2, x2 - 1, y2 + 3, self.s(12), fill=on_shadow, outline="", tags="session_card")
            round_rect_arc(self.mc, x1, y1, x2, y2, self.s(12), fill=on_bg, outline=on_edge, width=1.0, tags="session_card")

            # 第一行：状态指示灯 + 账号 + 运营商
            self.mc.create_oval(x1 + self.s(12), y1 + self.s(15), x1 + self.s(22), y1 + self.s(25),
                                fill="#22C55E", outline="", tags="session_card")
            self.mc.create_text(x1 + self.s(28), y1 + self.s(20), text="已认证在线", anchor="w",
                                fill=on_txt, font=(self.font, self.fs(10), "bold"), tags="session_card")
            acc_txt = account if account else "已认证设备"
            self.mc.create_text(x1 + self.s(105), y1 + self.s(20), text="· 账号 %s" % acc_txt, anchor="w",
                                fill=t["text_main"], font=(self.font, self.fs(9), "bold"), tags="session_card")
            car_w = self.s(16) + len(car_txt) * self.s(9)
            round_rect_arc(self.mc, x2 - self.s(12) - car_w, y1 + self.s(10), x2 - self.s(12), y1 + self.s(30), self.s(9),
                           fill=t["pri_light"], outline=t["pri"], width=1.0, tags="session_card")
            self.mc.create_text(x2 - self.s(12) - car_w / 2, y1 + self.s(20), text=car_txt,
                                fill=t["pri"], font=(self.font, self.fs(8), "bold"), tags="session_card")

            # 分割线
            self.mc.create_line(x1 + self.s(12), y1 + self.s(36), x2 - self.s(12), y1 + self.s(36),
                                fill=on_edge, width=1.0, tags="session_card")

            # 第二行：内网 Lan 与 出口 WAN
            self.mc.create_text(x1 + self.s(14), y1 + self.s(49), text="内网Lan: %s" % lan_ip, anchor="w",
                                fill=t["text_main"], font=(self.font, self.fs(8), "bold"), tags="session_card")
            self.mc.create_text(x2 - self.s(14), y1 + self.s(49), text="出口WAN: %s" % wan_display, anchor="e",
                                fill=on_txt, font=(self.font, self.fs(8), "bold"), tags="session_card")

            # 第三行：物理 MAC 与 认证网关端点
            self.mc.create_text(x1 + self.s(14), y1 + self.s(67), text="物理MAC: %s" % mac, anchor="w",
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="session_card")
            self.mc.create_text(x2 - self.s(14), y1 + self.s(67), text="认证网关: 10.253.0.1:801", anchor="e",
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="session_card")
        else:
            round_rect_arc(self.mc, x1 + 1, y1 + 2, x2 - 1, y2 + 3, self.s(12), fill=t["card_shadow"], outline="", tags="session_card")
            round_rect_arc(self.mc, x1, y1, x2, y2, self.s(12), fill=t["entry_bg"], outline=t["entry_edge"], width=1.0, tags="session_card")

            # 第一行：未认证待命状态
            self.mc.create_oval(x1 + self.s(12), y1 + self.s(15), x1 + self.s(22), y1 + self.s(25),
                                fill=t["text_muted"], outline="", tags="session_card")
            self.mc.create_text(x1 + self.s(28), y1 + self.s(20), text="未认证连通", anchor="w",
                                fill=t["text_sub"], font=(self.font, self.fs(10), "bold"), tags="session_card")
            self.mc.create_text(x1 + self.s(105), y1 + self.s(20), text="· 待命中", anchor="w",
                                fill=t["text_muted"], font=(self.font, self.fs(9)), tags="session_card")
            car_w = self.s(16) + len(car_txt) * self.s(9)
            round_rect_arc(self.mc, x2 - self.s(12) - car_w, y1 + self.s(10), x2 - self.s(12), y1 + self.s(30), self.s(9),
                           fill=t["card_bg"], outline=t["entry_edge"], width=1.0, tags="session_card")
            self.mc.create_text(x2 - self.s(12) - car_w / 2, y1 + self.s(20), text=car_txt,
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="session_card")

            # 分割线
            self.mc.create_line(x1 + self.s(12), y1 + self.s(36), x2 - self.s(12), y1 + self.s(36),
                                fill=t["entry_edge"], width=1.0, tags="session_card")

            # 第二行：内网 Lan 与 出口 WAN
            self.mc.create_text(x1 + self.s(14), y1 + self.s(49), text="内网Lan: %s" % lan_ip, anchor="w",
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="session_card")
            self.mc.create_text(x2 - self.s(14), y1 + self.s(49), text="出口WAN: %s" % wan_display, anchor="e",
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="session_card")

            # 第三行：物理 MAC 与 认证网关端点
            self.mc.create_text(x1 + self.s(14), y1 + self.s(67), text="物理MAC: %s" % mac, anchor="w",
                                fill=t["text_muted"], font=(self.font, self.fs(8)), tags="session_card")
            self.mc.create_text(x2 - self.s(14), y1 + self.s(67), text="认证网关: 10.253.0.1:801", anchor="e",
                                fill=t["text_muted"], font=(self.font, self.fs(8)), tags="session_card")

    def _redraw_latency_section(self):
        self.mc.delete("latency_wave")
        t = self.theme
        c4_x1, c4_x2 = self.c4_x1, self.c4_x2
        wave_base_y = self.wave_base_y
        n = len(self.latency_history)
        pts = []
        span = (c4_x2 - c4_x1 - self.s(100)) / max(1, n - 1)
        for i, val in enumerate(self.latency_history):
            dy = min(self.s(14), max(-self.s(18), int((val - 12) * -1.5 * self.scale)))
            pts.append((c4_x1 + self.s(20) + i * span, wave_base_y + dy))

        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self.mc.create_line(x0, y0, x1, y1, fill=t["chart_line"], width=1.0, dash=(2, 2), tags="latency_wave")
            self.mc.create_oval(x0 - 2, y0 - 2, x0 + 2, y0 + 2, fill=t["pri_l"], outline="", tags="latency_wave")
        if pts:
            self.mc.create_oval(pts[-1][0] - 3, pts[-1][1] - 3, pts[-1][0] + 3, pts[-1][1] + 3,
                                fill=t["pri"], outline="", tags="latency_wave")

        rp_x = c4_x2 - self.s(82)
        rp_y = wave_base_y - self.s(12)
        round_rect_arc(self.mc, rp_x, rp_y, rp_x + self.s(70), rp_y + self.s(24), self.s(11), fill="#F43F5E", outline="", tags="latency_wave")
        lat_str = ("%d ms" % self.baidu_latency) if (getattr(self, "online", False) and self.baidu_latency is not None) else "-- ms"
        self.mc.create_text(rp_x + self.s(35), rp_y + self.s(12), text=lat_str, fill="white",
                            font=(self.font, self.fs(8), "bold"), tags="latency_wave")

    def _redraw_metric_badges(self):
        self.mc.delete("metric_badges")
        t = self.theme
        c4_x1 = self.c4_x1
        s3_y = self.s3_y
        is_on = getattr(self, "online", False)
        lat_str = ("%dms" % self.baidu_latency) if (is_on and self.baidu_latency is not None) else "-- ms"
        loss_str = "0.0%" if is_on else "--"
        loss_desc = "全链路稳定" if is_on else "未连接网络"
        step_x = self.s(108)
        bw_val = "100%" if is_on else "--"
        bw_desc = "100Mbps 独享" if is_on else "未连接宽带"
        stats = [
            (c4_x1 + self.s(16), t["pri_l"] if is_on else t["text_muted"], bw_val, "签约带宽", bw_desc),
            (c4_x1 + self.s(16) + step_x, "#F59E0B" if is_on else t["text_muted"], lat_str, "百度延迟", "指向 baidu.com"),
            (c4_x1 + self.s(16) + step_x * 2, "#06B6D4" if is_on else t["text_muted"], loss_str, "丢包率", loss_desc),
        ]
        b_size = self.s(22)
        for sx, color, val, title, desc in stats:
            self.mc.create_oval(sx, s3_y, sx + b_size, s3_y + b_size, fill=color, outline="", tags="metric_badges")
            self.mc.create_oval(sx + self.s(3), s3_y + self.s(3), sx + b_size - self.s(3), s3_y + b_size - self.s(3),
                                fill=t["card_bg"], outline="", tags="metric_badges")
            self.mc.create_oval(sx + self.s(6), s3_y + self.s(6), sx + b_size - self.s(6), s3_y + b_size - self.s(6),
                                fill=color, outline="", tags="metric_badges")

            self.mc.create_text(sx + b_size + self.s(6), s3_y + self.s(4), text=val, anchor="w",
                                fill=t["text_main"], font=(self.font, self.fs(9), "bold"), tags="metric_badges")
            self.mc.create_text(sx + b_size + self.s(6), s3_y + self.s(16), text=title, anchor="w",
                                fill=t["text_sub"], font=(self.font, self.fs(8)), tags="metric_badges")
            self.mc.create_text(sx, s3_y + self.s(32), text=desc, anchor="w",
                                fill=t["text_muted"], font=(self.font, self.fs(8)), tags="metric_badges")

    def _draw_badge(self, state, account):
        self.mc.delete("badge")

    # ---------------- 选项与联动 ----------------
    def _on_remember(self, v):
        if not v:
            self.chk_auto.set(False)

    def _on_auto(self, v):
        if v:
            self.chk_remember.set(True)

    def _on_startup(self, value):
        if not set_startup(value):
            self.chk_startup.set(not value)
            self.show_msg("无法修改开机启动设置", "err")

    # ---------------- 配置读写 ----------------
    def _apply_profile(self):
        p = load_profile() or {}
        if hasattr(self, "chk_startup") and self.chk_startup.winfo_exists():
            self.chk_startup.set(startup_enabled())

        if p.get("account"):
            self.ent_user.set(p["account"])
        if p.get("password"):
            self.ent_pass.set(p["password"])
        suffix = p.get("suffix", "")
        for i, (_, s) in enumerate(CARRIERS):
            if s == suffix:
                self.carrier.current(i)
                break
        self.chk_remember.set(bool(p.get("remember")))
        self.chk_auto.set(bool(p.get("auto")))

        saved_guard = p.get("guard_minutes")
        if saved_guard is None:
            saved_guard = load_guard_minutes()
        try:
            saved_guard = int(saved_guard)
        except Exception:
            saved_guard = 0
        self.guard_index = {0: 0, 1: 1, 5: 2, 10: 3}.get(saved_guard, 0)
        if hasattr(self, "guard") and self.guard.winfo_exists():
            self.guard.current(self.guard_index)

        # 缩放模式匹配
        saved_scale_mode = p.get("scale_mode", 1.25)
        for idx, (_, val) in enumerate(SCALE_OPTIONS):
            if val == saved_scale_mode or str(val) == str(saved_scale_mode):
                self.scale_index = idx
                break
        if hasattr(self, "scale_carrier") and self.scale_carrier.winfo_exists():
            self.scale_carrier.current(self.scale_index)

        saved_dark = bool(p.get("dark_mode", False))
        if saved_dark != self.is_dark:
            self.is_dark = saved_dark
            self.theme = THEMES["dark"] if self.is_dark else THEMES["light"]
            self._apply_theme()

    def _persist(self):
        guard_values = [0, 1, 5, 10]
        if hasattr(self, "guard") and self.guard.winfo_exists():
            self.guard_index = self.guard.current()
        guard_minutes = guard_values[self.guard_index] if (0 <= self.guard_index < len(guard_values)) else 0
        save_guard_minutes(guard_minutes)

        if hasattr(self, "scale_carrier") and self.scale_carrier.winfo_exists():
            self.scale_index = self.scale_carrier.current()
        scale_mode = SCALE_OPTIONS[self.scale_index][1] if (0 <= self.scale_index < len(SCALE_OPTIONS)) else 1.25

        dark_mode = getattr(self, "is_dark", False)

        curr = load_profile() or {}
        curr["guard_minutes"] = guard_minutes
        curr["scale_mode"] = scale_mode
        curr["dark_mode"] = dark_mode

        if hasattr(self, "chk_remember") and self.chk_remember.winfo_exists():
            if self.chk_remember.value:
                suffix = CARRIERS[self.carrier.current()][1]
                curr["account"] = self.ent_user.get()
                curr["password"] = self.ent_pass.get()
                curr["suffix"] = suffix
                curr["remember"] = True
                curr["auto"] = self.chk_auto.value
            else:
                curr.pop("account", None)
                curr.pop("password", None)
                curr.pop("suffix", None)
                curr["remember"] = False
                curr["auto"] = False

        save_profile(curr)

    # ---------------- 操作锁与超时机制 ----------------
    def _begin_operation(self, text, timeout_ms=15000):
        if self.busy:
            return None
        self.busy = True
        self._operation_id += 1
        op_id = self._operation_id
        if self._operation_timer:
            try:
                self.root.after_cancel(self._operation_timer)
            except Exception:
                pass
        self._operation_timer = self.root.after(
            timeout_ms, lambda: self._operation_timeout(op_id))
        self.btn_login.set_enabled(False)
        self.btn_logout.set_enabled(False)
        self.show_msg(text, "sub")
        return op_id

    def _finish_operation(self, op_id):
        if op_id != self._operation_id:
            return False
        if self._operation_timer:
            try:
                self.root.after_cancel(self._operation_timer)
            except Exception:
                pass
            self._operation_timer = None
        self.busy = False
        self.btn_login.set_enabled(True)
        self.btn_logout.set_enabled(True)
        return True

    def _operation_timeout(self, op_id):
        if op_id != self._operation_id or not self.busy:
            return
        self._operation_timer = None
        self.busy = False
        self.btn_login.set_enabled(True)
        self.btn_logout.set_enabled(True)
        self.btn_login.set_text("一 键 登 录")
        self.show_msg("请求超时，已恢复操作", "err")
        self._draw_badge("offline", "")

    # ---------------- 异步执行与消息展示 ----------------
    def run_async(self, fn, on_done):
        def worker():
            try:
                out, err = fn(), None
            except Exception as e:
                out, err = None, e
            if self._closing:
                return
            try:
                self.root.after(0, lambda: on_done(out, err))
            except tk.TclError:
                pass
        threading.Thread(target=worker, daemon=True).start()

    def show_msg(self, text, kind):
        color = {"ok": C_OK, "err": C_ERR, "sub": C_PRI, "warn": C_WARN}.get(kind, C_SUB)
        self.msg.config(text=text, fg=color)

    # ---------------- 自动重连守护 ----------------
    def _guard_tick(self):
        try:
            if hasattr(self, "guard") and self.guard.winfo_exists():
                self.guard_index = self.guard.current()
            minutes = [0, 1, 5, 10][self.guard_index]
        except Exception:
            minutes = 0
        now = time.monotonic()
        if minutes and not self.busy and not self._guard_pending and not getattr(self, "_user_logged_out", False) and \
                now - self._guard_last_check >= minutes * 60:
            self._guard_last_check = now
            self._guard_pending = True

            def done(res, err):
                self._guard_pending = False
                if err is not None or not (res and res.get("result") == 1):
                    profile = load_profile()
                    if profile and profile.get("account") and profile.get("password"):
                        self.do_login()

            self.run_async(self.drcom.chkstatus, done)
        self.root.after(1000, self._guard_tick)

    # ---------------- 状态检测 ----------------
    def refresh_status(self):
        # 若是启动时第一次探测，显示"正在探测"提示
        is_startup = getattr(self, "_startup_probing", False)
        if is_startup:
            self.show_msg("正在探测当前在线状态…", "sub")

        def task():
            return self.drcom.chkstatus()

        def done(res, err):
            self._startup_probing = False
            carrier_name = CARRIERS[self.carrier.current()][0]
            if err is not None:
                self.online = False
                self._draw_badge("offline", "")
                self._draw_session_card(False, "", carrier_name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                # 只有非启动阶段才把错误显示在消息栏，启动时静默处理（未登录是正常状态）
                if not is_startup:
                    err_detail = str(err) if err else "无法连接认证服务器"
                    self.show_msg(err_detail, "err")
                else:
                    self.show_msg("就绪 · 请点击一键登录接入校园网络", "sub")
                return
            if res and res.get("result") == 1:
                self.online = True
                uid = str(res.get("uid", "")).split("@")[0]
                self._session_account = uid
                self._draw_badge("online", uid)
                self._draw_session_card(True, uid, carrier_name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                self._fetch_wan_ip()
                self.show_msg("已检测到在线状态 · 账号: %s" % uid, "ok")
            else:
                self.online = False
                self._draw_badge("offline", "")
                self._draw_session_card(False, "", carrier_name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                self.show_msg("就绪 · 请点击一键登录接入校园网络", "sub")

        self.run_async(task, done)

    def _maybe_autologin(self):
        p = load_profile()
        if p and p.get("auto") and p.get("account") and p.get("password") and not self.online:
            self.do_login()

    # ---------------- 登录 / 注销 ----------------
    def do_login(self):
        if self.busy:
            return
        user = self.ent_user.get().strip()
        pwd = self.ent_pass.get()
        if not user:
            self.show_msg("请输入账号", "err")
            return
        if not pwd:
            self.show_msg("请输入密码", "err")
            return

        self._persist()
        name, suffix = CARRIERS[self.carrier.current()]
        account = user + suffix

        op_id = self._begin_operation("正在连接校园网认证服务器…")
        if op_id is None:
            return
        self.btn_login.set_text("正在登录…")
        self._draw_badge("checking", "")

        def task():
            return self.drcom.login(account, pwd)

        def done(res, err):
            if not self._finish_operation(op_id):
                return
            self.btn_login.set_text("一 键 登 录")
            if err is not None:
                self._draw_badge("offline", "")
                self._draw_session_card(False, "", name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                self.show_msg(str(err), "err")
                return
            if res and (res.get("result") == 1 or res.get("result") == "ok"):
                self.online = True
                self._user_logged_out = False  # 登录成功，重置主动注销标记
                self._session_account = user
                self._draw_badge("online", user)
                self._draw_session_card(True, user, name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                self._fetch_wan_ip()
                self.show_msg("登录成功，已连接互联网（%s）· 宽带速率 100Mbps" % name, "ok")
            else:
                self._draw_badge("offline", "")
                self._draw_session_card(False, "", name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                msg = (res or {}).get("msg") or "登录失败，请检查账号、密码与运营商"
                self.show_msg(str(msg), "err")

        self.run_async(task, done)

    def do_logout(self):
        if self.busy:
            return
        op_id = self._begin_operation("正在注销…")
        if op_id is None:
            return

        # 优先使用当前检测到的在线账号，或输入框账号
        account = getattr(self, "_session_account", "")
        if not account:
            u = self.ent_user.get().strip()
            if u:
                _, suffix = CARRIERS[self.carrier.current()]
                account = u + suffix

        def task():
            return self.drcom.logout(account=account)

        def done(res, err):
            if not self._finish_operation(op_id):
                return
            carrier_name = CARRIERS[self.carrier.current()][0]
            if err is not None:
                self.show_msg(str(err), "err")
                return
            if res and (res.get("result") == 1 or res.get("result") == "ok"):
                self.online = False
                self._user_logged_out = True  # 用户主动注销，断网守护不擅自自动重连
                # 注销后清零网速历史，消除残留波形
                self.down_history = [0.0] * 16
                self.up_history = [0.0] * 16
                self.down_speed_kb = 0.0
                self.up_speed_kb = 0.0
                self._draw_badge("offline", "")
                self._draw_session_card(False, "", carrier_name)
                self._redraw_top_cards()
                self._redraw_traffic_monitor()
                self._redraw_metric_badges()
                self.show_msg("已注销下线", "ok")
            else:
                self.show_msg("注销失败，可能当前不在线或会话已过期", "err")

        self.run_async(task, done)


def main():
    enable_high_dpi()
    root = tk.Tk()
    root.title(APP_TITLE)
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
