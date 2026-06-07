"""Community tool pack — bổ sung công cụ phổ biến từ hệ sinh thái agent cộng đồng
(LangChain tools, agentskills.io, dev-agent toolkits, OpenAI/Claude function calling).

Nhóm: git, file search/grep, code, data (sqlite/jsonpath), text analytics (difflib,
extractive summary, language/sentiment heuristic), web parse (url/rss/html), datetime,
encoding (jwt/hmac), math/stats. Thuần stdlib, offline, deterministic.
"""

from __future__ import annotations

import base64
import collections
import difflib
import hashlib
import hmac as _hmac
import json as _json
import math
import re
import sqlite3
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from .registry import Tool


def register_community(registry, workdir: str = ".") -> None:
    work = Path(workdir).resolve()
    add = registry.add

    def T(name, desc, props, fn, required=None, dangerous=False):
        add(Tool(name, desc, {"type": "object", "properties": props,
                              "required": required if required is not None else list(props)},
                 fn, dangerous=dangerous))

    S = {"type": "string"}
    I = {"type": "integer"}
    A = {"type": "array"}

    # ── Git (subprocess) ──
    def _git(args):
        p = subprocess.run(["git", *args], capture_output=True, text=True,
                           cwd=str(work), timeout=30)
        return {"code": p.returncode, "out": p.stdout[:6000], "err": p.stderr[:1000]}
    T("git_status", "Trạng thái git của thư mục làm việc.", {}, lambda: _git(["status", "-s"]))
    T("git_log", "Lịch sử commit gần đây.", {"n": I},
      lambda n=10: _git(["log", f"-{int(n)}", "--oneline"]), required=[])
    T("git_diff", "Khác biệt chưa commit.", {}, lambda: _git(["diff"]))
    T("git_branch", "Nhánh hiện tại.", {}, lambda: _git(["rev-parse", "--abbrev-ref", "HEAD"]))

    # ── File search / grep ──
    def _safe(p):
        rp = (work / p).resolve()
        if not str(rp).startswith(str(work)):
            raise ValueError("ngoài thư mục làm việc")
        return rp

    def file_search(pattern: str) -> dict:
        return {"files": [str(p.relative_to(work)) for p in work.glob(pattern) if p.is_file()][:200]}
    T("file_search", "Tìm file theo glob (vd '**/*.py').", {"pattern": S}, file_search)

    def grep(pattern: str, glob: str = "**/*") -> dict:
        rx = re.compile(pattern)
        hits = []
        for p in work.glob(glob):
            if not p.is_file():
                continue
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if rx.search(line):
                        hits.append({"file": str(p.relative_to(work)), "line": i, "text": line[:200]})
                        if len(hits) >= 200:
                            return {"matches": hits}
            except OSError:
                continue
        return {"matches": hits}
    T("grep", "Tìm regex trong các file (theo glob).", {"pattern": S, "glob": S},
      grep, required=["pattern"])

    def count_lines(path: str) -> dict:
        text = _safe(path).read_text(encoding="utf-8", errors="ignore")
        return {"lines": text.count("\n") + 1, "chars": len(text), "words": len(text.split())}
    T("count_lines", "Đếm dòng/từ/ký tự của file.", {"path": S}, count_lines)

    # ── Code ──
    def py_syntax_check(code: str) -> dict:
        try:
            compile(code, "<check>", "exec")
            return {"valid": True}
        except SyntaxError as e:
            return {"valid": False, "error": f"{e.msg} (dòng {e.lineno})"}
    T("py_syntax_check", "Kiểm tra cú pháp Python (không chạy).", {"code": S}, py_syntax_check)

    def count_tokens(text: str) -> dict:
        # xấp xỉ ~4 ký tự/token
        return {"approx_tokens": max(1, len(text) // 4), "chars": len(text)}
    T("count_tokens", "Ước lượng số token của văn bản.", {"text": S}, count_tokens)

    # ── Data: sqlite & json path ──
    def sqlite_query(sql: str, data: str = "") -> dict:
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        try:
            if data:
                con.executescript(data)
            cur = con.execute(sql)
            rows = [dict(r) for r in cur.fetchall()[:200]]
            return {"rows": rows, "count": len(rows)}
        except sqlite3.Error as e:
            return {"error": str(e)}
        finally:
            con.close()
    T("sqlite_query", "Chạy SQL trên SQLite in-memory (data = script tạo bảng tùy chọn).",
      {"sql": S, "data": S}, sqlite_query, required=["sql"])

    def json_path(text: str, path: str) -> dict:
        obj = _json.loads(text)
        cur = obj
        for part in [p for p in path.replace("]", "").replace("[", ".").split(".") if p]:
            try:
                cur = cur[int(part)] if isinstance(cur, list) else cur[part]
            except (KeyError, IndexError, ValueError, TypeError):
                return {"error": f"không tìm thấy: {part}"}
        return {"value": cur}
    T("json_path", "Lấy giá trị theo đường dẫn dạng a.b[0].c.", {"text": S, "path": S}, json_path)

    def flatten_json(text: str) -> dict:
        obj = _json.loads(text)
        out = {}

        def rec(o, prefix=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    rec(v, f"{prefix}{k}.")
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    rec(v, f"{prefix}{i}.")
            else:
                out[prefix.rstrip(".")] = o
        rec(obj)
        return {"flat": out}
    T("flatten_json", "Làm phẳng JSON lồng nhau thành key.path.", {"text": S}, flatten_json)

    # ── Text analytics ──
    def text_diff(a: str, b: str) -> dict:
        diff = list(difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm=""))
        return {"diff": "\n".join(diff[:300])}
    T("text_diff", "So sánh hai đoạn văn bản (unified diff).", {"a": S, "b": S}, text_diff)

    def similarity(a: str, b: str) -> dict:
        return {"ratio": round(difflib.SequenceMatcher(None, a, b).ratio(), 3)}
    T("text_similarity", "Tỉ lệ giống nhau giữa hai chuỗi (0..1).", {"a": S, "b": S}, similarity)

    def summarize_extractive(text: str, sentences: int = 3) -> dict:
        sents = re.split(r"(?<=[.!?])\s+", text.strip())
        if len(sents) <= sentences:
            return {"summary": text.strip()}
        words = re.findall(r"\w+", text.lower())
        freq = collections.Counter(words)
        scored = sorted(sents, key=lambda s: sum(freq[w] for w in re.findall(r"\w+", s.lower())),
                        reverse=True)
        top = scored[:sentences]
        ordered = [s for s in sents if s in top]
        return {"summary": " ".join(ordered)}
    T("summarize_extractive", "Tóm tắt rút trích (chọn câu quan trọng nhất).",
      {"text": S, "sentences": I}, summarize_extractive, required=["text"])

    def detect_language(text: str) -> dict:
        t = text.lower()
        if re.search(r"[ăâđêôơưạảấầẩẫậắằặẹẽếềểễệ]", t):
            return {"language": "vi"}
        if re.search(r"[а-я]", t):
            return {"language": "ru"}
        if re.search(r"[一-龥]", text):
            return {"language": "zh"}
        if re.search(r"[ぁ-ゟ゠-ヿ]", text):
            return {"language": "ja"}
        return {"language": "en"}
    T("detect_language", "Đoán ngôn ngữ văn bản (heuristic).", {"text": S}, detect_language)

    POS = {"tốt", "tuyệt", "vui", "thích", "yêu", "good", "great", "love", "happy", "excellent"}
    NEG = {"tệ", "xấu", "buồn", "ghét", "dở", "bad", "hate", "sad", "terrible", "awful"}

    def sentiment(text: str) -> dict:
        w = set(re.findall(r"\w+", text.lower()))
        score = len(w & POS) - len(w & NEG)
        return {"sentiment": "positive" if score > 0 else "negative" if score < 0 else "neutral",
                "score": score}
    T("sentiment", "Phân tích cảm xúc đơn giản (tích cực/tiêu cực).", {"text": S}, sentiment)

    def word_frequency(text: str, top: int = 10) -> dict:
        words = re.findall(r"\w+", text.lower())
        return {"top": collections.Counter(words).most_common(top)}
    T("word_frequency", "Tần suất từ phổ biến nhất.", {"text": S, "top": I},
      word_frequency, required=["text"])

    def unique_lines(text: str) -> dict:
        seen, out = set(), []
        for line in text.splitlines():
            if line not in seen:
                seen.add(line); out.append(line)
        return {"result": "\n".join(out), "removed": len(text.splitlines()) - len(out)}
    T("unique_lines", "Bỏ dòng trùng (giữ thứ tự).", {"text": S}, unique_lines)

    def sort_lines(text: str, reverse: bool = False) -> dict:
        return {"result": "\n".join(sorted(text.splitlines(), reverse=reverse))}
    T("sort_lines", "Sắp xếp các dòng.", {"text": S, "reverse": {"type": "boolean"}},
      sort_lines, required=["text"])

    # ── Web parse ──
    def parse_url(url: str) -> dict:
        u = urllib.parse.urlsplit(url)
        return {"scheme": u.scheme, "host": u.hostname, "port": u.port, "path": u.path,
                "query": dict(urllib.parse.parse_qsl(u.query)), "fragment": u.fragment}
    T("parse_url", "Phân tích URL thành thành phần.", {"url": S}, parse_url)

    def parse_rss(xml_text: str, limit: int = 10) -> dict:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            return {"error": str(e)}
        items = []
        for item in root.iter("item"):
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            items.append({"title": title, "link": link})
            if len(items) >= limit:
                break
        return {"items": items, "count": len(items)}
    T("parse_rss", "Phân tích RSS/XML lấy tiêu đề + link.", {"xml_text": S, "limit": I},
      parse_rss, required=["xml_text"])

    def extract_links(html: str) -> dict:
        return {"links": re.findall(r'href=["\']([^"\']+)["\']', html)[:200]}
    T("extract_links", "Trích các href từ HTML.", {"html": S}, extract_links)

    # ── Encoding: jwt / hmac ──
    def jwt_decode(token: str) -> dict:
        parts = token.split(".")
        if len(parts) < 2:
            return {"error": "không phải JWT"}

        def b64(s):
            s += "=" * (-len(s) % 4)
            return _json.loads(base64.urlsafe_b64decode(s))
        try:
            return {"header": b64(parts[0]), "payload": b64(parts[1])}
        except Exception as e:
            return {"error": str(e)}
    T("jwt_decode", "Giải mã JWT (KHÔNG xác thực chữ ký).", {"token": S}, jwt_decode)

    def hmac_sha256(message: str, key: str) -> dict:
        return {"hmac": _hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()}
    T("hmac_sha256", "Tính HMAC-SHA256.", {"message": S, "key": S}, hmac_sha256)

    # ── Math / stats ──
    def correlation(x: list, y: list) -> dict:
        if len(x) != len(y) or len(x) < 2:
            return {"error": "cần hai danh sách cùng độ dài ≥ 2"}
        n = len(x)
        mx, my = sum(x) / n, sum(y) / n
        cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
        sx = math.sqrt(sum((a - mx) ** 2 for a in x))
        sy = math.sqrt(sum((b - my) ** 2 for b in y))
        return {"correlation": round(cov / (sx * sy), 4) if sx and sy else None}
    T("correlation", "Hệ số tương quan Pearson giữa hai danh sách.", {"x": A, "y": A}, correlation)

    def linear_regression(x: list, y: list) -> dict:
        if len(x) != len(y) or len(x) < 2:
            return {"error": "cần hai danh sách cùng độ dài ≥ 2"}
        n = len(x)
        mx, my = sum(x) / n, sum(y) / n
        denom = sum((a - mx) ** 2 for a in x)
        if not denom:
            return {"error": "x không đổi"}
        slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / denom
        return {"slope": round(slope, 4), "intercept": round(my - slope * mx, 4)}
    T("linear_regression", "Hồi quy tuyến tính y=ax+b.", {"x": A, "y": A}, linear_regression)

    def fibonacci(n: int) -> dict:
        n = int(n)
        a, b, seq = 0, 1, []
        for _ in range(max(0, n)):
            seq.append(a); a, b = b, a + b
        return {"sequence": seq}
    T("fibonacci", "Dãy Fibonacci n số đầu.", {"n": I}, fibonacci)

    # ── Roman / Morse (vui, hay gặp trong toolkit cộng đồng) ──
    def int_to_roman(n: int) -> dict:
        n = int(n)
        if not 0 < n < 4000:
            return {"error": "1..3999"}
        vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
                (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                (5, "V"), (4, "IV"), (1, "I")]
        out = ""
        for v, sym in vals:
            while n >= v:
                out += sym; n -= v
        return {"roman": out}
    T("int_to_roman", "Số → chữ số La Mã.", {"n": I}, int_to_roman)

    MORSE = {"a": ".-", "b": "-...", "c": "-.-.", "d": "-..", "e": ".", "f": "..-.",
             "g": "--.", "h": "....", "i": "..", "j": ".---", "k": "-.-", "l": ".-..",
             "m": "--", "n": "-.", "o": "---", "p": ".--.", "q": "--.-", "r": ".-.",
             "s": "...", "t": "-", "u": "..-", "v": "...-", "w": ".--", "x": "-..-",
             "y": "-.--", "z": "--..", "0": "-----", "1": ".----", "2": "..---",
             "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...",
             "8": "---..", "9": "----."}

    def morse_encode(text: str) -> dict:
        return {"morse": " ".join(MORSE.get(c, "") for c in text.lower() if c.strip())}
    T("morse_encode", "Mã hóa Morse.", {"text": S}, morse_encode)
