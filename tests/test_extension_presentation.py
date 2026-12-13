from __future__ import annotations

import pytest

from decision_poc import competition_presentation, web_demo


def _html(path, router=web_demo.route):
    status, kind, content = router(path)
    assert status == 200
    assert kind.startswith("text/html")
    return content.decode("utf-8")


@pytest.mark.parametrize("router", [web_demo.route, competition_presentation.route])
def test_public_portal_prioritizes_nexent_and_labels_local_bounds(router, monkeypatch):
    monkeypatch.setenv("NEXENT_WEB_BASE", "http://127.0.0.1:3017/")
    html = _html("/", router)
    assert 'href="http://127.0.0.1:3017/zh/workbench"' in html
    assert "进入 Nexent 提问" in html
    assert "WO-20261029" not in html.split("</h1>", 1)[0]
    assert "不代表实时监测" in html or "不是实时监测" in html


def test_evidence_workbench_starts_with_generic_guidance_and_keeps_opt_in_samples():
    html = _html("/workbench")
    assert 'class="tab on" data-tab="guide"' in html
    assert "(curEvent ? 'event' : 'guide')" in html
    assert "不用提供工单号" in html
    assert "用模拟记录查看处置顺序及依据" in html
    assert "查询兴华路泵站的设计流量" not in html
    assert '/api/workbench/events' in html


def test_simulation_feedback_starts_blank_and_never_auto_submits_example():
    html = _html("/feedback")
    assert 'type="button" id="fill-simulation"' in html
    assert 'name="scenario_id" required' in html
    assert 'name="water_depth_cm" type="number" min="0" step="0.1" required' in html
    assert 'value="vd02"' not in html
    assert '出于评测' not in html
    assert "确认后再记录反馈" in html
    assert "不会自动同步到 Nexent" in html


@pytest.mark.parametrize(("path", "headline"), [
    ("/show", "模拟处置全过程"),
    ("/map2d", "城市内涝 · 模拟态势回放"),
    ("/data", "数据来源与使用范围"),
    ("/limits", "能力边界：结果能用到哪一步"),
    ("/evolution", "策略对比与版本记录"),
    ("/review", "记录评分与修订意见"),
])
def test_extension_routes_have_actionable_headlines(path, headline):
    assert headline in _html(path, competition_presentation.route)


def test_evolution_exposes_limits_and_keeps_case_evidence_secondary():
    html = _html("/evolution")
    assert "离线评测结论" in html
    assert "条件不同需要重新核验" in html
    assert '<details class="card evolution-card allocation-card">' in html
    assert '<div id=realEvent>' in html
