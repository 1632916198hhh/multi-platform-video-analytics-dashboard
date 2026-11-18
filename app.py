import csv
from contextlib import contextmanager
import io
import json
import sqlite3
import shutil
import subprocess
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)
DB = DATA / 'dashboard.db'
FIELDS = ['platform', 'account', 'post_id', 'title', 'published_at', 'captured_at', 'views', 'likes', 'comments', 'collects', 'shares', 'url', 'work_group']
METRICS = ['views', 'likes', 'comments', 'collects', 'shares']
PLATFORMS = ['抖音', '视频号', '小红书']
CREATOR_URLS = {'抖音': 'https://creator.douyin.com/creator-micro/home', '视频号': 'https://channels.weixin.qq.com/', '小红书': 'https://creator.xiaohongshu.com/'}
SYNC = {'running': False, 'message': '等待更新', 'results': {}}
LOCK = threading.Lock()

def load_reference_data():
    """Import recorded snapshots from the isolated copy of the reference project."""
    source = ROOT / 'reference' / 'data' / 'videos.db'
    if not source.exists(): return
    codes = {'douyin': '抖音', 'xhs': '小红书', 'channels': '视频号'}
    with sqlite3.connect(f'{source.as_uri()}?mode=ro', uri=True) as ref, connect() as dest:
        ref.row_factory = sqlite3.Row
        for r in ref.execute('SELECT p.platform,p.post_id,p.title,p.post_time,s.fetched_at,s.views,s.likes,s.comments,s.collects,s.shares FROM posts p JOIN snapshots s ON p.platform=s.platform AND p.post_id=s.post_id'):
            def date(ms): return datetime.fromtimestamp(ms / 1000).isoformat(timespec='seconds')
            def number(v): return int(v) if v is not None and v >= 0 and float(v).is_integer() else None
            if r['platform'] not in codes or not r['post_time'] or not r['fetched_at']: continue
            vals = (codes[r['platform']], '已登录账号', str(r['post_id']), r['title'] or '未命名作品', date(r['post_time']), date(r['fetched_at']), *(number(r[k]) for k in METRICS), '', '')
            dest.execute(f"INSERT OR IGNORE INTO snapshots ({','.join(FIELDS)}) VALUES ({','.join('?' for _ in FIELDS)})", vals)

def synchronize():
    import importlib.util
    try:
        ego = shutil.which('ego-browser')
        if not ego: raise RuntimeError('未找到 ego-browser，请先安装并完成设置')
        base = ROOT / 'reference'
        spec = importlib.util.spec_from_file_location('reference_ingest', base / 'ingest.py')
        ingest = importlib.util.module_from_spec(spec); spec.loader.exec_module(ingest)
        for name, file, fn in [('抖音','fetch_douyin.mjs','ingest_douyin'), ('小红书','fetch.mjs','ingest_xhs'), ('视频号','fetch_channels.mjs','ingest_channels')]:
            SYNC['message'] = f'正在更新{name}，请保持 ego lite 打开'
            taskname = 'dashboard-sync-' + str(time.time_ns())
            script = (base / file).read_text(encoding='utf-8').replace('taskSpace("multi-platform video data")', 'taskSpace(' + json.dumps(taskname) + ')')
            script = script.replace('const task = await taskSpace(', 'task = await taskSpace(').replace('await task.finish({ keep: [] });', '')
            code = 'const ROOT = ' + json.dumps(base.as_posix() + '/') + ';\nlet task;\ntry {\n' + script + '\n} finally { if (task) await task.finish({ keep: [] }); }\n'
            try:
                result = subprocess.run([ego, 'nodejs'], input=code.encode('utf-8'), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=900)
                if result.returncode: raise RuntimeError('读取失败，请检查登录状态或平台页面是否改版')
                with sqlite3.connect(ingest.DB) as c:
                    ingest.migrate(c); c.executescript(ingest.SCHEMA); getattr(ingest, fn)(c)
                load_reference_data()
                if name == '抖音':
                    manifest = json.loads((base / 'data' / 'raw' / 'douyin' / '_list.json').read_text(encoding='utf-8'))
                    SYNC['results'][name] = f"更新完成，已核对 {len(manifest['items'])}/{manifest['total']} 条作品"
                else:
                    SYNC['results'][name] = '已读取近期第一页，历史及分页尚未完成'
            except (RuntimeError, subprocess.TimeoutExpired, sqlite3.Error, ValueError, KeyError) as e:
                SYNC['results'][name] = str(e) or '更新超时'
    except Exception as e:
        SYNC['message'] = str(e)
    finally:
        if SYNC['results']: SYNC['message'] = '更新结束，请查看各平台结果；表格显示最近成功获取的数据'
        SYNC['running'] = False

@contextmanager
def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()

def init():
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS accounts (platform TEXT PRIMARY KEY, name TEXT, url TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS snapshots (id INTEGER PRIMARY KEY, platform TEXT NOT NULL, account TEXT NOT NULL, post_id TEXT NOT NULL, title TEXT NOT NULL, published_at TEXT NOT NULL, captured_at TEXT NOT NULL, views INTEGER, likes INTEGER, comments INTEGER, collects INTEGER, shares INTEGER, url TEXT, work_group TEXT, UNIQUE(platform, account, post_id, captured_at));''')

def validate(row):
    row = {k: str(row.get(k) or '').strip() for k in FIELDS}
    for key in ['platform', 'account', 'post_id', 'title', 'published_at', 'captured_at']:
        if not row[key]: raise ValueError(f'{key} 不能为空')
    if row['platform'] not in PLATFORMS: raise ValueError('平台只能是抖音、视频号或小红书')
    for k in ['published_at', 'captured_at']:
        try: datetime.fromisoformat(row[k])
        except ValueError: raise ValueError(f'{k} 日期格式应为 YYYY-MM-DD 或 YYYY-MM-DDTHH:MM')
    for k in METRICS:
        if row[k] == '': row[k] = None
        elif row[k].isdigit(): row[k] = int(row[k])
        else: raise ValueError(f'{k} 必须是非负整数或留空')
    if row['url'] and (urlparse(row['url']).scheme not in ('http', 'https') or not urlparse(row['url']).netloc): raise ValueError('作品链接须以 http:// 或 https:// 开头')
    return row

class Handler(BaseHTTPRequestHandler):
    def respond(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', 'application/json; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == '/api/data':
            with connect() as c:
                self.respond(200, {'snapshots': [dict(x) for x in c.execute('SELECT * FROM snapshots ORDER BY captured_at DESC, id DESC')], 'sync': SYNC.copy()})
        elif self.path == '/':
            content = (ROOT / 'index.html').read_bytes(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(content))); self.end_headers(); self.wfile.write(content)
        elif self.path == '/template.csv':
            out = io.StringIO(newline=''); writer = csv.writer(out); writer.writerow(FIELDS); writer.writerow(['抖音','示例账号','example-001','示例作品','2026-11-01','2026-11-17T10:00','1000','80','12','20','5','https://example.com/video','作品A'])
            content = ('\ufeff' + out.getvalue()).encode('utf-8'); self.send_response(200); self.send_header('Content-Type','text/csv; charset=utf-8'); self.send_header('Content-Disposition','attachment; filename="template.csv"'); self.end_headers(); self.wfile.write(content)
        else: self.send_error(404)
    def do_POST(self):
        try:
            origin = self.headers.get('Origin')
            if origin and origin not in ('http://127.0.0.1:8766', 'http://localhost:8766'):
                raise ValueError('请求来源无效')
            if int(self.headers.get('Content-Length', 0)) > 2_000_000: raise ValueError('文件过大，请控制在 2 MB 以内')
            obj = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            if self.path == '/api/sync':
                with LOCK:
                    if not SYNC['running']:
                        SYNC.update(running=True, message='开始更新', results={})
                        threading.Thread(target=synchronize, daemon=True).start()
                self.respond(200, {'ok': True})
            elif self.path == '/api/open':
                platform = obj.get('platform')
                if platform not in CREATOR_URLS: raise ValueError('平台无效')
                ego = shutil.which('ego-browser')
                if not ego: raise ValueError('未找到 ego-browser，请安装 ego lite 并完成首次设置')
                script = 'const task = await taskSpace(' + json.dumps('dashboard-' + str(datetime.now().timestamp())) + '); const page = task.page("p1"); try { await page.goto(' + json.dumps(CREATOR_URLS[platform]) + '); } catch (e) { console.log("页面正在加载，请稍候"); } await task.handOff();'
                process = subprocess.Popen([ego, 'nodejs'], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                process.stdin.write(script.encode('utf-8')); process.stdin.close()
                self.respond(200, {'ok': True})
            elif self.path == '/api/import':
                rows = obj.get('rows', [])
                if not rows or len(rows) > 10000: raise ValueError('请提供 1 至 10000 条数据')
                valid = []
                for i, row in enumerate(rows, 1):
                    try: valid.append(validate(row))
                    except ValueError as e: raise ValueError(f'第 {i} 条：{e}')
                with connect() as c:
                    inserted = 0
                    for row in valid:
                        cur = c.execute(f"INSERT OR IGNORE INTO snapshots ({','.join(FIELDS)}) VALUES ({','.join('?' for _ in FIELDS)})", [row[k] for k in FIELDS]); inserted += cur.rowcount
                self.respond(200, {'inserted':inserted, 'duplicates':len(valid)-inserted})
            else: self.send_error(404)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e: self.respond(400, {'error':str(e)})

if __name__ == '__main__':
    init()
    load_reference_data()
    server = ThreadingHTTPServer(('127.0.0.1', 8766), Handler)
    SYNC.update(running=True, message='正在准备自动更新', results={})
    threading.Thread(target=synchronize, daemon=True).start()
    print('看板已启动：http://127.0.0.1:8766 ；关闭此窗口即可停止。', flush=True)
    webbrowser.open('http://127.0.0.1:8766')
    server.serve_forever()
