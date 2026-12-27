"""HNIU v1.3 认证协议与 Windows 凭据保护。保留接口、字段、AC 探测与三种注销方式。"""
import base64
import ctypes
import ctypes.wintypes as wt
import http.client
import ipaddress
import json
import os
import random
import re
import time
import urllib.parse

SERVER_CANDIDATES = ["http://10.253.0.1:801/eportal/portal"]

CARRIERS = [
    ("校园网", ""),
    ("中国联通", "@unicom"),
    ("中国电信", "@telecom"),
    ("中国移动", "@cmcc"),
]


CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "HNIUClient")
CONFIG_PATH = os.path.join(CONFIG_DIR, "profile.dat")
GUARD_PATH = os.path.join(CONFIG_DIR, "guard.dat")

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


def load_profile():
    try:
        with open(CONFIG_PATH, "rb") as f:
            token = f.read().strip()
        payload = dpapi_unprotect(base64.b64decode(token))
        data = json.loads(payload.decode("utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None



def load_guard_minutes() -> int:
    try:
        with open(GUARD_PATH, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except Exception:
        return 0


# ----------------------------------------------------------------------------
# 校园网核心通讯引擎 (DrCOM / Eportal)
# ----------------------------------------------------------------------------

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
        text = _decode(resp.read(524288))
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


class Rejected(RuntimeError):
    """已收到门户拒绝响应，停止自动重试。"""

class Unsupported(RuntimeError):
    """网关要求当前客户端不支持的登录方式。"""


class DrCOM:
    PORTAL_API = "http://10.253.0.1:801/eportal/portal"

    def __init__(self, adapters=None, deadline=None, cancelled=None):
        self.base = None
        self.adapters = adapters
        self.deadline = deadline
        self.cancelled = cancelled

    def _request(self, base, path, params, timeout, source_ip=None):
        if self.cancelled and self.cancelled.is_set():
            raise TimeoutError()
        if self.deadline is not None:
            timeout = min(timeout, self.deadline - time.monotonic())
            if timeout < 0.2:
                raise TimeoutError()
        return _jsonp(base, path, params, timeout, source_ip)

    def _call(self, path, params, timeout, bases=None, source_ip=None):
        pool = bases or SERVER_CANDIDATES
        order = list(dict.fromkeys(([self.base] if self.base in pool else []) + list(pool)))
        last_err = None
        for b in order:
            try:
                res = self._request(b, path, params, timeout, source_ip=source_ip)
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

    def chkstatus(self, source_ip=None):
        return self._call("/drcom/chkstatus", {}, 3, ["http://10.253.0.1"], source_ip)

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
        adapters = self.adapters if self.adapters is not None else _local_ipv4_macs()
        if not adapters:
            raise RuntimeError("未检测到可用的有线或无线网卡地址")

        last_error = None
        for ip, mac in adapters:
            try:
                ac_ip = self._probe_wlan_ac_ip(source_ip=ip)
                config = self._request(self.PORTAL_API, "/page/loadConfig", {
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
                    raise Unsupported("当前认证方式暂不支持，请使用校园网门户登录。")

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
                    res = self._request(self.PORTAL_API, "/login", params, 8, source_ip=ip)
                else:
                    params = {
                        "DDDDD": account, "upass": password, "0MKKey": "123456",
                        "R1": "0", "R2": "0", "R3": "0", "R6": "0",
                        "para": "00", "v6ip": "", "terminal_type": "1",
                    }
                    res = self._request("http://10.253.0.1/drcom", "/login", params, 8, source_ip=ip)

                if res and res.get("result") in (1, "1", "ok"):
                    self.base = self.PORTAL_API
                    return res
                raise Rejected("认证未通过，请核对账号、密码及运营商。")
            except (Rejected, Unsupported):
                raise
            except Exception as e:
                last_error = e

        if last_error:
            raise RuntimeError("校园网登录失败：%s" % last_error) from last_error
        raise RuntimeError("无法连接校园网认证服务器（未找到可用网卡或认证服务器不可达）")

    def logout(self, account=None):
        adapters = self.adapters if self.adapters is not None else _local_ipv4_macs()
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
                res = self._request(self.PORTAL_API, "/mac/unbind", unbind_params, 6, source_ip=ip)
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
                res = self._request(self.PORTAL_API, "/logout", params, 6, source_ip=ip)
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
                res = self._request("http://10.253.0.1", "/drcom/logout", {}, 4, source_ip=ip)
                if res and (res.get("result") == 1 or res.get("result") == "ok"):
                    return res
            except Exception:
                pass

        if last_error:
            raise last_error
        raise RuntimeError("注销下线失败，可能当前未连接校园网或会话已过期")


