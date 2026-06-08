"""DevOps / cloud tools — semver, .env, CIDR/IP, HTTP status, log parse, dockerfile
lint-lite. Dùng ipaddress/stdlib, offline, deterministic.
"""

from __future__ import annotations

import ipaddress
import re
from http import HTTPStatus
from .registry import Tool


def _semver(v: str):
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", v.strip())
    if not m:
        return None
    return tuple(int(x) for x in m.groups())


def register_devops(registry) -> None:
    add = registry.add
    S = {"type": "string"}

    def T(name, desc, props, fn, required=None):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)}, fn))

    # ── Semver ──
    def semver_compare(a, b):
        pa, pb = _semver(a), _semver(b)
        if not pa or not pb:
            return {"error": "phiên bản không hợp lệ"}
        return {"result": (pa > pb) - (pa < pb), "a": a, "b": b}  # 1 a>b, -1 a<b, 0 bằng
    T("semver_compare", "So sánh hai phiên bản semver (1/-1/0).", {"a": S, "b": S}, semver_compare)

    def semver_bump(version, part="patch"):
        p = _semver(version)
        if not p:
            return {"error": "phiên bản không hợp lệ"}
        major, minor, patch = p
        if part == "major":
            major, minor, patch = major + 1, 0, 0
        elif part == "minor":
            minor, patch = minor + 1, 0
        else:
            patch += 1
        return {"version": f"{major}.{minor}.{patch}"}
    T("semver_bump", "Tăng phiên bản (major/minor/patch).", {"version": S, "part": S},
      semver_bump, required=["version"])

    # ── .env ──
    def parse_dotenv(text):
        env = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            env[k.strip()] = v.strip().strip('"\'')
        return {"env": env, "count": len(env)}
    T("parse_dotenv", "Phân tích file .env thành key/value.", {"text": S}, parse_dotenv)

    # ── CIDR / IP (ipaddress) ──
    def cidr_info(cidr):
        try:
            net = ipaddress.ip_network(cidr, strict=False)
        except ValueError as e:
            return {"error": str(e)}
        hosts = net.num_addresses
        return {"network": str(net.network_address), "broadcast": str(net.broadcast_address),
                "netmask": str(net.netmask), "num_addresses": hosts,
                "usable_hosts": max(0, hosts - 2) if net.version == 4 and net.prefixlen < 31 else hosts,
                "version": net.version}
    T("cidr_info", "Thông tin một dải CIDR (mạng, broadcast, số host).", {"cidr": S}, cidr_info)

    def ip_in_cidr(ip, cidr):
        try:
            return {"in_range": ipaddress.ip_address(ip) in ipaddress.ip_network(cidr, strict=False)}
        except ValueError as e:
            return {"error": str(e)}
    T("ip_in_cidr", "Kiểm tra IP có thuộc dải CIDR không.", {"ip": S, "cidr": S}, ip_in_cidr)

    def ip_type(ip):
        try:
            a = ipaddress.ip_address(ip)
        except ValueError as e:
            return {"error": str(e)}
        return {"version": a.version, "private": a.is_private, "loopback": a.is_loopback,
                "multicast": a.is_multicast, "global": a.is_global}
    T("ip_type", "Phân loại địa chỉ IP (private/global/loopback...).", {"ip": S}, ip_type)

    # ── HTTP status ──
    def http_status_text(code):
        try:
            st = HTTPStatus(int(code))
            return {"code": int(code), "phrase": st.phrase, "description": st.description}
        except ValueError:
            return {"error": f"mã không hợp lệ: {code}"}
    T("http_status_text", "Ý nghĩa của mã trạng thái HTTP.", {"code": {"type": "integer"}},
      http_status_text)

    # ── Log parse (common/combined + level) ──
    def parse_log_line(line):
        out = {}
        m = re.search(r"\b(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\b", line, re.I)
        if m:
            out["level"] = m.group(1).upper()
        ts = re.search(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}", line)
        if ts:
            out["timestamp"] = ts.group(0)
        ip = re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", line)
        if ip:
            out["ip"] = ip.group(0)
        st = re.search(r'(?:"\s+|\s)([1-5]\d{2})(?:\s|$)', line)
        if st:
            out["status"] = int(st.group(1))
        return out or {"note": "không nhận dạng được trường nào"}
    T("parse_log_line", "Trích level/timestamp/ip/status từ một dòng log.", {"line": S},
      parse_log_line)

    # ── Dockerfile lint-lite ──
    def dockerfile_lint(text):
        issues = []
        lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("#")]
        if lines and not lines[0].upper().startswith("FROM"):
            issues.append("Dockerfile nên bắt đầu bằng FROM")
        if any("latest" in l for l in lines if l.upper().startswith("FROM")):
            issues.append("Tránh dùng tag :latest (không tái lập)")
        if not any(l.upper().startswith(("CMD", "ENTRYPOINT")) for l in lines):
            issues.append("Thiếu CMD hoặc ENTRYPOINT")
        if any("apt-get install" in l and "--no-install-recommends" not in l for l in lines):
            issues.append("apt-get install nên dùng --no-install-recommends")
        if any(l.upper().startswith("ADD ") and "http" not in l for l in lines):
            issues.append("Ưu tiên COPY thay cho ADD (trừ khi cần giải nén/URL)")
        return {"issues": issues, "ok": not issues}
    T("dockerfile_lint", "Kiểm tra nhanh Dockerfile theo best practice.", {"text": S},
      dockerfile_lint)
