"""后台工作线程只执行 I/O，所有状态变更交回 UI 线程。"""
import ipaddress
import os
import socket
import time
import winreg

import psutil

import portal
from profiles import PROVIDERS


def route_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.253.0.1", 80))
            return s.getsockname()[0]
    except OSError:
        return ""


def adapters():
    route = route_ip()
    available = portal._local_ipv4_macs()
    names = {a.address: name for name, addrs in psutil.net_if_addrs().items()
             for a in addrs if a.family == socket.AF_INET}
    stats = psutil.net_if_stats()
    result = []
    for ip, mac in available:
        name = names.get(ip, "")
        if name in stats and not stats[name].isup:
            continue
        result.append(dict(ip=ip, mac=mac, name=name, routed=ip == route))
    return sorted(result, key=lambda a: not a["routed"])


def signature():
    return tuple((a["ip"], a["mac"]) for a in adapters())


def proxy_on():
    if any(os.environ.get(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")):
        return True
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings") as key:
            for value in ("ProxyEnable","AutoConfigURL"):
                try:
                    if winreg.QueryValueEx(key, value)[0]:
                        return True
                except FileNotFoundError:
                    pass
    except OSError:
        return None
    return False


def probe(cancel, deadline):
    cards = adapters()
    information = dict(cards=cards, selected=None, response={}, status="unknown", proxy=proxy_on())
    dr = portal.DrCOM(deadline=deadline, cancelled=cancel)
    for card in cards:
        if cancel.is_set() or time.monotonic() >= deadline:
            break
        try:
            data = dr.chkstatus(card["ip"])
            if not isinstance(data, dict) or str(data.get("result")) not in ("0", "1"):
                continue
            # 状态接口有响应但指向其他地址时，不要拿此网卡发起认证。
            raw = data.get("v4ip") or data.get("v46ip") or ""
            if raw and str(raw) not in (card["ip"], "0.0.0.0"):
                try:
                    if ipaddress.ip_address(str(raw)).version == 4 and any(a["ip"] == raw for a in cards):
                        continue
                except ValueError:
                    pass
            information.update(selected=card, response=data,
                               status="online" if str(data["result"]) == "1" else "offline")
            break
        except (OSError, ValueError, RuntimeError, TypeError):
            continue
    return information


def authenticate(kind, card, credentials, cancel, deadline):
    pair = (card["ip"], card["mac"])
    if pair not in signature():
        raise ConnectionError()
    dr = portal.DrCOM([pair], deadline, cancel)
    if kind == "login":
        account = credentials["user"] + PROVIDERS[credentials["provider"]]
        return dr.login(account, credentials["password"])
    return dr.logout(credentials)


def external(card):
    """只测量一次 TCP 建连耗时，失败不等同于离线。"""
    try:
        addr = socket.gethostbyname("www.baidu.com")
        start = time.perf_counter()
        with socket.create_connection((addr, 443), timeout=2.5, source_address=(card["ip"], 0)):
            return max(1, round((time.perf_counter()-start)*1000))
    except OSError:
        return None


def counters(card):
    stat = psutil.net_io_counters(pernic=True, nowrap=False).get(card["name"])
    return (stat.bytes_recv, stat.bytes_sent) if stat else None


def session(data, previous=None):
    """只传递显示所需的字段。所有缺失值保留为空。"""
    uid = str(data.get("uid") or data.get("AC") or "")
    user, _, suffix = uid.partition("@")
    carrier = next((n for n, s in portal.CARRIERS if s and s == "@"+suffix.lower()), "")
    if not carrier:
        carrier = {"0":"校园网", "1":"中国电信", "2":"中国联通", "3":"中国移动"}.get(str(data.get("ispid")), "")
    if previous and (not user or user == previous.get("user")):
        user = user or previous["user"]
        carrier = carrier or previous["provider"]
    def num(key):
        try:
            n = int(data[key])
            return n if n >= 0 else None
        except (ValueError, TypeError, KeyError, OverflowError):
            return None
    def address(key):
        try:
            ip = ipaddress.ip_address(str(data.get(key, "")))
            if ip.is_unspecified or (key == "ss5" and not ip.is_global):
                return ""
            return str(ip)
        except ValueError:
            return ""
    # HNIU 网关的上下行以网关为视角，界面采用终端视角。计数单位为 KB。
    # 登录成功后的临时会话没有服务器统计，等 chkstatus 确认后再标记时间。
    return dict(user=user, provider=carrier, duration=num("actt"), rx=num("actuf"),
                tx=num("actdf"), rx6=num("act6uf"), tx6=num("act6df"), balance=num("fee"),
                vlan=num("vid"), wan=address("ss5"), v6=address("v6ip") or address("myv6ip"),
                devices=num("ollm"), total=num("flow"), limit=num("olflow"), port=num("eport"),
                group=num("gid"), subVlan=num("cvid"), nativeVlan=num("pvid"),
                stamp=time.time() if data else None)


def diagnostics(info, latency, pending):
    cards, card = info.get("cards", []), info.get("selected")
    rows = []
    def add(title, result, level):
        rows.append([title, result, level])
    if not cards:
        add("网络适配器", "未检测到可用 IPv4，请连接 HNIU Wi-Fi 或校园有线网络。", "warn")
    else:
        names = list(dict.fromkeys(a["name"] for a in cards if a["name"]))
        add("网络适配器", "、".join(names) or "检测到可用 IPv4 地址", "ok")
        if len(names) > 1 or (card and not card["routed"]):
            add("网卡选择", "存在多条网络路径。若登录超时，请暂时断开其他 Wi-Fi、热点或 VPN。", "warn")
    proxy = info.get("proxy")
    add("系统代理", "已启用代理或 PAC。客户端直连网关，若浏览器异常可检查代理规则。" if proxy
        else ("未检测到手动代理或 PAC" if proxy is False else "未获取"), "warn" if proxy else "")
    add("认证网关", "10.253.0.1 已返回认证状态" if card else "未收到有效状态。请检查校园网连接或 VPN 路由。",
        "ok" if card else "warn")
    add("认证状态", {"online":"已登录", "offline":"未登录"}.get(info.get("status"), "无法确认"), "")
    result = "未检测"
    if info.get("status") == "online":
        result = "检测中…" if pending else (f"连接百度用时 {latency} ms" if latency else "测试站点未响应，请尝试访问其他网站。")
    add("外网连接", result, "ok" if latency else "")
    return rows
