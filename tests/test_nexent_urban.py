"""Nexent 城市内涝主链路验证的测试：不触网，用 MockTransport 回放 SSE。

钉住三件事：
1. 查询里必须带事件编号/时点/工具名，Agent 才知道要调什么；
2. 回答必须能被解析成六跳结构，脏格式（think 标签、代码围栏）不影响；
3. 与离线结论不一致时**必须失败**——只看"返回了 JSON"不算过。
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from decision_poc.nexent_transport import NexentHttpTransport, NexentSettings
from decision_poc.nexent_urban import (
    DEFAULT_AS_OF,
    DEFAULT_EVENT_ID,
    UrbanAgentAnswer,
    build_urban_query,
    compare_with_offline,
    key_action_families,
    offline_baseline,
    parse_urban_answer,
    run,
)

SETTINGS = NexentSettings(
    base_url="https://nexent.example.com",
    api_key="key-1",
    agent_name="urban-agent",
)


def _answer(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "event_id": DEFAULT_EVENT_ID,
        "as_of": DEFAULT_AS_OF,
        "summary": "A-03 积水叠加燃气基坑，需跨部门协同并跨区调 1 台泵",
        "six_hops": ["observed", "affected", "owner", "conflict", "resource", "action"],
        "conflicts": [
            {"conflict_id": "C1", "kind": "overlap", "subject": "封路权限"},
            {"conflict_id": "C2", "kind": "gap", "subject": "DF-PS-01"},
            {"conflict_id": "C3", "kind": "contention", "subject": "RES-PUMP-M"},
        ],
        "resource_gap": 2,
        "action_order": [
            "停止基坑开挖并覆盖或围堰",
            "隔离风险源：确认无泄漏后关阀或断电",
            "封闭积水路段全幅",
            "先清掏雨水口再抽排",
        ],
        "residual_risks": ["燃气管悬空或泄漏"],
        "evidence_refs": ["AS-07-work_orders-1234#row:2", "AS-01-pipeline_ledger-5678#row:5"],
        "handoff_required": True,
    }
    payload.update(overrides)
    return payload


def _sse(*events: dict[str, Any]) -> bytes:
    return "".join(f"data: {json.dumps(event, ensure_ascii=False)}\n\n" for event in events).encode("utf-8")


def _transport(handler) -> NexentHttpTransport:
    return NexentHttpTransport(
        settings=SETTINGS,
        max_attempts=1,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=lambda _seconds: None,
        query_builder=build_urban_query,
    )


def _handler_with_answer(answer_text: str, captured: dict[str, Any] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            headers={
                "content-type": "text/event-stream",
                "conversation_id": "77",
                "X-Request-Id": "srv-urban",
            },
            content=_sse(
                {"type": "conversation_created", "content": {"conversation_id": 77}},
                {"type": "final_answer", "content": answer_text},
            ),
        )

    return handler


def test_query_names_event_time_and_tools() -> None:
    query = build_urban_query({"event_id": DEFAULT_EVENT_ID, "as_of": DEFAULT_AS_OF})
    assert DEFAULT_EVENT_ID in query
    assert DEFAULT_AS_OF in query
    # 只点名 Agent 实际挂载的两个工具
    for tool in ("event_deduce", "evidence_locate"):
        assert tool in query
    # 未挂载的工具不得出现在查询里：点名了模型就会去调，随后走 parallel_executor 截断
    for unmounted in ("twin_neighbors", "conflict_check", "allocation_plan"):
        assert unmounted not in query
    assert "只输出 JSON" not in query, "旧文案要求裸 JSON 作答，与平台的 final_answer 协议冲突"
    assert "final_answer(json.dumps(" in query, "必须明确要求用 final_answer 交卷"
    assert "six_hops 只放六个阶段英文名" in query


def test_parse_tolerates_think_tags_and_fences() -> None:
    noisy = "分析完成。</think>\n```json\n" + json.dumps(_answer(), ensure_ascii=False) + "\n```"
    answer = parse_urban_answer(noisy)
    assert answer.event_id == DEFAULT_EVENT_ID
    assert answer.resource_gap == 2


def test_parse_normalizes_stage_descriptions_but_keeps_bad_ones() -> None:
    """模型把"阶段: 内容"写进 six_hops 时只归一阶段名；写错的阶段原样保留并照样判负。

    这是 2026-11-03 真机 7/8 的直接原因：结论全对，只有 six_hops 带了描述。
    容错只做"冒号前恰好是合法阶段名"这一种，避免把真错误洗成通过。
    """
    described = _answer(
        six_hops=[
            "observed: A-03 兴华路积水 30cm",
            "affected: DF-IN-101,PL-DRN-101",
            "owner：DF-PS-01 无主责",
            "conflict: C1/C2/C3",
            "resource: 缺口 2 台",
            "action -> 停止基坑→隔离→抽排",
        ]
    )
    answer = parse_urban_answer(json.dumps(described, ensure_ascii=False))
    assert answer.six_hops == ["observed", "affected", "owner", "conflict", "resource", "action"]
    assert answer.resource_gap == 2
    assert answer.conflicts[0]["conflict_id"] == "C1"

    wrong_stage = _answer(
        six_hops=["阶段一: 观测", "affected", "owner", "conflict", "resource", "action"]
    )
    bad = parse_urban_answer(json.dumps(wrong_stage, ensure_ascii=False))
    assert "阶段一: 观测" in bad.six_hops
    baseline = offline_baseline(DEFAULT_EVENT_ID, DEFAULT_AS_OF)
    failed = [item.name for item in compare_with_offline(bad, baseline) if not item.passed]
    assert "六跳齐全" in failed


def test_parse_rejects_natural_language() -> None:
    from decision_poc.nexent_urban import UrbanAnswerError

    with pytest.raises(UrbanAnswerError):
        parse_urban_answer("抱歉，我无法完成这个推演。")


def test_offline_baseline_matches_ground_truth() -> None:
    baseline = offline_baseline(DEFAULT_EVENT_ID, DEFAULT_AS_OF)
    assert baseline["conflict_ids"] == ["C1", "C2", "C3"]
    assert baseline["resource_gap"] == 2
    assert baseline["isolate_before_drain"] is True
    assert baseline["action_count"] >= 6


def test_consistent_answer_passes_all_checks() -> None:
    captured: dict[str, Any] = {}
    transport = _transport(_handler_with_answer(json.dumps(_answer(), ensure_ascii=False), captured))
    report = run(settings=SETTINGS, transport=transport)
    assert report.errors == []
    assert report.passed is True, [c.model_dump() for c in report.failures]
    assert report.conversation_id == 77
    assert len(report.checks) == 8
    body = captured["body"]
    assert body["agent_name"] == "urban-agent"
    assert DEFAULT_EVENT_ID in body["query"]
    assert body["query"].count("event_deduce") >= 1


def test_inconsistent_answer_must_fail() -> None:
    """返回了合法 JSON 但缺口编成 0——这正是"看起来过了"的假阳性，必须拦。

    同时钉住：结论不一致**不许**靠重试蒙过去，attempts>1 也只调用一次。
    """
    transport = _transport(
        _handler_with_answer(json.dumps(_answer(resource_gap=0), ensure_ascii=False))
    )
    report = run(settings=SETTINGS, transport=transport, attempts=3, sleep=lambda _s: None)
    assert report.passed is False
    names = [item.name for item in report.failures]
    assert "资源缺口" in names
    assert report.attempts_used == 1
    assert report.attempt_errors == []


def test_wrong_conflict_ids_must_fail() -> None:
    transport = _transport(
        _handler_with_answer(json.dumps(_answer(conflicts=[{"conflict_id": "C1", "kind": "overlap"}]), ensure_ascii=False))
    )
    report = run(settings=SETTINGS, transport=transport)
    assert report.passed is False
    assert "冲突编号" in [item.name for item in report.failures]


def test_action_order_violation_must_fail() -> None:
    answer = _answer(
        action_order=["抽排：先投入移动泵", "隔离风险源：确认无泄漏后关阀"]
    )
    transport = _transport(_handler_with_answer(json.dumps(answer, ensure_ascii=False)))
    report = run(settings=SETTINGS, transport=transport)
    assert report.passed is False
    assert "隔离先于抽排" in [item.name for item in report.failures]


def test_missing_final_answer_is_an_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse({"type": "conversation_created", "content": {"conversation_id": 1}}),
        )

    report = run(settings=SETTINGS, transport=_transport(handler))
    assert report.passed is False
    assert report.errors and "final_answer" in report.errors[0]


def test_missing_env_is_reported_without_network() -> None:
    report = run(environ={"NEXENT_BASE_URL": "http://localhost:5013"})
    assert report.passed is False
    assert any("缺少环境变量" in item for item in report.errors)


def test_answer_model_ignores_extra_fields() -> None:
    payload = _answer()
    payload["unexpected"] = {"nested": True}
    answer = UrbanAgentAnswer.model_validate(payload)
    assert answer.event_id == DEFAULT_EVENT_ID


# --- 关键动作族：不能写死成 007 的三个短语 -----------------------------------
#
# `key_actions` 原来是 `["隔离风险源", "抽排", "封闭积水路段"]`，
# 于是 WO-20261029-009（基坑+燃气场景，动作里根本没有"封闭积水路段"）被平台跑成 7/8，
# 看起来像模型漏了动作，实际是验收脚本拿 A 事件的卷子改 B 事件。


def test_key_action_families_derived_from_actions() -> None:
    assert key_action_families(["隔离风险源：关阀或断电", "启动泵站抽排", "封闭积水路段全幅"]) == [
        "隔离风险源",
        "抽排",
        "封控",
    ]


def test_key_action_families_accepts_synonyms() -> None:
    # 009 的动作写的是"封路…联合发布"，不是"封闭积水路段"，仍应算封控族
    assert key_action_families(["隔离风险源：关阀", "启动泵站抽排", "封路由 ORG-ROAD 发布"]) == [
        "隔离风险源",
        "抽排",
        "封控",
    ]


def test_key_action_families_skips_absent_family() -> None:
    # 021 没有抽排动作，就只要求两族——不能凭空要求第三族
    assert key_action_families(["隔离风险源：关阀", "封闭积水路段全幅"]) == ["隔离风险源", "封控"]


def test_key_action_families_empty_actions() -> None:
    assert key_action_families([]) == []


def test_baseline_key_actions_are_event_specific() -> None:
    """同一套检查跑不同事件时，期望的动作族必须跟着事件走。"""

    leak = offline_baseline("WO-20261029-009", "2026-10-29T09:55:00+08:00")
    assert leak["event_id"] == "WO-20261029-009"
    assert leak["key_actions"], "009 的动作族不该为空"
    # 每个期望族都要有对应关键词，否则比对侧无从判断
    for family in leak["key_actions"]:
        assert leak["key_action_keywords"][family]


@pytest.mark.parametrize("field", ["kind", "subject"])
def test_swapped_conflict_fields_must_fail(field: str) -> None:
    answer = UrbanAgentAnswer.model_validate(_answer())
    first, second = answer.conflicts[:2]
    first[field], second[field] = second[field], first[field]
    checks = compare_with_offline(answer, offline_baseline(DEFAULT_EVENT_ID, DEFAULT_AS_OF))
    assert "冲突类型" in [item.name for item in checks if not item.passed]


def test_no_placeholder_for_absent_conflicts() -> None:
    baseline = offline_baseline("WO-20261030-021", "2026-10-30T10:35:00+08:00")
    assert baseline["conflict_ids"] == ["C1", "C2"]
    answer = UrbanAgentAnswer.model_validate(_answer())
    answer.conflicts[1]["subject"] = "R-202"
    answer.conflicts[2]["subject"] = "无"
    checks = compare_with_offline(answer, baseline)
    assert {"冲突编号", "冲突类型"} <= {c.name for c in checks if not c.passed}
    baseline.update(conflict_ids=[], conflict_details=[])
    answer.conflicts.clear()
    assert all(c.passed for c in compare_with_offline(answer, baseline) if c.name.startswith("冲突"))
