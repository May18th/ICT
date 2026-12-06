"""Competition presentation for the local portal; business routing is unchanged."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .web_demo import route as original_route

_VIEWS = {
    "/": "portal", "/show": "show", "/workbench": "workbench", "/map2d": "map",
    "/data": "data", "/limits": "limits", "/evolution": "evolution",
    "/feedback": "feedback", "/review": "review",
}

_HERO = r"""<section class="case-lead" aria-label="演示入口">
  <div class="case-copy">
    <p class="case-index">循光筑境团队 <span>华为 ICT · 赛题 3</span></p>
    <h1>城市内涝<br>应急决策工作台</h1>
    <p class="case-summary">面向城市内涝的跨部门处置推演。支持研判处置优先级、核验台账依据，并记录人工复核意见。</p>
    <div class="case-actions"><a class="case-primary" href="/show">启动场景演示 <span aria-hidden="true">→</span></a><a href="/workbench">进入证据工作台 <span aria-hidden="true">↗</span></a></div>
    <p class="case-scope">底图采用真实路网；工单、设施与处置结果用于模拟演练，不作为实时监测或调度依据。</p>
  </div>
  <aside class="case-sheet" aria-label="模拟处置流程">
    <div class="case-sheet-top"><span>操作流程</span><span>模拟场景</span></div>
    <h2>处置推演与人工复核</h2>
    <ol>
      <li><a href="/map2d"><span>01</span><b>查看态势回放</b><small>积水变化、交通管制与泵站调度</small><i aria-hidden="true">↗</i></a></li>
      <li><a href="/workbench"><span>02</span><b>核验处置依据</b><small>定位台账原文及版本</small><i aria-hidden="true">↗</i></a></li>
      <li><a href="/review"><span>03</span><b>进入方案评审</b><small>记录评分及修正意见</small><i aria-hidden="true">↗</i></a></li>
    </ol>
    <div class="case-sheet-foot"><a href="/data">数据来源</a><a href="/limits">能力边界</a><a href="/evolution">策略进化</a><a href="/feedback">处置反馈</a><a href="/status">自检</a></div>
  </aside>
</section>"""
_STYLE = r"""/* Local competition portal: clear routes, one action and quiet data surfaces. */
html[data-ict-view] {
  --ct-paper:#f5f4ed;--ct-white:#fffef9;--ct-ink:#212d2a;--ct-muted:#4e5d57;
  --ct-line:#cfD4ca;--ct-green:#174a42;--ct-wash:#e8eee6;--ct-brass:#805015;
  --ct-space:clamp(16px,4vw,64px);
}
html[data-ict-view] body {background:var(--ct-paper);color:var(--ct-ink)}
html[data-ict-view] :where(a,button,input,textarea,select,summary):focus-visible {
  outline:2px solid #985915;outline-offset:3px
}
html[data-ict-view] :where(.panel,.card,.block,.stats,.table-scroll,.purpose,.judge,.metric,.item,.kpi-card) {box-shadow:none}
html[data-ict-view] .flow-nav {
  background:var(--ct-white);border-color:var(--ct-line);border-radius:0;
  padding-block:0;gap:0;max-width:100%;flex-wrap:wrap
}
html[data-ict-view] .flow-nav a {
  color:var(--ct-muted);background:none;border:0;border-bottom:2px solid transparent;
  border-radius:0;min-height:42px;display:inline-flex;align-items:center;padding:0 13px
}
html[data-ict-view] .flow-nav a:hover {color:var(--ct-green);background:var(--ct-wash)}
html[data-ict-view] .flow-nav a[aria-current="page"] {
  color:var(--ct-green);border-bottom-color:var(--ct-green);font-weight:700;background:none
}
html[data-ict-view] :where(th,td,.kv,.fver,.score,.v,.num) {font-variant-numeric:tabular-nums}
html[data-ict-view="portal"] body>main,html[data-ict-view="portal"] body>footer {
  max-width:1360px;margin-inline:auto;padding-inline:var(--ct-space)
}
html[data-ict-view="portal"] #statusbar {
  padding-inline:var(--ct-space);background:var(--ct-white);border-color:var(--ct-line);
  color:var(--ct-muted);gap:6px 16px
}
html[data-ict-view="portal"] #statusbar .right {color:var(--ct-muted)}
.case-lead {
  max-width:1360px;margin:auto;display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);
  align-items:center;gap:clamp(28px,5vw,76px);padding:clamp(34px,6vw,82px) var(--ct-space) clamp(34px,5vw,64px)
}
.case-index {display:flex;gap:12px;flex-wrap:wrap;color:var(--ct-green);font-size:13px;font-weight:700;margin:0 0 22px}
.case-index span {font-weight:500;color:var(--ct-muted);border-left:1px solid var(--ct-line);padding-left:12px}
.case-copy h1 {font-size:56px;line-height:1.14;letter-spacing:0;color:var(--ct-ink);margin:0 0 20px;font-weight:720}
.case-summary {max-width:32em;font-size:16px;color:var(--ct-muted);margin:0}
.case-actions {display:flex;align-items:center;gap:20px;flex-wrap:wrap;margin-top:26px}
.case-actions a {color:var(--ct-green);font-weight:650;display:inline-flex;gap:10px;align-items:center;min-height:44px}
.case-actions a.case-primary {background:var(--ct-green);color:white;border-radius:4px;padding:0 16px}
.case-actions a.case-primary:hover {background:#103c36;text-decoration:none}
.case-scope {max-width:43em;color:var(--ct-muted);font-size:12px;line-height:1.6;margin:22px 0 0}
.case-sheet {background:var(--ct-white);border:1px solid var(--ct-line);border-top:3px solid var(--ct-green);padding:22px 24px;color:var(--ct-ink);min-width:0}
.case-sheet-top {display:flex;gap:8px 20px;justify-content:space-between;flex-wrap:wrap;color:var(--ct-muted);font-size:12px}
.case-sheet-top span:first-child {color:var(--ct-brass);font-weight:700}
.case-sheet h2 {font-size:19px;font-weight:700;line-height:1.45;margin:14px 0 13px}
.case-sheet ol {margin:0;padding:0;list-style:none;border-top:1px solid var(--ct-line)}
.case-sheet li {border-bottom:1px solid var(--ct-line)}
.case-sheet li a {color:var(--ct-ink);display:grid;grid-template-columns:32px minmax(0,1fr) auto 16px;align-items:center;gap:8px;min-height:51px;text-decoration:none}
.case-sheet li a:hover {background:var(--ct-wash)}
.case-sheet li span,.case-sheet li i {font:12px ui-monospace,monospace;color:var(--ct-green)}
.case-sheet li small {font-size:12px;color:var(--ct-muted)}
.case-sheet-foot {display:flex;flex-wrap:wrap;gap:4px 14px;padding-top:13px}
.case-sheet-foot a {color:var(--ct-green);display:inline-flex;align-items:center;min-height:31px;font-size:12px;text-decoration:underline;text-underline-offset:4px}
html[data-ict-view="portal"] .asks {background:none;padding:0;border:0;margin:0 0 20px}
html[data-ict-view="portal"] .ask-grid {gap:0;border-block:1px solid var(--ct-line)}
html[data-ict-view="portal"] .ask {background:transparent;border:0;border-radius:0;padding:14px;min-height:78px;transition:none}
html[data-ict-view="portal"] .ask:not(:last-of-type) {border-inline-end:1px solid var(--ct-line)}
html[data-ict-view="portal"] .ask:hover {transform:none;background:var(--ct-wash)}
html[data-ict-view="portal"] .sub-links {display:none}
html[data-ict-view="portal"] :is(.card,.block) {min-height:0;background:transparent;border:0;border-top:1px solid var(--ct-line);border-radius:0;padding:15px 4px;transition:none}
html[data-ict-view="portal"] .card:hover {box-shadow:none;transform:none}
html[data-ict-view="portal"] .card .kicker {color:var(--ct-muted)}
html[data-ict-view="portal"] footer {color:var(--ct-muted)}
html[data-ict-view="workbench"] header,html[data-ict-view="workbench"] main,
html[data-ict-view="workbench"] .flow-nav {padding-inline:var(--ct-space)}
html[data-ict-view="workbench"] header {background:var(--ct-white);border-color:var(--ct-line);padding-block:14px}
html[data-ict-view="workbench"] header h1 {font-size:24px;color:var(--ct-ink)}
html[data-ict-view="workbench"] main>section.panel {background:var(--ct-white);border-color:var(--ct-line);border-radius:4px}
html[data-ict-view="workbench"] .switch,html[data-ict-view="workbench"] .tabs {background:var(--ct-white);border-color:var(--ct-line)}
html[data-ict-view="workbench"] .msg.ai {background:transparent;border:0;border-left:2px solid var(--ct-line);border-radius:0;color:var(--ct-ink);line-height:1.65}
html[data-ict-view="workbench"] .msg.user {background:var(--ct-wash);border-radius:4px;color:var(--ct-ink)}
html[data-ict-view="workbench"] :is(.sw,.ask,.tab) {border-radius:3px}
html[data-ict-view="workbench"] .ask {background:var(--ct-white);color:var(--ct-green);border-color:var(--ct-line)}
html[data-ict-view="workbench"] .ask:hover {background:var(--ct-wash)}
html[data-ict-view="workbench"] .send {background:var(--ct-green);color:white;border-radius:4px}
html[data-ict-view="show"] :is(#bar,#map-head,.panel-head),html[data-ict-view="map"] :is(header,#kpibar) {background:var(--ct-white)}
html[data-ict-view="show"] #stagewrap .panel,html[data-ict-view="map"] .kpi-card {border-color:var(--ct-line);border-radius:4px;box-shadow:none}
html[data-ict-view="show"] #start-btn {border-radius:4px;box-shadow:none;background:var(--ct-green);color:white}
html[data-ict-view="show"] #kick .card {border:1px solid var(--ct-line);border-top:3px solid var(--ct-green);box-shadow:none;border-radius:4px}
html[data-ict-view="map"] #kpibar {gap:0}
html[data-ict-view="map"] .kpi-card {border-radius:0;border-top:0;border-bottom:0}
html[data-ict-view="map"] #nowcard {box-shadow:none;border-radius:4px}
html[data-ict-view="map"] #play.primary {background:var(--ct-green);color:white;min-width:58px}
html:is([data-ict-view="data"],[data-ict-view="limits"],[data-ict-view="evolution"],[data-ict-view="feedback"],[data-ict-view="review"]) :is(h1,h2,h3) {
  color:var(--ct-ink);letter-spacing:0
}
html:is([data-ict-view="data"],[data-ict-view="limits"]) header {background:var(--ct-white);border-color:var(--ct-line)}
html[data-ict-view="data"] main>section,html[data-ict-view="limits"] :is(.g,.panel) {
  background:var(--ct-white);border-color:var(--ct-line);border-radius:4px;box-shadow:none
}
html[data-ict-view="data"] .purpose,html[data-ict-view="limits"] .judge {
  background:var(--ct-wash);border-color:var(--ct-line);border-radius:4px;box-shadow:none
}
html[data-ict-view="data"] .osm-prev {border-radius:4px}
html[data-ict-view="data"] :is(table,.ledgers)>* {overflow-wrap:anywhere}
html[data-ict-view="evolution"] .evolution-hero {
  border-radius:0;background:transparent;border:0;border-bottom:1px solid var(--ct-line);box-shadow:none
}
html[data-ict-view="evolution"] .evolution-hero .sub {color:var(--ct-muted)}
html[data-ict-view="evolution"] :is(.evolution-card,.metric,.vs-col) {background:var(--ct-white);border-color:var(--ct-line);border-radius:4px;box-shadow:none}
html[data-ict-view="evolution"] .outcome-result {background:var(--ct-green);border-radius:4px;box-shadow:none}
html[data-ict-view="evolution"] .outcome-result :is(h2,h3) {color:white}
html:is([data-ict-view="feedback"],[data-ict-view="review"]) :is(form,.stats,#hist) {
  background:var(--ct-white);border-color:var(--ct-line);border-radius:4px;box-shadow:none
}
html:is([data-ict-view="feedback"],[data-ict-view="review"]) :is(input,textarea,select) {max-width:100%;border-radius:3px}
html:is([data-ict-view="feedback"],[data-ict-view="review"]) button[type="submit"] {background:var(--ct-green);color:white;border-radius:4px}
@media(max-width:1040px) {
  .case-copy h1{font-size:45px}
  .case-sheet li a{grid-template-columns:26px minmax(0,1fr) 14px}
  .case-sheet li small{grid-column:2;grid-row:2;margin-top:-8px;padding-bottom:5px}
  .case-sheet li i{grid-column:3;grid-row:1}
}
@media(max-width:740px) {
  .case-lead{grid-template-columns:minmax(0,1fr);gap:24px;padding-block:27px}
  .case-copy h1{font-size:38px;margin-bottom:13px}
  .case-index{margin-bottom:14px}
  .case-sheet{padding:16px}
  html[data-ict-view="portal"] .ask-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  html[data-ict-view="portal"] #statusbar .right{margin:0}
  html[data-ict-view="workbench"] .switch{flex-wrap:wrap}
  html[data-ict-view="data"] main>section {min-width:0;overflow-x:auto}
  html[data-ict-view="data"] :is(header,.back){flex-wrap:wrap}
  html[data-ict-view="map"] #kpibar{overflow-x:auto}
  html[data-ict-view="map"] #kpibar .kpi-card{min-width:95px}
}
@media(prefers-reduced-motion:reduce) {
  html[data-ict-view] :is(.case-sheet a,.case-actions a,.ask,.flow-nav a){transition:none}
}
"""


_STYLE += r"""
html[data-ict-view="portal"] .asks {display:none}
html[data-ict-view="workbench"] main {
  grid-template-columns:minmax(0,42fr) minmax(0,58fr);height:max(570px,calc(100dvh - 110px))
}
html[data-ict-view="workbench"] .askbar {padding:8px 12px 4px}
html[data-ict-view="workbench"] :is(.hint,.meta,.kv dt,.tag) {color:var(--ct-muted)}
html[data-ict-view="workbench"] .msg.me {background:var(--ct-wash);border-radius:4px;color:var(--ct-ink)}
html[data-ict-view="evolution"] .outcome-card{background:var(--ct-green);border-color:var(--ct-green)}
html[data-ict-view="evolution"] .outcome-card :is(h2,h3){color:white}
html[data-ict-view="evolution"] .outcome-result{background:transparent;border-radius:0}
html[data-ict-view="evolution"] .outcome-list{color:#eef9ef}
@media(max-width:900px){
  html[data-ict-view="workbench"] main{grid-template-columns:minmax(0,1fr);height:auto}
}
"""

_DISPLAY_COPY = {
    "show": (
        ("<h1>一键演示</h1>",
         "<h1>内涝处置场景演示</h1>"),
        ("收到工单 → 冲突曝光 → 策略进化 → 重新推演 → 大屏退水",
         "接收工单 → 识别处置冲突 → 调整策略 → 复核推演 → 回放退水过程"),
        ("按事件发生顺序推进。每一步都会把地图动作和本机接口结果对齐。",
         "按事件时间线推进，地图同步呈现各阶段的推演结果。"),
        ("chip:'冲突曝光'", "chip:'处置冲突'"),
        ("② 冲突曝光 · 三处", "② 跨部门处置冲突 · 三处"),
    ),
    "workbench": (
        ('data-agent="asset_qa">查询兴华路泵站的设计流量',
         'data-agent="asset_qa" data-query="查询兴华路泵站的设计流量">查询示例泵站的设计流量'),
        ("q.value=(btn.textContent||'').trim();",
         "q.value=(btn.dataset.query||btn.textContent||'').trim();"),
        ("原始 JSON（模型交卷内容）", "原始结构化响应（JSON）"),
        ("回答中的定位可跳转台账原文。平台原生对话界面需要登录后打开。",
         "处置结论附原文定位。使用 Nexent 原生对话需先登录。"),
        ("台账问答 · 结论可定位原文",
         "台账查询 · 原文核验"),
    ),
    "data": (
        ("三类数据分别标注来源、许可与生成方式。",
         "按数据类别列明来源、许可与生成方式。"),
    ),
    "limits": (
        ("同题对照只改变工具是否可用，其余条件相同。会话编号可在 Nexent 平台回查。",
         "对照组仅改变工具可用性，其余评测条件保持一致。可在 Nexent 按会话编号核验。"),
    ),
    "evolution": (
        ("决策进化：从反馈到可回滚策略",
         "处置策略评估与版本管理"),
        ("每次调整的内容、采纳依据，以及能否被后续推演复用。",
         "查看策略变更、采纳依据、复用评估与回滚记录。"),
    ),
    "feedback": (
        ("<h1>反馈注入 · <span>处置结果回写与策略调整</span></h1>",
         "<h1>处置反馈 · <span>结果记录与策略评估</span></h1>"),
        ("填入一次内涝处置结果，系统按评测集评估并写入运行期记录。专家意见以角色扮演方式给出；偏差超过阈值时，候选作废。",
         "填写模拟处置结果后，系统按评测集验证候选策略并保存记录。专家意见为模拟输入；候选策略超出允许偏差时不予采纳。"),
    ),
    "review": (
        ("<h1>方案评审 · <span>人工评分与修正建议</span></h1>",
         "<h1>方案评审 · <span>评分与修订意见</span></h1>"),
    ),
}

def _apply_view(text: str, view: str) -> str:
    for previous, revised in _DISPLAY_COPY.get(view, ()):
        text = text.replace(previous, revised, 1)
    if view == "portal":
        text = text.replace("与 Nexent 平台连通 · 配置同步于", "Nexent 配置快照 · 采集于").replace(" 在线", " 已识别")
        start = text.find("<header>")
        end = text.find("</header>", start)
        if start >= 0 and end >= 0:
            text = text[:start] + _HERO + text[end + len("</header>"):]
    text = text.replace("<html", f'<html data-ict-view="{view}"', 1)
    css = '<style id="ict-competition-style">' + _STYLE + '</style>'
    # Some historical templates have an implied head; insert before their first body.
    if "</head>" in text:
        return text.replace("</head>", css + "</head>", 1)
    if "<body" in text:
        return text.replace("<body", css + "<body", 1)
    return text.replace("<main", css + "<main", 1)


def route(path: str, method: str = "GET", body: bytes | None = None) -> tuple[int, str, bytes]:
    response = original_route(path, method, body)
    status, content_type, payload = response
    view = _VIEWS.get(urlsplit(path).path)
    if method != "GET" or status != 200 or not view or not content_type.startswith("text/html"):
        return response
    return status, content_type, _apply_view(payload.decode("utf-8"), view).encode("utf-8")


def serve(host: str, port: int) -> None:
    """Serve the local source preview with the competition presentation enabled."""
    class Handler(BaseHTTPRequestHandler):
        def _respond(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            status, content_type, payload = route(self.path, method, body)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:  # noqa: N802
            self._respond("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._respond("POST")

        def log_message(self, *_args: object) -> None:
            return

    ThreadingHTTPServer((host, port), Handler).serve_forever()
