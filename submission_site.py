# -*- coding: utf-8 -*-
"""
Dream AI OS — 投稿网站（零依赖，Python 标准库实现）
- 首页 / ：梦境投稿表单
- /admin ：投稿看板（列表）
- POST /api/submit ：写入 dreams + consents（status=SUBMITTED）
- GET  /api/list   ：返回投稿列表 JSON
数据落入项目 SQLite：db/dream_os.db（与流水线共用）
"""
import os, sys, json, sqlite3, uuid, random, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(ROOT, "db")
sys.path.insert(0, DB_DIR)
import init_db  # noqa: E402

# 数据库路径：默认放在项目 db/ 下；部署到 Render 等 PaaS 时可设 DREAM_DB_PATH 指向持久盘（如 /data/dream_os.db），避免重启丢数据
DB_PATH = os.environ.get("DREAM_DB_PATH", os.path.join(DB_DIR, "dream_os.db"))
# 端口：本地默认 8777；部署到 PaaS（Render/Railway）时由平台注入 PORT
PORT = int(os.environ.get("PORT", 8777))
# 持久化：设置 DATABASE_URL（如 Supabase/Neon 免费 Postgres）时使用 Postgres，否则回退本地 SQLite
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
DB_KIND = "postgres" if DATABASE_URL else "sqlite"
CONSENT_VERSION = "v1"

# ---------------- 数据库 ----------------
# Postgres 建表语句（字段与 SQLite 版对齐，title 直接建列）
PG_SCHEMA_SQL = [
    """CREATE TABLE IF NOT EXISTS dreams (
        id            TEXT PRIMARY KEY,
        dream_code    TEXT UNIQUE NOT NULL,
        user_id       TEXT,
        title         TEXT,
        dream_text    TEXT NOT NULL,
        status        TEXT NOT NULL DEFAULT 'SUBMITTED',
        risk_level    TEXT,
        created_at    TEXT NOT NULL DEFAULT to_char(now(),'YYYY-MM-DD HH24:MI:SS'),
        updated_at    TEXT NOT NULL DEFAULT to_char(now(),'YYYY-MM-DD HH24:MI:SS'),
        deleted_at    TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS consents (
        id                TEXT PRIMARY KEY,
        dream_id          TEXT NOT NULL REFERENCES dreams(id) ON DELETE CASCADE,
        public_consent    INTEGER NOT NULL DEFAULT 0,
        ai_consent        INTEGER NOT NULL DEFAULT 0,
        commercial_consent INTEGER NOT NULL DEFAULT 0,
        consent_version   TEXT NOT NULL,
        consented_at      TEXT NOT NULL DEFAULT to_char(now(),'YYYY-MM-DD HH24:MI:SS')
    )""",
    "CREATE INDEX IF NOT EXISTS idx_dreams_code ON dreams(dream_code)",
]

def get_conn():
    if DB_KIND == "postgres":
        import psycopg2
        return psycopg2.connect(DATABASE_URL)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def _ph(sql):
    """占位符适配：sqlite 用 ?，Postgres 用 %s"""
    return sql.replace("?", "%s") if DB_KIND == "postgres" else sql

def _execute(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(_ph(sql), params)
        conn.commit()
        return cur
    finally:
        conn.close()

def _fetchall(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(_ph(sql), params)
        return cur.fetchall()
    finally:
        conn.close()

def ensure_schema():
    if DB_KIND == "postgres":
        conn = get_conn()
        try:
            cur = conn.cursor()
            for stmt in PG_SCHEMA_SQL:
                cur.execute(stmt)
            conn.commit()
        finally:
            conn.close()
        return
    # SQLite 路径
    init_db.init_db(DB_PATH)
    conn = get_conn()
    try:
        conn.execute("ALTER TABLE dreams ADD COLUMN title TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # 列已存在
    conn.close()

def submit_dream(data):
    content = (data.get("content") or "").strip()
    if not content:
        raise ValueError("梦境内容不能为空")
    title = (data.get("title") or "").strip() or None
    nickname = (data.get("nickname") or "").strip() or "anonymous"
    dream_id = uuid.uuid4().hex
    now = datetime.datetime.now()
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    dream_code = "DREAM-" + now.strftime("%Y%m%d-%H%M%S") + "-" + "".join(random.choices("0123456789", k=4))
    _execute(
        "INSERT INTO dreams (id, dream_code, user_id, title, dream_text, status, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (dream_id, dream_code, nickname, title, content, "SUBMITTED", stamp, stamp),
    )
    _execute(
        "INSERT INTO consents (id, dream_id, public_consent, ai_consent, commercial_consent, consent_version, consented_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (uuid.uuid4().hex, dream_id,
         1 if data.get("consent_public") else 0,
         1 if data.get("consent_ai") else 0,
         1 if data.get("consent_commercial") else 0,
         CONSENT_VERSION, stamp),
    )
    return dream_code

def list_dreams():
    rows = _fetchall(
        "SELECT d.dream_code, d.user_id, d.title, d.dream_text, d.status, d.created_at, "
        "c.public_consent, c.ai_consent, c.commercial_consent "
        "FROM dreams d LEFT JOIN consents c ON c.dream_id=d.id "
        "WHERE d.deleted_at IS NULL ORDER BY d.created_at DESC LIMIT 200"
    )
    out = []
    for r in rows:
        out.append({
            "dream_code": r[0], "user_id": r[1], "title": r[2],
            "dream_text": r[3], "status": r[4], "created_at": r[5],
            "consent_public": bool(r[6]), "consent_ai": bool(r[7]), "consent_commercial": bool(r[8]),
        })
    return out

# ---------------- 页面 ----------------
INDEX_HTML = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>梦境投稿 · Dream AI OS</title>
<style>
  :root{ --teal:#3fd0c9; --orange:#ff9a3c; --bg:#070b14; }
  *{ box-sizing:border-box; }
  body{ margin:0; font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
        background:radial-gradient(1200px 800px at 70% -10%, #15324a 0%, #070b14 55%) , #070b14;
        color:#e8eef6; min-height:100vh; }
  header{ display:flex; justify-content:space-between; align-items:center; padding:18px 28px;
          border-bottom:1px solid rgba(255,255,255,.08); }
  .logo{ font-weight:700; letter-spacing:.5px; }
  .logo span{ color:var(--teal); }
  nav a{ color:#cfe; text-decoration:none; font-size:14px; padding:8px 14px; border:1px solid rgba(255,255,255,.15);
         border-radius:999px; }
  nav a:hover{ border-color:var(--teal); }
  .wrap{ max-width:760px; margin:0 auto; padding:40px 20px 80px; }
  h1{ font-size:30px; margin:6px 0 4px; }
  h1 b{ color:var(--orange); }
  .sub{ color:#9fb0c3; margin:0 0 28px; }
  form{ background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.1);
        border-radius:18px; padding:24px; backdrop-filter:blur(6px); }
  label{ display:block; font-size:13px; color:#bcd; margin:14px 0 6px; }
  input[type=text], textarea{ width:100%; background:#0c1322; border:1px solid rgba(255,255,255,.14);
        color:#eaf2fb; border-radius:10px; padding:12px 14px; font-size:15px; font-family:inherit; }
  textarea{ min-height:150px; resize:vertical; line-height:1.6; }
  input:focus, textarea:focus{ outline:none; border-color:var(--teal); box-shadow:0 0 0 3px rgba(63,208,201,.18); }
  fieldset{ border:1px solid rgba(255,255,255,.12); border-radius:12px; margin-top:18px; padding:12px 16px; }
  legend{ color:#bcd; font-size:13px; padding:0 6px; }
  .chk{ display:flex; align-items:center; gap:10px; margin:8px 0; color:#dce6f1; font-size:14px; }
  .chk input{ width:18px; height:18px; accent-color:var(--teal); }
  button{ margin-top:22px; width:100%; padding:14px; font-size:16px; font-weight:700; cursor:pointer;
          color:#06121a; background:linear-gradient(90deg,var(--teal),var(--orange)); border:0; border-radius:12px; }
  button:hover{ filter:brightness(1.07); }
  #result{ margin-top:18px; font-size:14px; }
  .ok{ background:rgba(63,208,201,.12); border:1px solid rgba(63,208,201,.4); border-radius:12px; padding:14px 16px; }
  .ok code{ color:var(--orange); font-size:16px; }
  .err{ background:rgba(255,80,80,.12); border:1px solid rgba(255,80,80,.4); border-radius:12px; padding:12px 14px; }
  .ok a{ color:var(--teal); }
</style>
</head>
<body>
<header>
  <div class="logo">🌌 Dream <span>AI OS</span></div>
  <nav><a href="/admin">投稿看板 →</a></nav>
</header>
<div class="wrap">
  <h1>投稿你的<b>梦境</b></h1>
  <p class="sub">把你做的梦交给我们，AI 把它做成电影感短片。</p>
  <form id="f">
    <label>梦境标题（可选）</label>
    <input type="text" name="title" placeholder="例如：末日孤杆上的六级">
    <label>梦境内容 *</label>
    <textarea name="content" required placeholder="描述你的梦，越具体、越有画面感越好…&#10;例如：一个女生坐在特别高的杆子上，风雨很大，远处是被淹没的城市…"></textarea>
    <label>昵称（可选）</label>
    <input type="text" name="nickname" placeholder="留空则匿名">
    <fieldset>
      <legend>授权（投稿即代表同意《投稿条款》）</legend>
      <label class="chk"><input type="checkbox" name="consent_public" checked> 允许公开展示该梦境</label>
      <label class="chk"><input type="checkbox" name="consent_ai" checked> 允许 AI 进行二次创作 / 生成视频</label>
      <label class="chk"><input type="checkbox" name="consent_commercial"> 允许商业使用</label>
    </fieldset>
    <button type="submit">提交梦境</button>
  </form>
  <div id="result"></div>
</div>
<script>
const form = document.getElementById('f');
const result = document.getElementById('result');
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const fd = new FormData(form);
  const payload = {
    title: fd.get('title'),
    content: fd.get('content'),
    nickname: fd.get('nickname'),
    consent_public: fd.get('consent_public') === 'on',
    consent_ai: fd.get('consent_ai') === 'on',
    consent_commercial: fd.get('consent_commercial') === 'on'
  };
  result.innerHTML = '提交中…';
  try {
    const r = await fetch('/api/submit', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify(payload)
    });
    const j = await r.json();
    if (j.ok) {
      result.innerHTML = '<div class="ok">✅ 投稿成功！梦境编号 <code>'+j.dream_code+'</code><br>'+
        '你的梦已进入流水线等待审核。 <a href="/admin">前往看板查看 →</a></div>';
      form.reset();
    } else {
      result.innerHTML = '<div class="err">❌ '+ (j.error||'提交失败') +'</div>';
    }
  } catch(err) {
    result.innerHTML = '<div class="err">❌ 网络错误：'+ err +'</div>';
  }
});
</script>
</body>
</html>"""

ADMIN_HTML = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>投稿看板 · Dream AI OS</title>
<style>
  :root{ --teal:#3fd0c9; --orange:#ff9a3c; --bg:#070b14; }
  *{ box-sizing:border-box; }
  body{ margin:0; font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;
        background:radial-gradient(1200px 800px at 20% -10%, #15324a 0%, #070b14 55%), #070b14;
        color:#e8eef6; min-height:100vh; }
  header{ display:flex; justify-content:space-between; align-items:center; padding:18px 28px;
          border-bottom:1px solid rgba(255,255,255,.08); }
  .logo{ font-weight:700; } .logo span{ color:var(--teal); }
  nav a{ color:#cfe; text-decoration:none; font-size:14px; padding:8px 14px; border:1px solid rgba(255,255,255,.15);
         border-radius:999px; }
  nav a:hover{ border-color:var(--teal); }
  .wrap{ max-width:960px; margin:0 auto; padding:32px 20px 80px; }
  h1{ font-size:26px; }
  .meta{ color:#9fb0c3; font-size:13px; margin-bottom:20px; }
  .grid{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:16px; }
  .card{ background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.1); border-radius:14px; padding:16px; }
  .code{ color:var(--orange); font-size:13px; font-family:ui-monospace,monospace; }
  .title{ font-weight:700; font-size:16px; margin:6px 0; }
  .text{ color:#c7d3e0; font-size:14px; line-height:1.6; max-height:120px; overflow:hidden; }
  .row{ display:flex; justify-content:space-between; align-items:center; margin-top:10px; font-size:12px; color:#9fb0c3; }
  .badge{ padding:3px 10px; border-radius:999px; background:rgba(63,208,201,.15); color:var(--teal); border:1px solid rgba(63,208,201,.35); }
  .tags span{ display:inline-block; margin-left:6px; padding:2px 8px; border-radius:6px; background:rgba(255,255,255,.08); font-size:11px; }
  .empty{ color:#9fb0c3; padding:40px; text-align:center; }
</style>
</head>
<body>
<header>
  <div class="logo">🌌 Dream <span>AI OS</span> · 投稿看板</div>
  <nav><a href="/">+ 去投稿</a></nav>
</header>
<div class="wrap">
  <h1>投稿列表 <button id="refresh" style="font-size:13px;padding:4px 12px;border:1px solid rgba(255,255,255,.2);background:transparent;color:#cfe;border-radius:999px;cursor:pointer;vertical-align:middle;">立即刷新</button></h1>
  <div class="meta" id="meta">加载中…</div>
  <div class="grid" id="grid"></div>
</div>
<script>
async function load(){
  try{
    const r = await fetch('/api/list');
    const list = await r.json();
    document.getElementById('meta').textContent = '共 '+list.length+' 条投稿 · 自动更新于 '+new Date().toLocaleTimeString();
    const grid = document.getElementById('grid');
    if(!list.length){ grid.innerHTML = '<div class="empty">还没有投稿，去首页投一个吧。</div>'; return; }
    grid.innerHTML = list.map(d => {
      const tags = [];
      if(d.consent_public) tags.push('公开');
      if(d.consent_ai) tags.push('AI创作');
      if(d.consent_commercial) tags.push('商业');
      const title = d.title ? d.title : '（无标题）';
      return '<div class="card">'+
        '<div class="code">'+d.dream_code+'</div>'+
        '<div class="title">'+title+'</div>'+
        '<div class="text">'+d.dream_text.replace(/</g,'&lt;')+'</div>'+
        '<div class="row"><span>'+d.user_id+' · '+d.created_at+'</span><span class="badge">'+d.status+'</span></div>'+
        '<div class="tags">'+tags.map(t=>'<span>'+t+'</span>').join('')+'</div>'+
        '</div>';
    }).join('');
  }catch(e){ document.getElementById('meta').textContent = '加载失败：'+e; }
}
load();
setInterval(load, 8000);
document.getElementById('refresh').addEventListener('click', load);
</script>
</body>
</html>"""

# ---------------- 服务器 ----------------
class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = urlparse(self.path).path
        if p in ("/", "/index.html"):
            self._send(200, INDEX_HTML, "text/html; charset=utf-8")
        elif p in ("/admin", "/admin.html"):
            self._send(200, ADMIN_HTML, "text/html; charset=utf-8")
        elif p == "/api/list":
            self._send(200, json.dumps(list_dreams(), ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}, ensure_ascii=False))

    def do_POST(self):
        p = urlparse(self.path).path
        if p == "/api/submit":
            try:
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length)
                data = json.loads(raw.decode("utf-8"))
                code = submit_dream(data)
                self._send(200, json.dumps({"ok": True, "dream_code": code}, ensure_ascii=False))
            except ValueError as e:
                self._send(400, json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}, ensure_ascii=False))

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    ensure_schema()
    print(f"[投稿站] 监听:   0.0.0.0:{PORT}")
    print(f"[投稿站] 首页:   http://localhost:{PORT}/")
    print(f"[投稿站] 看板:   http://localhost:{PORT}/admin")
    print(f"[投稿站] 数据库: {DB_PATH}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
