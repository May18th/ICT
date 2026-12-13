"""Competition presentation for the local portal; business routing is unchanged."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from .web_demo import _native_workbench_url, route as original_route

_VIEWS = {
    "/": "portal", "/show": "show", "/workbench": "workbench", "/map2d": "map",
    "/data": "data", "/limits": "limits", "/evolution": "evolution",
    "/feedback": "feedback", "/review": "review",
}

_ATLAS_URL = "/assets/presentation/flood-atlas.webp"
_SECTION_URL = "/assets/presentation/drainage-section.webp"
_ART_DIR = Path(__file__).resolve().parents[2] / "assets/presentation"
_ART_FILES = {_ATLAS_URL: _ART_DIR / "flood-atlas.webp", _SECTION_URL: _ART_DIR / "drainage-section.webp"}


@lru_cache(maxsize=len(_ART_FILES))
def _illustration_bytes(pathname: str) -> bytes:
    return _ART_FILES[pathname].read_bytes()


def _atlas_picture(*, primary: bool = False) -> str:
    if primary:
        return (
            f'<img src="{_ATLAS_URL}" width="1440" height="901" fetchpriority="high" '
            'alt="写实生成图：城市下穿通道积水，入口未被淹没的路段设置隔离设施。">'
        )
    return (
        f'<img src="{_SECTION_URL}" width="1120" height="701" decoding="async" '
        'alt="写实生成图：移动泵在下穿通道旁未被淹没的路肩抽排积水。">'
    )


_HERO = r"""<section class="case-lead" aria-label="演示入口">
  <div class="case-lead-main">
    <div class="case-copy">
      <div class="case-index"><b>循光筑境团队</b><span>华为 ICT 创新赛 · 赛题 03</span></div>
      <h1>城市内涝<br>应急决策工作台</h1>
      <p class="case-summary">先在 Nexent 讨论风险与处置顺序，再到拓展页核对依据、回放模拟过程、记录复核意见。</p>
      <div class="case-actions"><a class="case-primary" href="__NEXENT_NATIVE__">进入 Nexent 提问 <span aria-hidden="true">→</span></a><a href="/show">查看模拟流程 <span aria-hidden="true">↗</span></a><a href="/image-evidence">查看图文核验回执 <span aria-hidden="true">↗</span></a></div>
      <p class="case-scope">通用问题不需要工单号。拓展页的底图采用真实路网；演示台账和推演结果不代表实时监测、实际调度或审批。</p>
    </div>
    <figure class="case-atlas">
      <div class="case-atlas-head"><span>城市内涝 · 下穿积水</span><span>情景示意</span></div>
      __ATLAS_PICTURE__
      <figcaption>
        <div class="case-atlas-legend"><span>识别积水风险</span><span>研判交通管制</span><span>核对排水调度依据</span></div>
        <p class="case-atlas-note">生成式情景图，非现场照片。图中展示积水和入口封控；绕行方案须经交管核实。</p>
      </figcaption>
    </figure>
  </div>
  <aside class="case-sheet" aria-label="拓展页面">
    <div class="case-sheet-top"><span>拓展页面</span><h2>看结果，也能查依据</h2></div>
    <ol>
      <li><a href="/map2d?auto=0"><span>01</span><b>查看态势回放</b><small>积水变化、交通管制与泵站调度</small><i aria-hidden="true">↗</i></a></li>
      <li><a href="/workbench"><span>02</span><b>核验处置依据</b><small>定位台账原文及版本</small><i aria-hidden="true">↗</i></a></li>
      <li><a href="/review"><span>03</span><b>进入方案评审</b><small>记录评分及修正意见</small><i aria-hidden="true">↗</i></a></li>
    </ol>
    <div class="case-sheet-foot"><a href="/data">数据来源</a><a href="/limits">能力边界</a><a href="/evolution">策略进化</a><a href="/feedback">处置反馈</a><a href="/status">自检</a></div>
  </aside>
</section>"""

_KICK_ATLAS = r"""<figure class="case-kick-atlas">
  __ATLAS_PICTURE__
  <figcaption><b>从积水核查到临时抽排</b><span>生成式情景图，非现场照片。设备是否到位，以工单和台账为准。</span></figcaption>
</figure>"""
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
  max-width:1360px;margin:auto;
  padding:clamp(22px,3.1vw,45px) var(--ct-space) clamp(22px,3vw,42px)
}
.case-lead-main {
  display:grid;grid-template-columns:minmax(0,5.2fr) minmax(0,7fr);align-items:center;
  column-gap:clamp(24px,4.3vw,68px);padding:0 0 clamp(23px,3.2vw,43px)
}
.case-index {display:flex;align-items:center;gap:9px 13px;flex-wrap:wrap;margin:0 0 20px;color:var(--ct-green);font-size:13px;font-weight:700}
.case-index::before {content:"";display:block;width:13px;height:3px;background:#a66c32}
.case-index span {font-weight:500;color:var(--ct-muted);border-left:1px solid var(--ct-line);padding-left:12px}
.case-copy h1 {font-size:clamp(31px,3.7vw,57px);line-height:1.17;letter-spacing:-.025em;color:var(--ct-ink);margin:0 0 19px;font-weight:750}
.case-summary {max-width:34em;font-size:clamp(15px,1.25vw,17px);line-height:1.75;color:var(--ct-muted);margin:0}
.case-actions {display:flex;align-items:center;gap:7px 17px;flex-wrap:wrap;margin-top:23px}
.case-actions a {color:var(--ct-green);font-size:14px;font-weight:650;display:inline-flex;gap:8px;align-items:center;min-height:45px;text-decoration:none}
.case-actions a:not(.case-primary):hover {text-decoration:underline;text-underline-offset:5px}
.case-actions a.case-primary {background:var(--ct-green);color:white;border-radius:3px;padding:0 15px}
.case-actions a.case-primary:hover {background:#103c36}
.case-scope {max-width:42em;color:var(--ct-muted);font-size:12px;line-height:1.65;margin:18px 0 0}
.case-atlas,.case-kick-atlas {min-width:0;margin:0;background:#faf7ed;border:1px solid #d5d7c6}
.case-atlas {overflow:hidden}
.case-atlas-head {
 display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 13px;
 background:#173d36;color:#f9f4e3;font-size:12px;letter-spacing:.13em;font-weight:700
}
.case-atlas-head span:last-child {color:#f4cf97;letter-spacing:.04em;font-weight:500}
.case-atlas img,.case-kick-atlas img {display:block;width:100%;height:auto;aspect-ratio:1440/901}
.case-atlas-legend {display:flex;align-items:center;flex-wrap:wrap;gap:6px 17px;color:#29473f;padding:8px 12px 5px;font-size:12px;font-weight:650}
.case-atlas-legend span {display:inline-flex;align-items:center;gap:5px}
.case-atlas-legend i {
  color:#803e26;font:700 10px ui-monospace,monospace;font-style:normal;border:1px solid #ceb39a;
  border-radius:50%;min-width:19px;height:19px;display:inline-grid;place-items:center
}
.case-atlas-note {border-top:1px solid #e8e0d2;font-size:11px;line-height:1.55;color:#515c50;margin:0;padding:6px 12px 8px}
.case-sheet {border-block:1px solid var(--ct-line);color:var(--ct-ink);min-width:0}
.case-sheet-top {display:flex;align-items:center;flex-wrap:wrap;gap:5px 14px;padding:12px 0 10px}
.case-sheet-top span {font-size:12px;color:var(--ct-brass);font-weight:750;letter-spacing:.1em}
.case-sheet h2 {font-size:19px;font-weight:750;line-height:1.45;margin:0}
.case-sheet ol {
  display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;margin:0;padding:0;list-style:none;
  border-block:1px solid var(--ct-line)
}
.case-sheet li {min-width:0}
.case-sheet li+li {border-inline-start:1px solid var(--ct-line)}
.case-sheet li a {
  color:var(--ct-ink);display:grid;grid-template-columns:26px minmax(0,1fr) auto;align-items:center;
  gap:3px 7px;min-height:65px;padding:8px 12px;text-decoration:none
}
.case-sheet li a:hover {background:var(--ct-wash)}
.case-sheet li span,.case-sheet li i {font:12px ui-monospace,monospace;color:var(--ct-green)}
.case-sheet li b {font-size:15px}
.case-sheet li small {grid-column:2;grid-row:2;font-size:12px;color:var(--ct-muted)}
.case-sheet li i {grid-column:3;grid-row:1}
.case-sheet-foot {display:flex;flex-wrap:wrap;gap:2px 16px;padding:3px 0}
.case-sheet-foot a {color:var(--ct-green);display:inline-flex;align-items:center;min-height:34px;font-size:12px;text-decoration:underline;text-underline-offset:4px}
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
html[data-ict-view="show"] #kick {background:#edefe5e6;backdrop-filter:none;overflow:auto}
html[data-ict-view="show"] .case-kick-plate {
  width:min(820px,calc(100% - 30px));display:grid;grid-template-columns:minmax(0,4.4fr) minmax(0,5.6fr);
  align-items:center;gap:clamp(14px,2.4vw,29px);border:1px solid var(--ct-line);
  border-top:3px solid var(--ct-green);background:var(--ct-white);padding:clamp(10px,1.7vw,21px);pointer-events:auto
}
html[data-ict-view="show"] #kick .card {
  min-width:0;max-width:none;text-align:left;border:0;box-shadow:none;border-radius:0;
  background:transparent;padding:2px clamp(3px,1vw,10px)
}
html[data-ict-view="show"] #kick h1 {font-size:clamp(20px,2vw,29px);line-height:1.25;letter-spacing:0;margin-bottom:12px}
html[data-ict-view="show"] #kick .go {min-height:42px;padding-inline:12px}
html[data-ict-view="show"] #kick .note {line-height:1.6}
html[data-ict-view="show"] #kick .case-kick-atlas figcaption {display:flex;justify-content:space-between;flex-wrap:wrap;gap:4px 8px;padding:6px 9px;color:var(--ct-muted);font-size:11px}
html[data-ict-view="show"] #kick .case-kick-atlas b {color:#803e26}
html[data-ict-view="show"] #kick.off .case-kick-plate,
html[data-ict-view="show"] #kick.off .case-kick-plate .card {visibility:hidden;pointer-events:none}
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
@media(max-width:800px) {
  .case-lead{padding-top:22px}
  .case-lead-main{grid-template-columns:minmax(0,1fr);gap:21px}
  .case-copy h1{font-size:clamp(32px,7.2vw,45px);margin-bottom:11px}
  .case-index{margin-bottom:11px}
  .case-actions{margin-top:14px}
  .case-scope{margin-top:11px}
}
@media(max-width:640px) {
  .case-sheet ol{grid-template-columns:minmax(0,1fr)}
  .case-sheet li+li{border-inline-start:0;border-top:1px solid var(--ct-line)}
  .case-sheet li a{min-height:56px;padding-inline:5px}
  .case-sheet-foot a{min-height:44px}
  html[data-ict-view="show"] #kick{align-items:flex-start;padding-top:11px}
  html[data-ict-view="show"] .case-kick-plate{grid-template-columns:minmax(0,1fr);width:calc(100% - 14px)}
  html[data-ict-view="show"] #kick .note{margin-top:6px}
}
@media(max-width:740px) {
  html[data-ict-view="portal"] .ask-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
  html[data-ict-view="portal"] #statusbar .right{margin:0}
  html[data-ict-view="workbench"] .switch{flex-wrap:wrap}
  html[data-ict-view="data"] main>section {min-width:0;overflow-x:auto}
  html[data-ict-view="data"] :is(header,.back){flex-wrap:wrap}
  html[data-ict-view="map"] #kpibar{overflow-x:auto}
  html[data-ict-view="map"] #kpibar .kpi-card{min-width:95px}
}
@media(prefers-reduced-motion:reduce) {
  html[data-ict-view] :is(.case-sheet a,.case-actions a,.ask,.flow-nav a,#kick){transition:none}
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


_STYLE += r"""
/* Decision first; original sources and diagnostics remain one action away. */
html[data-ict-view="workbench"] main{grid-template-columns:minmax(0,58fr) minmax(0,42fr);gap:16px}
html[data-ict-view="workbench"] :is(.case-panel-head,.case-result-head){margin:0;padding:10px 14px;border-bottom:1px solid var(--ct-line);font-size:13px;font-weight:740;color:var(--ct-green)}
html[data-ict-view="workbench"] .case-panel-head{font-size:15px;background:var(--ct-wash)}
html[data-ict-view="workbench"] #feed .case-answer{max-width:none;margin:4px 0 8px;border:1px solid var(--ct-line);padding:12px 14px;border-left:3px solid var(--ct-green);background:#fcfdf9}
html[data-ict-view="workbench"] .case-result-head{padding:0 0 6px;margin-bottom:7px}
html[data-ict-view="workbench"] .case-answer-nav{display:flex;gap:7px;flex-wrap:wrap;margin:8px 0}
html[data-ict-view="workbench"] .case-answer-nav button{cursor:pointer;border:1px solid var(--ct-line);border-radius:3px;background:white;color:var(--ct-green);padding:6px 10px;min-height:34px;font:inherit;font-size:12px}
html[data-ict-view="workbench"] .case-answer-nav button:hover{background:var(--ct-wash)}
html[data-ict-view="workbench"] .case-conclusion{max-height:12rem;overflow:auto;white-space:pre-wrap}
html[data-ict-view="workbench"] #chatpane{min-height:0}
html[data-ict-view="map"] .case-map-details{flex-shrink:0;position:relative;background:var(--ct-white)}
html[data-ict-view="map"] .case-map-details summary{cursor:pointer;color:var(--ct-green);font-weight:650;padding:5px 10px}
html[data-ict-view="map"] .case-map-metrics>summary{padding:7px 14px;border-bottom:1px solid var(--ct-line);font-size:12px}
html[data-ict-view="map"] #wrap{min-height:0}
html[data-ict-view="map"] #side{width:clamp(240px,21vw,310px);gap:8px}
html[data-ict-view="map"] #side .case-map-details{border:1px solid var(--ct-line);border-radius:3px;margin-top:5px;padding:1px 5px}
html[data-ict-view="map"] #side #agentlog{display:block;position:static;width:auto;box-shadow:none;margin:4px 0;pointer-events:auto}
html[data-ict-view="map"] #side #agentlog .lg-b{max-height:150px;overflow:auto;justify-content:flex-start}
html[data-ict-view="map"] #side h3.case-map-main{font-size:15px;color:var(--ct-green);padding-top:4px}
html[data-ict-view="map"] #side #nowcard{background:var(--ct-white)}
@media(max-width:900px){
 html[data-ict-view="workbench"] main{grid-template-columns:minmax(0,1fr)}
 html[data-ict-view="workbench"] #feed{max-height:unset}
 html[data-ict-view="map"] #side{width:auto}
}
@media(max-width:560px){
 html[data-ict-view="map"] #dock{max-width:calc(100% - 12px);box-sizing:border-box;gap:3px}
 html[data-ict-view="map"] #dock .hint{display:none}
 html[data-ict-view="map"] #dock #prog{width:clamp(52px,20vw,110px)}
}
"""

_WB_RESULT = """var n=bubble('ai','');
      n.classList.add('case-answer');
      n.appendChild(el('h2','case-result-head','核验结论'));
      n.appendChild(el('div','case-conclusion',body));
      var shortcuts=el('div','case-answer-nav');
      function shortcut(label, tab){
        var button=el('button',null,label);
        button.type='button';
        button.addEventListener('click',function(){
          if(tab==='evidence'){
            if((res.d.evidence_refs||[]).length){locate(res.d.evidence_refs[0]);return;}
            if((res.d.citations||[]).length){searchRef(res.d.citations[0]);return;}
          }
          var target=document.querySelector('.tab[data-tab="'+tab+'"]');
          if(target){target.click();target.focus();}
        });
        shortcuts.appendChild(button);
      }
      if((res.d.evidence_refs||[]).length||(res.d.citations||[]).length){
        shortcut('查看证据与原文','evidence');
      }
      shortcut('查看工具记录','tools');
      n.appendChild(shortcuts);"""

def _focus_map(text: str) -> str:
    pos = text.find("<div id=kpibar>")
    end = text.find("<div id=wrap>", pos)
    if 0 <= pos < end:
        text = (text[:pos] + '<details class="case-map-details case-map-metrics"><summary>查看推演指标</summary>'
                + text[pos:end] + "</details>" + text[end:])
    start = text.find("<div id=agentlog>")
    stop = text.find('<div id="rain-layer">', start)
    extra = text.find("<h3>驾驶舱 · 决策待办</h3>")
    stop_extra = text.find("<h3>事件推演 · 7 步</h3>", extra)
    next_boundary = text.find("<div id=facpanel", stop_extra)
    if 0 <= start < stop < extra < stop_extra < next_boundary:
        log, secondary = text[start:stop], text[extra:stop_extra]
        priority = text[stop_extra:next_boundary]
        last = priority.rfind("</div>")
        text = (text[:start] + text[stop:extra] + priority[:last]
                + '<details class="case-map-details"><summary>查看调度、协作与待办</summary>' + secondary + "</details>"
                + '<details class="case-map-details"><summary>查看推演日志</summary>' + log + "</details>"
                + priority[last:] + text[next_boundary:])
    return text.replace("<h3>当前态势</h3>", '<h3 class="case-map-main">当前风险与行动</h3>', 1).replace(
        "<h3>事件推演 · 7 步</h3>", '<h3 class="case-map-main">事件时间线 · 7 步</h3>', 1)

_STYLE += r"""
html[data-ict-view="data"] body,html[data-ict-view="evolution"] body{background:var(--ct-paper)}
html[data-ict-view="data"] :is(main,header,.flow-nav){width:min(100%,1320px);margin-inline:auto}
html[data-ict-view="data"] main{padding-inline:var(--ct-space)}
html[data-ict-view="data"] #osm .osm-prev{margin:10px 0 4px}
html[data-ict-view="data"] #osm h2,html[data-ict-view="evolution"] .case-strategy h2{font-size:19px;line-height:1.25}
html[data-ict-view="data"] .case-source-note{margin-top:10px}
.case-source-layout{display:grid;grid-template-columns:minmax(0,2.45fr) minmax(225px,1fr);gap:22px;align-items:start}
.case-source-numbers{padding:12px 15px 16px;border:1px solid var(--ct-line);border-top:3px solid var(--ct-green);background:var(--ct-white)}
.case-source-numbers h3{margin:0;font-size:15px;color:var(--ct-green)}
.case-source-numbers dl{margin:6px 0}
.case-source-numbers dl>div{display:grid;grid-template-columns:1fr auto;gap:12px;align-items:baseline;padding:5px 0;border-bottom:1px solid var(--ct-line)}
.case-source-numbers dd{margin:0;white-space:nowrap;color:var(--ct-green);font-variant-numeric:tabular-nums}
.case-source-numbers dd b{font-size:24px;margin-right:3px}
.case-source-numbers p{margin:8px 0 0;font-size:12px;color:var(--ct-muted)}
.case-link-primary{display:inline-flex;align-items:center;min-height:34px;padding:4px 10px;border-radius:3px;background:var(--ct-green);color:#fff!important;font-weight:660;text-decoration:none}
.case-source-provenance{margin-top:12px;padding:0}
.case-source-provenance summary,.case-secondary-metrics summary{cursor:pointer;color:var(--ct-green);font-weight:690;padding:7px 9px}
html[data-ict-view="evolution"] main.evolution-page{padding-top:22px}
html[data-ict-view="evolution"] .evolution-hero{padding-bottom:13px}
html[data-ict-view="evolution"] .evolution-grid{gap:12px}
html[data-ict-view="evolution"] .case-strategy{grid-column:1/-1;border:1px solid var(--ct-line);border-top:4px solid var(--ct-green);background:var(--ct-white);padding:14px 18px;border-radius:4px;min-width:0}
.case-strategy h2{margin:0}.case-strategy p{margin:4px 0;color:var(--ct-muted);font-size:12px}
.case-strategy-compare{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(220px,1fr);gap:20px;margin-top:10px}
.case-strategy-compare table{width:100%;min-width:0;table-layout:fixed}
.case-strategy-compare th,.case-strategy-compare td{padding:6px 8px;font-variant-numeric:tabular-nums;text-align:left}
.case-strategy-compare th:first-child{width:38%}
.case-strategy-compare tbody td:nth-child(3){font-weight:750;color:var(--ct-green);background:var(--ct-wash)}
.case-strategy-summary{padding:10px 12px;border-left:3px solid var(--ct-green);background:#eff3eb}
.case-strategy-summary b{color:var(--ct-green)}
.case-strategy-links{display:flex;flex-wrap:wrap;gap:6px;margin-top:9px}
.case-strategy-links button{min-height:34px;padding:4px 9px;border:1px solid var(--ct-line);color:var(--ct-green);background:var(--ct-white);font:inherit;font-size:12px;cursor:pointer;border-radius:3px}
html[data-ict-view="evolution"] .case-secondary-metrics{grid-column:1/-1;background:var(--ct-white);border:1px solid var(--ct-line);border-radius:4px}
html[data-ict-view="evolution"] .case-secondary-metrics #metrics{margin:0;padding:6px 10px 10px}
html[data-ict-view="evolution"] .outcome-card{display:none}
html[data-ict-view="evolution"] .versus-card{grid-column:1/-1}
html[data-ict-view="evolution"] .versus-card summary{cursor:pointer;font-weight:700;color:var(--ct-green)}
@media(max-width:800px){.case-source-layout,.case-strategy-compare{grid-template-columns:minmax(0,1fr);gap:10px}
html[data-ict-view="data"] header{padding-inline:var(--ct-space)}
html[data-ict-view="data"] main>section{padding-inline:10px}
.case-strategy-compare table{min-width:0!important}
}
"""

def _offline_source_panel() -> str:
    try:
        report = json.loads((Path(__file__).resolve().parents[2] / "samples/ict3_remediation/benchmark/benchmark-proof.json").read_text(encoding="utf-8"))
        stats = report["workload"]
        cells = [("参与抽取的材料", stats["same_assets"], "份"), ("去重后的候选", stats["full_review_items"], "条"), ("规则分流后待复核", stats["routed_review_items"], "条")]
        if not all(type(value) is int and value >= 0 for _, value, _ in cells):
            raise ValueError("invalid workload")
        counts = "<dl>" + "".join(f"<div><dt>{label}</dt><dd><b>{value}</b>{unit}</dd></div>" for label, value, unit in cells) + "</dl>"
    except (OSError, ValueError, KeyError, TypeError):
        counts = "<p>未读取到此批离线核验记录。</p>"
    return ('<aside class="case-source-numbers"><h3>离线本体抽取 · 单批评测</h3>' + counts
            + '<p>对象是抽取出的实体和关系候选。这里只统计这批演练材料，不是 Nexent 知识库总量；待复核条目没有人工判定。</p>'
            + '<p>来源：项目《知识图谱候选复核量与规则评测》及原始候选工作表。</p></aside>')

def _focus_data(text: str) -> str:
    text = text.replace('<a href="/map2d">在大屏上查看 →</a></p>', '<a class="case-link-primary" href="/map2d">在大屏上查看 →</a></p>', 1)
    text = text.replace('<div class=osm-prev>', '<div class="case-source-layout"><div><div class=osm-prev>', 1)
    text = text.replace('</span></div>\n    <table>', '</span></div></div>' + _offline_source_panel()
                        + '</div><details class="case-source-provenance"><summary>核对底图文件、许可与生成方式</summary><table>', 1)
    return text.replace('</div>\n  </section>\n\n  <section>\n    <h2>业务台账', '</div></details>\n  </section>\n\n  <section>\n    <h2>业务台账', 1)

_EVOLUTION_RESULT = r"""
  const priority=document.getElementById('case-strategy-live');
  const comp=(p.contrast||{}), t=comp.train, h=comp.holdout;
  if(priority&&t&&h){
    const cell=(title,pair,unit)=>'<tr><th scope="row">'+esc(title)+'</th><td>'+esc(pair[0])+' '+unit+'</td><td>'+esc(pair[1])+' '+unit+'</td></tr>';
    const pairs=t.critical_unmet, misses=t.missed_transfers, hold=h.critical_unmet;
    const made=Number(t.expected_transfers);
    priority.innerHTML='<div class=case-strategy-compare><table aria-label="策略调整前后"><thead><tr><th>对照项目</th><th>调整前</th><th>调整后</th></tr></thead><tbody>'+
      cell('重点片区缺泵',pairs,'台')+
      cell('跨区调拨',[made-Number(misses[0]),made-Number(misses[1])],'次')+
      cell('新场景缺泵',hold,'台')+
      '</tbody></table><div class=case-strategy-summary><b>调拨优先保障风险较高的片区</b>'+
      '<p>同一批 '+esc(t.cases)+' 个评测场景，剩余 '+esc(t.floor)+' 台为参考方案也无法消除的缺口。另用 '+esc(h.cases)+' 个未参与调整的场景复核。</p>'+
      '<p>来源：演示台账、参考分配与人工评审。这里只比较离线策略，不是调度指令。</p></div></div>';
  }
  ['case-open-allocation','case-open-comparison','case-open-audit'].forEach((id,i)=>{
    const btn=document.getElementById(id), section=document.querySelector(['.allocation-card','.versus-card','.secondary-details'][i]);
    if(btn&&section)btn.addEventListener('click',()=>{section.open=true;section.querySelector('summary').focus();section.scrollIntoView({block:'start'});});
  });
"""
_EVOLUTION_TOP = """<section class="case-strategy"><h2>资源分配：调整前后</h2>
<p>先看缺口和实际调拨量，再核对评测依据与版本。</p><div id="case-strategy-live">正在读取离线评测记录…</div>
<div class=case-strategy-links><button type=button id=case-open-allocation>查看样本分配</button><button type=button id=case-open-comparison>查看完整评测对照</button><button type=button id=case-open-audit>查看评分与版本证据</button></div></section>"""

def _focus_evolution(text: str) -> str:
    start = text.find('<div class="grid evolution-metrics" id=metrics>')
    stop = text.find('<div class=evolution-grid>', start)
    outcome = text.find('<section class="card evolution-card outcome-card">', stop)
    end_outcome = text.find('</section>', outcome)
    if 0 <= start < stop < outcome < end_outcome:
        metrics = text[start:stop]
        text = (text[:start] + text[stop:outcome] + _EVOLUTION_TOP
                + '<details class="case-secondary-metrics"><summary>查看方案偏差与记忆复用指标</summary>'
                + metrics + '</details>' + text[end_outcome + len('</section>'):])
    text = text.replace('<section class="card evolution-card versus-card"><h2>调整前后：关键指标对照</h2>', '<details class="card evolution-card versus-card"><summary>调整前后：完整评测对照</summary>', 1)
    text = text.replace('</div></section>\n<section class="card evolution-card flow-card">', '</div></details>\n<section class="card evolution-card flow-card">', 1)
    text = text.replace('  firstTable.innerHTML=', _EVOLUTION_RESULT + '  firstTable.innerHTML=', 1)
    return text


_STYLE += r"""
@media(max-width:600px) {
  html[data-ict-view="review"] #recent-reviews {max-inline-size:100%;overflow-x:auto}
  html[data-ict-view="limits"] .sum4 {grid-template-columns:repeat(2,minmax(0,1fr))}
}
"""

_IMAGE_PROOF_PATH = Path(__file__).resolve().parents[2] / "samples/ict3_remediation/challenge/realistic/field-signs-ps46.png"
_IMAGE_PROOF_URL = "/assets/presentation/image-evidence.png"
_IMAGE_PROOF_DOCUMENT = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>图像证据核验 · 城市内涝决策工作台</title>
<style>
:root{--paper:#f3f0e7;--ink:#1b272e;--muted:#5b6666;--brick:#924838;--rule:#cdc8bd;color-scheme:light}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.55 "Noto Sans CJK SC","Microsoft YaHei",system-ui,sans-serif}
main{max-width:1660px;margin:auto;padding:clamp(18px,4vw,65px) clamp(14px,4vw,62px) 36px}
.mast,.titleline,.foot{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}
.mast{padding-bottom:10px;border-bottom:1px solid var(--rule);font-size:14px}
.mast span,.tag{color:var(--brick);font-weight:700}
h1{font:700 clamp(33px,4.2vw,65px)/1.18 "Noto Serif CJK SC","SimSun",serif;margin:15px 0 5px}
.titleline p{font-size:clamp(17px,1.65vw,25px);margin:0}
.stage{display:grid;grid-template-columns:minmax(0,1.16fr) minmax(0,1fr);gap:clamp(16px,3vw,40px);margin-top:22px}
figure{margin:0;min-width:0}
figure img{display:block;width:100%;height:auto;border:1px solid var(--rule)}
figcaption{display:flex;justify-content:space-between;gap:5px 12px;flex-wrap:wrap;color:var(--muted);font-size:13px;margin-top:8px}
fieldset{position:relative;margin:0;padding:0 0 0 clamp(12px,2vw,27px);min-inline-size:0;border:0;border-left:1px solid var(--rule)}
.sr,fieldset>input{position:absolute;width:1px;height:1px;clip-path:inset(50%);overflow:hidden;white-space:nowrap}
.switches{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
.switches label{cursor:pointer;text-align:center;display:grid;align-content:center;min-height:44px;color:var(--muted);border-bottom:2px solid var(--rule);font-weight:650;font-size:clamp(12px,1.25vw,19px)}
#call:checked~.switches [for=call],#reading:checked~.switches [for=reading],#scope:checked~.switches [for=scope]{color:var(--brick);border-color:var(--brick)}
#call:focus-visible~.switches [for=call],#reading:focus-visible~.switches [for=reading],#scope:focus-visible~.switches [for=scope],a:focus-visible{outline:2px solid var(--brick);outline-offset:2px}
.state{display:none}
#call:checked~#call-panel,#reading:checked~#reading-panel,#scope:checked~#scope-panel{display:block}
article{min-width:0;padding:14px 0 12px;border-bottom:1px solid var(--rule)}
article h2{margin:2px 0;font-size:clamp(16px,2vw,30px);line-height:1.26}
article p{margin:3px 0;font-size:clamp(13px,1.17vw,18px);color:var(--muted)}
time,.flag{color:var(--brick);font-weight:700;font-size:clamp(12px,1.1vw,17px)}
.crop{display:grid;grid-template-columns:minmax(55px,42%) minmax(0,1fr);gap:12px;align-items:center;margin-top:7px}
.crop svg{width:100%;height:min(11vh,115px);border:1px solid var(--rule);display:block}
.small{font-size:13px;color:var(--muted);margin:8px 0 0}
.row{display:flex;justify-content:space-between;gap:6px;align-items:baseline;flex-wrap:wrap}
.foot{margin-top:23px;padding-top:14px;border-top:1px solid var(--rule);font-size:14px}
.foot a{display:inline-flex;align-items:center;min-height:44px;padding:3px 9px;color:var(--ink);text-underline-offset:4px}
.foot .next{background:var(--ink);color:var(--paper);text-decoration:none}
@media(max-width:800px){.stage{grid-template-columns:minmax(0,1fr);gap:15px}.crop svg{height:108px}fieldset{padding:0;border:0}}
</style></head><body><main>
<div class="mast"><b>循光筑境团队 / URBANEVOLVE</b><span>华为 ICT 大赛 · 赛题 03</span></div>
<div class="titleline"><div><h1>图像证据核验</h1><p>Nexent 实测回执回看</p></div><span class="tag">图 04 · 归档回执</span></div>
<div class="stage">
<figure><img src="__IMAGE_PROOF_URL__" width="1280" height="801" alt="生成测试样本原图：临时抽排点标牌编号 PS-46，另一块标牌写应急通道。">
<figcaption><span>原图 1280 × 801 · SHA-256 9b6a6688…f176823</span><span>生成测试样本 · 非现场采集</span></figcaption></figure>
<fieldset><legend class="sr">图文核验内容</legend>
<input type="radio" name="result" id="call" checked aria-controls="call-panel"><input type="radio" name="result" id="reading" aria-controls="reading-panel"><input type="radio" name="result" id="scope" aria-controls="scope-panel">
<div class="switches"><label for="call">01 调用记录</label><label for="reading">02 原图复核</label><label for="scope">03 凭证核验</label></div>
<section id="call-panel" class="state" aria-label="调用记录">
<article><time>18:18:04</time><h2>读取工单与预案</h2><p>定位模拟工单第 2 行及应急预案条款。</p></article>
<article><time>18:18:06</time><h2>运行图像识别</h2><p>MCP 读取图 4 原始像素并运行 OCR。</p></article>
<p class="small">最终答复已返回。此页回看已留存结果，不重新调用模型。</p>
</section>
<section id="reading-panel" class="state" aria-label="原图复核">
<article><span class="flag">A · 临时抽排点</span><div class="crop"><svg viewBox="169 374 269 212" role="img" aria-label="原图局部：临时抽排点 PS-46"><image href="__IMAGE_PROOF_URL__" width="1280" height="801"/></svg><div><p>标牌编号</p><h2>PS-46</h2></div></div></article>
<article><span class="flag">B · 应急通道</span><div class="crop"><svg viewBox="763 399 418 136" role="img" aria-label="原图局部：应急通道"><image href="__IMAGE_PROOF_URL__" width="1280" height="801"/></svg><div><p>复核识别</p><h2>应急通道</h2></div></div></article>
<p class="small">局部图引用同一原图像素。</p>
</section>
<section id="scope-panel" class="state" aria-label="凭证核验">
<article><div class="row"><h2>增援泵到场</h2><span class="flag">缺少对应凭证</span></div><p>核对到场签认。</p></article>
<article><div class="row"><h2>应急通道可通行</h2><span class="flag">缺少对应凭证</span></div><p>核对现场巡查记录。</p></article>
<article><div class="row"><h2>批准解封</h2><span class="flag">缺少对应凭证</span></div><p>核对主管部门批复。</p></article>
<p class="small">标牌文字不替代处置凭证。</p>
</section>
</fieldset></div>
<nav class="foot" aria-label="核验后续"><a href="/">← 返回拓展首页</a><span>回执编号：ICT3-FIG4-NX-01</span><a class="next" href="/show">查看模拟流程 →</a></nav>
</main></body></html>"""

_DISPLAY_COPY = {
    "show": (
        ("按事件发生顺序推进。每一步都会把地图动作和本机接口结果对齐。",
         "按事件时间线推进，地图同步呈现各阶段的推演结果。"),
        ("chip:'冲突曝光'", "chip:'处置冲突'"),
        ("② 冲突曝光 · 三处", "② 跨部门处置冲突"),
    ),
    "workbench": (
        ("原始 JSON（模型交卷内容）", "原始结构化响应（JSON）"),
    ),
    "limits": (
        ("同题对照只改变工具是否可用，其余条件相同。会话编号可在 Nexent 平台回查。",
         "对照组仅改变工具可用性，其余评测条件保持一致。需要核验时，可用会话编号回查。"),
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
            hero = _HERO.replace("__NEXENT_NATIVE__", _native_workbench_url()).replace(
                "__ATLAS_PICTURE__", _atlas_picture(primary=True)
            )
            text = text[:start] + hero + text[end + len("</header>"):]
    elif view == "workbench":
        text = text.replace("var n=bubble('ai',body);", _WB_RESULT, 1)
        text = text.replace("stat.textContent='已连接';\n    })", "stat.textContent='已连接';\n      feed.scrollTop=n.offsetTop-feed.firstElementChild.offsetTop;\n    })", 1)
        text = text.replace('<div class="tabs">', '<h2 class="case-panel-head">依据与核验记录 <a href="/image-evidence">查看图文核验回执 ↗</a></h2><div class="tabs">', 1)
    elif view == "data":
        text = _focus_data(text)
    elif view == "evolution":
        text = _focus_evolution(text)
    elif view == "map":
        text = _focus_map(text)
    elif view == "show":
        start = text.find("<div id=kick><div class=card>")
        end = text.find("</div></div>", start)
        if start >= 0 and end >= 0:
            card = text[start + len("<div id=kick>"):end + len("</div>")]
            plate = _KICK_ATLAS.replace("__ATLAS_PICTURE__", _atlas_picture())
            text = (text[:start] + '<div id=kick><div class="case-kick-plate">' + card + plate
                    + "</div></div>" + text[end + len("</div></div>"):])
    text = text.replace("<html", f'<html data-ict-view="{view}"', 1)
    css = '<style id="ict-competition-style">' + _STYLE + '</style>'
    # Some historical templates have an implied head; insert before their first body.
    if "</head>" in text:
        return text.replace("</head>", css + "</head>", 1)
    if "<body" in text:
        return text.replace("<body", css + "<body", 1)
    return text.replace("<main", css + "<main", 1)


def route(path: str, method: str = "GET", body: bytes | None = None) -> tuple[int, str, bytes]:
    pathname = urlsplit(path).path
    if pathname == "/image-evidence" and method in {"GET", "HEAD"}:
        return 200, "text/html; charset=utf-8", _IMAGE_PROOF_DOCUMENT.replace("__IMAGE_PROOF_URL__", _IMAGE_PROOF_URL).encode("utf-8")
    if pathname == _IMAGE_PROOF_URL and method in {"GET", "HEAD"}:
        try:
            return 200, "image/png", _IMAGE_PROOF_PATH.read_bytes()
        except OSError:
            return 404, "text/plain; charset=utf-8", b"Image evidence not found"
    if pathname in _ART_FILES and method in {"GET", "HEAD"}:
        try:
            return 200, "image/webp", _illustration_bytes(pathname)
        except OSError:
            return 404, "text/plain; charset=utf-8", b"Presentation illustration not found"
    response = original_route(path, method, body)
    status, content_type, payload = response
    view = _VIEWS.get(pathname)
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
            if content_type == "image/webp":
                self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(payload)

        def do_HEAD(self) -> None:  # noqa: N802
            self._respond("HEAD")

        def do_GET(self) -> None:  # noqa: N802
            self._respond("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._respond("POST")

        def log_message(self, *_args: object) -> None:
            return

    ThreadingHTTPServer((host, port), Handler).serve_forever()
