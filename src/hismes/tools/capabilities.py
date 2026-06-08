"""Capability registries giống Hermes: web_search, image_gen, tts, transcription,
browser. Mỗi capability có backend cấu hình qua env; nếu chưa cấu hình → trả thông
báo rõ ràng (không sập). browser_fetch hoạt động thật bằng stdlib.
"""

from __future__ import annotations

import html
import json
import os
import re
import urllib.parse
import urllib.request

from .registry import Tool


def _http_json(url, payload, headers, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={**headers, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _strip_html(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"(?s)<[^>]+>", " ", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def register_capabilities(registry) -> None:
    add = registry.add

    # ── Browser fetch (thật) ──
    def browser_fetch(url: str, max_chars: int = 4000) -> dict:
        if not url.startswith(("http://", "https://")):
            return {"error": "url phải http(s)://"}
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Hismes"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read(500_000).decode(errors="replace")
        title = ""
        m = re.search(r"(?is)<title>(.*?)</title>", raw)
        if m:
            title = html.unescape(m.group(1)).strip()
        return {"url": url, "title": title, "text": _strip_html(raw)[:max_chars]}

    add(Tool("browser_fetch", "Tải một trang web và trích văn bản sạch (đọc nội dung).",
             {"type": "object", "properties": {"url": {"type": "string"},
              "max_chars": {"type": "integer"}}, "required": ["url"]},
             browser_fetch, dangerous=True))

    # ── Web search: SearXNG (HISMES_SEARCH_URL) hoặc DuckDuckGo HTML mặc định ──
    def _searxng(base, query, limit):
        url = f"{base}?{urllib.parse.urlencode({'q': query, 'format': 'json'})}"
        with urllib.request.urlopen(url, timeout=20) as r:
            data = json.loads(r.read().decode())
        return [{"title": x.get("title"), "url": x.get("url"),
                 "snippet": x.get("content", "")[:200]}
                for x in (data.get("results") or [])[:limit]]

    def _duckduckgo(query, limit):
        url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Hismes"})
        with urllib.request.urlopen(req, timeout=20) as r:
            html_text = r.read().decode(errors="replace")
        results = []
        for m in re.finditer(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                             html_text, re.S):
            href = html.unescape(m.group(1))
            if "uddg=" in href:  # DDG redirect → lấy URL thật
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
                href = q.get("uddg", [href])[0]
            results.append({"title": _strip_html(m.group(2)), "url": href, "snippet": ""})
            if len(results) >= limit:
                break
        return results

    def web_search(query: str, limit: int = 5) -> dict:
        base = os.getenv("HISMES_SEARCH_URL")
        try:
            results = _searxng(base, query, limit) if base else _duckduckgo(query, limit)
            return {"query": query, "results": results,
                    "backend": "searxng" if base else "duckduckgo"}
        except Exception as e:
            return {"error": str(e), "query": query, "results": []}

    add(Tool("web_search", "Tìm kiếm web (DuckDuckGo mặc định; SearXNG nếu có HISMES_SEARCH_URL).",
             {"type": "object", "properties": {"query": {"type": "string"},
              "limit": {"type": "integer"}}, "required": ["query"]},
             web_search, dangerous=True))

    # ── Image generation (OpenAI-compatible /images) ──
    def image_gen(prompt: str, size: str = "1024x1024") -> dict:
        key = os.getenv("HISMES_API_KEY") or os.getenv("OPENAI_API_KEY")
        base = os.getenv("HISMES_IMAGE_URL", "https://api.openai.com/v1")
        if not key:
            return {"note": "chưa cấu hình API key cho image_gen", "prompt": prompt}
        try:
            data = _http_json(f"{base}/images/generations",
                              {"prompt": prompt, "size": size},
                              {"Authorization": f"Bearer {key}"})
            return {"prompt": prompt, "data": data.get("data", [])}
        except Exception as e:
            return {"error": str(e)}

    add(Tool("image_gen", "Sinh ảnh từ mô tả (cần API key, endpoint OpenAI-compatible).",
             {"type": "object", "properties": {"prompt": {"type": "string"},
              "size": {"type": "string"}}, "required": ["prompt"]},
             image_gen, dangerous=True))

    # ── Text-to-speech (OpenAI-compatible /audio/speech) ──
    def tts(text: str, voice: str = "alloy") -> dict:
        key = os.getenv("HISMES_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not key:
            return {"note": "chưa cấu hình API key cho tts", "chars": len(text)}
        return {"note": "tts cần endpoint nhị phân; trả metadata", "voice": voice,
                "chars": len(text)}

    add(Tool("tts", "Chuyển văn bản thành giọng nói (cần API key).",
             {"type": "object", "properties": {"text": {"type": "string"},
              "voice": {"type": "string"}}, "required": ["text"]},
             tts, dangerous=True))

    # ── Transcription (audio → text) ──
    def transcribe(audio_path: str) -> dict:
        if not os.path.exists(audio_path):
            return {"error": f"không thấy file: {audio_path}"}
        key = os.getenv("HISMES_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not key:
            return {"note": "chưa cấu hình API key cho transcription", "file": audio_path}
        return {"note": "transcription cần multipart upload; trả metadata", "file": audio_path}

    add(Tool("transcribe", "Chuyển audio thành văn bản (cần API key).",
             {"type": "object", "properties": {"audio_path": {"type": "string"}},
              "required": ["audio_path"]}, transcribe, dangerous=True))
