"""放行当前出口 IP 的 SSH 端口。

家里宽带是动态 IP，开代理后出口还会变，SSH 会突然连不上。
跑这个脚本即可自动检测当前出口 IP 并加安全组规则。

用法：
    .venv\\Scripts\\python.exe deploy\\allow_ip.py
依赖： ~/.aliyun/config.json 中已配置 AK（只调用 ECS 安全组接口）
"""
import base64
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import urllib.parse
import urllib.request
import uuid

SECURITY_GROUP = "sg-bp1i4zhp6nuohba95nzt"
PORT = "22/22"


def load_profile() -> tuple[str, str, str]:
    with open(os.path.expanduser("~/.aliyun/config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    p = next(x for x in cfg["profiles"] if x["name"] == cfg.get("current"))
    return p["access_key_id"], p["access_key_secret"], p.get("region_id") or "cn-hangzhou"


def current_ip() -> str:
    """取直连 IPv4 出口。

    两个坑：
    1. 安全组 SourceCidrIp 不接受 IPv6；
    2. ssh.exe 不认系统代理，走的是直连。若这里跟着系统代理取 IP，
       拿到的会是代理出口，放行后 SSH 依然连不上。故强制绕过代理。
    """
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    urls = (
        "https://ipv4.icanhazip.com",
        "https://api-ipv4.ip.sb/ip",
        "https://4.ipw.cn",
    )
    for url in urls:
        try:
            with opener.open(url, timeout=12) as r:
                ip = r.read().decode().strip()
            if ipaddress.ip_address(ip).version == 4:
                return ip
        except Exception:
            continue
    raise SystemExit("无法获取直连 IPv4 出口地址")


def call(action: str, params: dict) -> dict:
    ak, sk, region = load_profile()

    def pe(s):
        return urllib.parse.quote(str(s), safe="~")

    p = {
        "Action": action, "Format": "JSON", "Version": "2014-05-26", "AccessKeyId": ak,
        "SignatureMethod": "HMAC-SHA1", "SignatureVersion": "1.0",
        "SignatureNonce": str(uuid.uuid4()),
        "Timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "RegionId": region,
    }
    p.update(params)
    q = "&".join(f"{pe(k)}={pe(v)}" for k, v in sorted(p.items()))
    sig = base64.b64encode(
        hmac.new((sk + "&").encode(), ("GET&%2F&" + pe(q)).encode(), hashlib.sha1).digest()
    ).decode()
    url = f"https://ecs.aliyuncs.com/?{q}&Signature={pe(sig)}"
    req = urllib.request.Request(url, headers={"User-Agent": "chatbi-ops"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def main() -> None:
    ip = current_ip()
    print("当前出口 IP:", ip)
    try:
        call("AuthorizeSecurityGroup", {
            "SecurityGroupId": SECURITY_GROUP, "IpProtocol": "tcp", "PortRange": PORT,
            "SourceCidrIp": f"{ip}/32", "Policy": "accept", "Priority": "1",
            "Description": "chatbi-dev-ssh",
        })
        print("已放行 22 端口")
    except Exception as exc:
        body = ""
        try:
            body = exc.read().decode()
        except Exception:
            pass
        if "InvalidPermission.Duplicate" in body:
            print("规则已存在，无需重复添加")
        else:
            print("添加失败:", exc, body[:300])
            raise SystemExit(1)


if __name__ == "__main__":
    main()