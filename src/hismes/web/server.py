"""Web dashboard cho Hismes Agent (stdlib http.server, không phụ thuộc ngoài).

Trang SPA vanilla JS + REST API:
  GET  /                 → dashboard
  GET  /api/stats        → thống kê agent
  GET  /api/memories     → memory gần đây
  GET  /api/skills       → danh sách skill
  GET  /api/tools        → danh sách tool
  POST /api/chat {message, session} → trả lời agent

Chạy: PYTHONPATH=src python -m hismes.web.server [port]
"""

from __future__ import annotations

import json
import queue
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_PORT = 8800


def _graph_data(agent, limit: int = 60) -> dict:
    """Dữ liệu đồ thị memory: nodes (memory) + edges (links) cho trực quan hóa."""
    store = agent.store
    mems = store.all_memories(limit=limit)
    ids = {m.id for m in mems}
    nodes = [{"id": m.id, "label": (m.content or "")[:40], "tags": m.tags} for m in mems]
    edges = []
    rows = store.db.execute(
        "SELECT src, dst, relation, weight FROM memory_links").fetchall()
    for r in rows:
        if r["src"] in ids and r["dst"] in ids and r["src"] < r["dst"]:
            edges.append({"src": r["src"], "dst": r["dst"],
                          "relation": r["relation"], "weight": r["weight"]})
    return {"nodes": nodes, "edges": edges}


def make_handler(agent, auth_token: str | None = None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # tắt log ồn ào
            pass

        def _authorized(self) -> bool:
            if not auth_token:
                return True
            # Header Authorization: Bearer <token> hoặc ?token= (cho EventSource)
            hdr = self.headers.get("Authorization", "")
            if hdr.startswith("Bearer ") and hdr[7:] == auth_token:
                return True
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            return qs.get("token", [""])[0] == auth_token

        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _html(self, html):
            body = html.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _sse_chat(self, qs):
            """Server-Sent Events: stream tool-call/result/text trong lúc agent chạy."""
            msg = (qs.get("message", [""])[0]).strip()
            session = qs.get("session", ["web"])[0]
            # SSE không có Content-Length → phải đóng kết nối sau khi xong để
            # client (đọc tới EOF) không treo chờ keep-alive.
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            if not msg:
                self._sse_emit("error", {"error": "empty message"})
                return

            # Stream token-by-token; tool events qua callback (đẩy vào queue cùng tokens)
            q: queue.Queue = queue.Queue()
            DONE = object()

            def run():
                try:
                    parts = []
                    for tok in agent.chat_stream(
                        msg, session=session,
                        on_event=lambda e: q.put(("event", {"kind": e.kind, "data": e.data}))
                        if e.kind in ("tool_call", "tool_result") else None,
                    ):
                        parts.append(tok)
                        q.put(("token", {"text": tok}))
                    q.put(("reply", {"reply": "".join(parts)}))
                except Exception as exc:
                    q.put(("error", {"error": str(exc)}))
                finally:
                    q.put(DONE)

            threading.Thread(target=run, daemon=True).start()
            while True:
                item = q.get()
                if item is DONE:
                    break
                kind, data = item
                if data is not None:
                    self._sse_emit(kind, data)

        def _sse_plan(self, qs):
            goal = (qs.get("goal", [""])[0]).strip()
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            if not goal:
                return self._sse_emit("error", {"error": "empty goal"})
            q: queue.Queue = queue.Queue()
            DONE = object()

            def run():
                try:
                    for ev in agent.planner.execute_stream(goal):
                        q.put((ev.pop("event"), ev))
                except Exception as exc:
                    q.put(("error", {"error": str(exc)}))
                finally:
                    q.put(DONE)

            threading.Thread(target=run, daemon=True).start()
            while True:
                item = q.get()
                if item is DONE:
                    break
                self._sse_emit(*item)

        def _sse_emit(self, event: str, data: dict):
            try:
                self.wfile.write(f"event: {event}\n".encode())
                self.wfile.write(f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode())
                self.wfile.flush()
            except (BrokenPipeError, ConnectionError):
                pass

        def do_GET(self):
            route = self.path.split("?", 1)[0]   # bỏ query để so khớp endpoint
            if route == "/":
                return self._html(PAGE)
            if route.startswith("/api/") and not self._authorized():
                return self._json({"error": "unauthorized"}, 401)
            if route == "/api/chat/stream":
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                return self._sse_chat(qs)
            if route == "/api/stats":
                return self._json(agent.stats())
            if route == "/api/memories":
                mems = agent.store.all_memories(limit=50)
                return self._json([{"content": m.content, "tags": m.tags} for m in mems])
            if route == "/api/skills":
                return self._json([{"name": s.name, "description": s.description}
                                   for s in agent.skills.all()])
            if route == "/api/tools":
                return self._json([{"name": n} for n in agent.tools.names()])
            if route == "/api/traces":
                return self._json(agent.tracer.recent(limit=50))
            if route == "/api/sessions":
                return self._json(agent.store.sessions())
            if route == "/api/health":
                return self._json(agent.health())
            if route == "/api/graph":
                return self._json(_graph_data(agent))
            if route == "/api/plan/stream":
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                return self._sse_plan(qs)
            if route == "/api/search":
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                q = (qs.get("q", [""])[0]).strip()
                hits = agent.store.search_messages(q, limit=20) if q else []
                return self._json(hits)
            return self._json({"error": "not found"}, 404)

        def do_POST(self):
            if self.path.startswith("/api/") and not self._authorized():
                return self._json({"error": "unauthorized"}, 401)
            length = int(self.headers.get("Content-Length", 0))
            try:
                payload = json.loads(self.rfile.read(length).decode() or "{}")
            except json.JSONDecodeError:
                return self._json({"error": "bad json"}, 400)

            if self.path == "/api/ingest":
                text = (payload.get("text") or "").strip()
                source = payload.get("source") or "web"
                if not text:
                    return self._json({"error": "empty text"}, 400)
                from ..memory.ingest import Ingestor
                return self._json(Ingestor(agent.store).ingest_text(text, source=source))

            if self.path == "/api/chat":
                msg = (payload.get("message") or "").strip()
                session = payload.get("session") or "web"
                if not msg:
                    return self._json({"error": "empty message"}, 400)
                events = []
                reply = agent.chat(msg, session=session,
                                   on_event=lambda e: events.append({"kind": e.kind, "data": e.data}))
                return self._json({"reply": reply, "events": events})

            return self._json({"error": "not found"}, 404)

    return Handler


PAGE = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hismes Agent</title><style>
:root{--bg:#0d1117;--panel:#161b22;--bd:#30363d;--fg:#e6edf3;--acc:#58a6ff;--mut:#8b949e}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg)}
header{padding:14px 20px;border-bottom:1px solid var(--bd);display:flex;align-items:center;gap:12px}
header h1{font-size:18px;margin:0}header .pill{font-size:12px;color:var(--mut);border:1px solid var(--bd);padding:2px 8px;border-radius:12px}
.wrap{display:grid;grid-template-columns:1fr 320px;gap:16px;padding:16px;max-width:1100px;margin:0 auto}
.panel{background:var(--panel);border:1px solid var(--bd);border-radius:10px;padding:14px}
#log{height:56vh;overflow:auto;display:flex;flex-direction:column;gap:10px}
.msg{padding:8px 12px;border-radius:10px;max-width:85%}
.user{background:#1f6feb33;align-self:flex-end}.bot{background:#23863633;align-self:flex-start}
.evt{font-size:12px;color:var(--mut);font-family:ui-monospace,monospace;align-self:flex-start}
.row{display:flex;gap:8px;margin-top:10px}input,button{font:inherit}
#inp{flex:1;background:#0d1117;border:1px solid var(--bd);color:var(--fg);border-radius:8px;padding:10px}
button{background:var(--acc);color:#04101f;border:0;border-radius:8px;padding:10px 16px;cursor:pointer;font-weight:600}
h3{margin:.2em 0 .6em;font-size:13px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
.list{font-size:13px}.list div{padding:3px 0;border-bottom:1px solid var(--bd)}
small{color:var(--mut)}
</style></head><body>
<header><h1>⚡ Hismes Agent</h1><span class="pill" id="prov">…</span></header>
<div class="wrap">
  <div class="panel">
    <div id="log"></div>
    <div class="row"><input id="inp" placeholder="Nhắn cho Hismes…" autofocus>
      <button onclick="send()">Gửi</button></div>
  </div>
  <div>
    <div class="panel"><h3>Tìm trong hội thoại</h3>
      <div class="row" style="margin-top:0"><input id="sq" placeholder="từ khóa…">
        <button onclick="search()">Tìm</button></div>
      <div class="list" id="results" style="margin-top:8px"></div></div>
    <div class="panel" style="margin-top:16px"><h3>Thống kê</h3><div class="list" id="stats">…</div></div>
    <div class="panel" style="margin-top:16px"><h3>Skills</h3><div class="list" id="skills"></div></div>
    <div class="panel" style="margin-top:16px"><h3>Memory graph
      <button onclick="loadGraph()" style="float:right;padding:2px 8px;font-size:11px">vẽ</button></h3>
      <svg id="graph" viewBox="0 0 280 220" style="width:100%;height:220px"></svg></div>
    <div class="panel" style="margin-top:16px"><h3>Tools</h3><div class="list" id="tools"></div></div>
  </div>
</div>
<script>
const $=s=>document.querySelector(s);const log=$("#log");let session="web-"+Math.random().toString(36).slice(2,8);
let token=localStorage.getItem("hismes_token")||"";
const af=(u,o={})=>fetch(u,{...o,headers:{...(o.headers||{}),...(token?{"Authorization":"Bearer "+token}:{})}});
const withTok=u=>token?u+(u.includes("?")?"&":"?")+"token="+encodeURIComponent(token):u;
async function ensureAuth(){let r=await af("/api/stats");if(r.status===401){
  token=prompt("Nhập web token (HISMES_WEB_TOKEN):")||"";localStorage.setItem("hismes_token",token);}}
function add(cls,txt){const d=document.createElement("div");d.className="msg "+cls;d.textContent=txt;log.appendChild(d);log.scrollTop=log.scrollHeight}
function addEvt(txt){const d=document.createElement("div");d.className="evt";d.textContent=txt;log.appendChild(d);log.scrollTop=log.scrollHeight}
function send(){const v=$("#inp").value.trim();if(!v)return;$("#inp").value="";add("user",v);
  const url=withTok("/api/chat/stream?message="+encodeURIComponent(v)+"&session="+encodeURIComponent(session));
  const es=new EventSource(url);let bubble=null;
  es.addEventListener("token",ev=>{const t=JSON.parse(ev.data).text;
    if(!bubble){bubble=document.createElement("div");bubble.className="msg bot";log.appendChild(bubble)}
    bubble.textContent+=t;log.scrollTop=log.scrollHeight});
  es.addEventListener("event",ev=>{const e=JSON.parse(ev.data);bubble=null;
    if(e.kind==="tool_call")addEvt("🔧 "+e.data.name+"("+JSON.stringify(e.data.arguments)+")");
    else if(e.kind==="tool_result")addEvt("↳ "+JSON.stringify(e.data.output).slice(0,160))});
  es.addEventListener("reply",ev=>{const r=JSON.parse(ev.data).reply;
    if(!bubble&&r)add("bot",r);es.close();refresh()});
  es.addEventListener("error",ev=>{try{add("bot","Lỗi: "+JSON.parse(ev.data).error)}catch(_){}es.close()})}
async function search(){const q=$("#sq").value.trim();if(!q)return;
  const r=await(await af("/api/search?q="+encodeURIComponent(q))).json();
  $("#results").innerHTML=r.map(x=>`<div><small>${x.role}</small> ${(x.content||"").slice(0,90)}</div>`).join("")||"<small>không thấy</small>"}
$("#inp").addEventListener("keydown",e=>{if(e.key==="Enter")send()});
$("#sq").addEventListener("keydown",e=>{if(e.key==="Enter")search()});
async function refresh(){const s=await(await af("/api/stats")).json();if(!s||s.error)return;
  $("#prov").textContent=s.provider+" · "+s.model;
  $("#stats").innerHTML=`<div>Tools: <b>${s.tools}</b></div><div>Skills: <b>${s.skills}</b></div>
    <div>Memories: <b>${s.memory.memories}</b></div><div>Messages: <b>${s.memory.messages}</b></div>
    <div>FTS5: <b>${s.memory.fts5}</b></div>`;
  const sk=await(await af("/api/skills")).json();$("#skills").innerHTML=sk.map(x=>`<div>${x.name} <small>${x.description}</small></div>`).join("")||"<small>chưa có</small>";
  const tl=await(await af("/api/tools")).json();$("#tools").innerHTML=tl.map(x=>`<div>${x.name}</div>`).join("")}
async function loadGraph(){const g=await(await af("/api/graph")).json();const svg=$("#graph");
  const N=g.nodes.length;if(!N){svg.innerHTML='<text x="10" y="20" fill="#8b949e">chưa có memory</text>';return}
  const cx=140,cy=110,R=90,pos={};let s="";
  g.nodes.forEach((n,i)=>{const a=2*Math.PI*i/N;pos[n.id]=[cx+R*Math.cos(a),cy+R*Math.sin(a)]});
  g.edges.forEach(e=>{const A=pos[e.src],B=pos[e.dst];if(A&&B)s+=`<line x1="${A[0]}" y1="${A[1]}" x2="${B[0]}" y2="${B[1]}" stroke="#30363d"/>`});
  g.nodes.forEach(n=>{const[x,y]=pos[n.id];s+=`<circle cx="${x}" cy="${y}" r="5" fill="#58a6ff"><title>${(n.label||"").replace(/"/g,"")}</title></circle>`});
  svg.innerHTML=s}
(async()=>{await ensureAuth();refresh();})();
add("bot","Xin chào! Mình là Hismes. Hỏi mình bất cứ điều gì, hoặc bảo mình 'ghi nhớ ...'");
</script></body></html>"""


def serve(agent, port: int = DEFAULT_PORT, host: str = "127.0.0.1",
          auth_token: str | None = None):
    httpd = ThreadingHTTPServer((host, port), make_handler(agent, auth_token))
    lock = " 🔒auth" if auth_token else ""
    print(f"[Hismes] Web dashboard → http://{host}:{port}{lock}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Hismes] Dừng dashboard.")
        httpd.shutdown()


if __name__ == "__main__":
    import os
    import sys
    from ..agent.core import Agent
    from ..config import Config
    p = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    host = os.getenv("HISMES_HOST", "127.0.0.1")  # đặt 0.0.0.0 trong container
    serve(Agent(config=Config.load()), port=p, host=host,
          auth_token=os.getenv("HISMES_WEB_TOKEN") or None)
