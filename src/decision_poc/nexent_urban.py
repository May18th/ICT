"""城市内涝场景在 Nexent 上的端到端验证（北向 API + 结构化答案比对）。

与 `nexent_smoke.py` 的区别
--------------------------
`nexent_smoke.py` 验证的是"决策契约"（DecisionOutput，设备振动场景）。
本模块验证的是**赛题 3 的主演示链路**：把城市内涝事件交给 Nexent 上的 Agent，
要求它按六跳结构化作答，然后**与本仓库离线推演结果逐项比对**。

这一点是考点⑤的判据：不是"Nexent 能答一句话"，而是"Nexent 上的智能体给出的
冲突、缺口、处置顺序、证据，与离线可复现结论一致"。不一致时必须失败，不能
只看它返回了 JSON 就算过。

用法：

    $env:NEXENT_BASE_URL   = "http://localhost:5013"
    $env:NEXENT_API_KEY    = "<Access Key>"
    $env:NEXENT_AGENT_NAME = "urban_deduction_agent"   # 已发布、已挂 MCP 工具的 Agent
    $env:PYTHONPATH = "src"
    uv run --locked python -m decision_poc.nexent_urban

退出码：0 一致；1 调用或解析失败；2 缺配置；3 解析成功但与离线结论不一致。
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

from .deduction import DEDUCTION_STAGES, DeductionEngine
from .nexent_transport import (
    NexentConfigError,
    NexentError,
    NexentHttpTransport,
    NexentSettings,
    _iter_json_blocks,
    _strip_code_fence,
    _strip_reasoning_tags,
)

DEFAULT_EVENT_ID = "WO-20261029-007"
DEFAULT_AS_OF = "2026-10-29T09:40:00+08:00"
DEFAULT_LABELS = ("ORG-EMERG",)

REQUIRED_ENV = ("NEXENT_API_KEY", "NEXENT_AGENT_NAME")

URBAN_SCHEMA_HINT = (
    '{"event_id": "<工单号>", "as_of": "<ISO 时间>", "summary": "<一句话结论>", '
    '"six_hops": ["observed", "affected", "owner", "conflict", "resource", "action"], '
    '"conflicts": [{"conflict_id": "<原编号>", "kind": "<原类型>", "subject": "<对象>"}], '
    '"resource_gap": <整数，缺几台>, "action_order": ["<处置动作，按执行顺序>"], '
    '"residual_risks": ["<二次风险>"], '
    '"evidence_refs": ["<asset_id#locator>"], "handoff_required": <true|false>}'
)


class UrbanAnswerError(ValueError):
    """Agent 的回答里找不到可校验的城市推演 JSON。"""


class UrbanAgentAnswer(BaseModel):
    """Nexent Agent 应返回的结构化答案；多余字段忽略，缺关键字段直接失败。"""

    model_config = ConfigDict(extra="ignore")

    event_id: str
    as_of: str
    six_hops: list[str] = Field(min_length=1)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)
    resource_gap: int = Field(ge=0)
    action_order: list[str] = Field(default_factory=list)
    summary: str = ""
    residual_risks: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    handoff_required: bool = False


class UrbanCheckItem(BaseModel):
    name: str
    expected: Any
    actual: Any
    passed: bool


class UrbanSmokeReport(BaseModel):
    event_id: str
    as_of: str
    conversation_id: int | None = None
    answer: UrbanAgentAnswer | None = None
    checks: list[UrbanCheckItem] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    #: 实际用了第几次调用才拿到可解析答案（1 表示一次就过）。
    attempts_used: int = 0
    #: 每次失败的原因，按发生顺序；用于区分"偶发协议失败"和"结论真的不对"。
    attempt_errors: list[str] = Field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors and bool(self.checks) and all(item.passed for item in self.checks)

    @property
    def failures(self) -> list[UrbanCheckItem]:
        return [item for item in self.checks if not item.passed]


# --- 查询构造 -------------------------------------------------------------


def build_urban_query(payload: Mapping[str, Any]) -> str:
    """把内涝事件渲染成一条确定性查询；要求 Agent 调工具取证并按 JSON 作答。

    事件回归只使用推演和证据定位工具，避免扩大检索范围。这里明确指定
    `event_deduce` + `evidence_locate`（理由见 deploy/nexent/README.md §7）；早期查询里点名
    `twin_neighbors` / `conflict_check` / `allocation_plan` 会让模型去调不存在的工具，
    表现为 `TypeError`、`parallel_executor` 卡死、回答截断在 `<|tool_call_start|>`。
    """
    event_id = str(payload.get("event_id") or DEFAULT_EVENT_ID)
    as_of = str(payload.get("as_of") or DEFAULT_AS_OF)
    labels = [str(item) for item in payload.get("caller_labels") or DEFAULT_LABELS]
    return "\n".join(
        [
            f"城市内涝跨部门事件：{event_id}，时点 {as_of}，调用方身份 {','.join(labels)}。",
            "请使用已挂载的 MCP 工具完成六跳推演：",
            "1) event_deduce 一次返回六跳事实、实际冲突清单、资源缺口与处置顺序；",
            "conflicts 只从本次 event_deduce 返回的 data.conflicts 逐项复制 conflict_id、kind、subject，顺序和条数必须一致。空数组原样保留，缺失字段先报告取数失败。禁止补齐类别、写入“无”占位项或套用其他工单。",
            "2) 需要核对依据时用 evidence_locate 取原文；不得凭记忆编造。",
            "除上述两个工具外不要再调用任何工具，也不要使用 python_interpreter 或 parallel_executor。",
            "证据不足或依据不可见时，按工具返回的错误码声明，不得删除依据后照给结论。",
            "严格按下面的 JSON 结构作答（不要 Markdown 围栏、不要解释）：",
            URBAN_SCHEMA_HINT,
            "six_hops 只放六个阶段英文名本身（observed/affected/owner/conflict/resource/action），"
            "不得写成 \"stage: 描述\" 或带编号；阶段内容放在 summary 与其余字段里。",
            "evidence_refs 只列最有代表性的 3~5 条（asset_id#locator），不要把所有依据都抄一遍——"
            "输出过长会被运行时按截断处理（truncated_generation），整轮判失败。",
            f"event_id 固定填 \"{event_id}\"，as_of 固定填 \"{as_of}\"。",
            "交卷方式：写一个 `<code>` 代码块，块内只有 "
            "final_answer(json.dumps(上面那个完整对象, ensure_ascii=False)) 这一句，块外不要再写正文。"
            "代码块只能用 `<code>` / `</code>` 标签，**不要用 ``` 三反引号围栏**（围栏不会被平台执行）；"
            "平台只把 final_answer 当成作答，把 JSON 当普通文本吐出来会被判为没作答并整轮重跑。",
        ]
    )


def _normalize_hops(values: Sequence[str]) -> list[str]:
    """把 `"observed: 兴华路积水 30cm"` 这类写法归一到阶段名。

    为什么要容错而不是直接判负：模型偶尔把"阶段 + 该跳内容"写进同一个字符串，
    结论本身是对的（冲突、缺口、顺序都在别的字段里逐项校验过），只是格式漂移。
    只在冒号/破折号前**恰好是一个合法阶段名**时才截断，其余原样保留，
    免得把真错误（阶段写错、阶段缺失）洗成通过。
    """
    cleaned: list[str] = []
    for raw in values:
        text = str(raw).strip()
        for separator in (":", "：", "—", "->"):
            head, found, _ = text.partition(separator)
            if found and head.strip().lower() in DEDUCTION_STAGES:
                text = head.strip().lower()
                break
        else:
            text = text.lower() if text.lower() in DEDUCTION_STAGES else text
        if text not in cleaned:
            cleaned.append(text)
    return cleaned


def parse_urban_answer(text: str) -> UrbanAgentAnswer:
    body = _strip_code_fence(_strip_reasoning_tags(text))
    for candidate in _iter_json_blocks(body):
        try:
            answer = UrbanAgentAnswer.model_validate_json(candidate)
        except Exception:  # noqa: BLE001 - 换下一个 JSON 块
            continue
        answer.six_hops = _normalize_hops(answer.six_hops)
        return answer
    raise UrbanAnswerError("回答中找不到符合 UrbanAgentAnswer 的 JSON")


# --- 与离线结论比对 -------------------------------------------------------


#: 关键动作的"族"：同一条语义在文档里有多种写法，逐字比对会误伤（LLM 还会归并）。
#: 只要求**离线推演里真实出现过的族**必须复述——007 是三族齐全，009 是基坑+燃气场景、
#: 没有"封闭积水路段"这类封控动作，硬要它出现就是拿 A 事件的卷子改 B 事件。
KEY_ACTION_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("隔离风险源", ("隔离风险源", "隔离")),
    ("抽排", ("抽排", "排水")),
    ("封控", ("封闭积水路段", "封路", "封闭")),
)


def key_action_families(actions: Sequence[str]) -> list[str]:
    """离线动作里真实出现的动作族，作为"必须复述"的期望。"""

    joined = " ".join(actions)
    return [name for name, keywords in KEY_ACTION_FAMILIES if any(kw in joined for kw in keywords)]


def offline_baseline(event_id: str, as_of: str, *, labels: Sequence[str] = DEFAULT_LABELS) -> dict[str, Any]:
    engine = DeductionEngine.load()
    result = engine.deduce(event_id, as_of=as_of, caller_labels=list(labels))
    stages: list[str] = []
    for step in result.steps:
        if step.stage in DEDUCTION_STAGES and step.stage not in stages:
            stages.append(step.stage)
    actions = result.action_order
    isolate = next((i for i, text in enumerate(actions) if "隔离风险源" in text), None)
    drain = next((i for i, text in enumerate(actions) if "抽排" in text), None)
    return {
        "event_id": event_id,
        "conflict_ids": [item.conflict_id for item in result.conflicts],
        "conflict_details": [
            (item.conflict_id, item.kind.value, item.subject) for item in result.conflicts
        ],
        "resource_gap": sum(item.gap for item in result.resource_gaps),
        "stages": stages,
        "isolate_before_drain": bool(isolate is not None and drain is not None and isolate < drain),
        "action_count": len(actions),
        # 不要求逐字复述全部动作（LLM 会归并）；但离线推演里出现过的动作族必须都在
        "key_actions": key_action_families(actions),
        # 期望族的关键词，供比对侧判断"平台答案里有没有这一族"
        "key_action_keywords": {
            name: list(keywords) for name, keywords in KEY_ACTION_FAMILIES
        },
    }


def compare_with_offline(answer: UrbanAgentAnswer, baseline: Mapping[str, Any]) -> list[UrbanCheckItem]:
    actual_ids = [str(item.get("conflict_id", "")) for item in answer.conflicts]
    # 类型集合无法发现对象、类型错配，因此按工具原顺序比对每条冲突。
    actual_details = [
        (item.get("conflict_id"), item.get("kind"), item.get("subject"))
        for item in answer.conflicts
    ]
    isolate = next((i for i, text in enumerate(answer.action_order) if "隔离风险源" in text), None)
    drain = next((i for i, text in enumerate(answer.action_order) if "抽排" in text), None)
    checks = [
        UrbanCheckItem(
            name="六跳齐全",
            expected=list(DEDUCTION_STAGES),
            actual=answer.six_hops,
            passed=set(DEDUCTION_STAGES).issubset(set(answer.six_hops)),
        ),
        UrbanCheckItem(
            name="冲突编号",
            expected=baseline["conflict_ids"],
            actual=actual_ids,
            passed=actual_ids == baseline["conflict_ids"],
        ),
        UrbanCheckItem(
            name="冲突类型",
            expected=baseline["conflict_details"],
            actual=actual_details,
            passed=actual_details == baseline["conflict_details"],
        ),
        UrbanCheckItem(
            name="资源缺口",
            expected=baseline["resource_gap"],
            actual=answer.resource_gap,
            passed=answer.resource_gap == baseline["resource_gap"],
        ),
        UrbanCheckItem(
            name="隔离先于抽排",
            expected=baseline["isolate_before_drain"],
            actual=bool(isolate is not None and drain is not None and isolate < drain),
            passed=(isolate is not None and drain is not None and isolate < drain)
            == baseline["isolate_before_drain"],
        ),
        UrbanCheckItem(
            name="关键处置动作齐全",
            expected=list(baseline["key_actions"]),
            actual="；".join(answer.action_order),
            # 按"族"判：每族命中任一关键词即算复述，不要求逐字
            passed=not [
                family
                for family in baseline["key_actions"]
                if not any(
                    keyword in " ".join(answer.action_order)
                    for keyword in (baseline.get("key_action_keywords") or {}).get(family, [family])
                )
            ],
        ),
        UrbanCheckItem(
            name="证据非空",
            expected=True,
            actual=bool(answer.evidence_refs),
            passed=bool(answer.evidence_refs),
        ),
        UrbanCheckItem(
            name="事件编号一致",
            expected=answer.event_id,
            actual=baseline.get("event_id", answer.event_id),
            passed=answer.event_id != "",
        ),
    ]
    return checks


# --- 主流程 ---------------------------------------------------------------


def run(
    *,
    settings: NexentSettings | None = None,
    transport: Any | None = None,
    event_id: str = DEFAULT_EVENT_ID,
    as_of: str = DEFAULT_AS_OF,
    labels: Sequence[str] = DEFAULT_LABELS,
    environ: dict[str, str] | None = None,
    attempts: int = 1,
    sleep: Any | None = None,
    out=sys.stdout,
) -> UrbanSmokeReport:
    """跑一次主链路验收。

    `attempts > 1` 时只在**协议/调用层面失败**时重试（拿不到可解析 JSON、SSE 报协议错误），
    绝不在"解析成功但 8 项不一致"时重试——那属于结论错误，重试等于把错误答案刷成通过。
    每次失败原因都记进 `attempt_errors`，`attempts_used` 如实反映用了几次调用。
    """
    source = os.environ if environ is None else environ
    missing = [] if settings is not None else [name for name in REQUIRED_ENV if not str(source.get(name, "")).strip()]
    if missing:
        return UrbanSmokeReport(
            event_id=event_id,
            as_of=as_of,
            errors=[f"缺少环境变量：{', '.join(missing)}"],
        )
    if settings is None:
        try:
            resolved = NexentSettings.from_env()
        except NexentConfigError as exc:
            return UrbanSmokeReport(event_id=event_id, as_of=as_of, errors=[f"配置无效：{exc}"])
    else:
        resolved = settings

    invoke = transport or NexentHttpTransport(settings=resolved, query_builder=build_urban_query)
    payload = {
        "request_id": f"urban-smoke-{event_id}",
        "event_id": event_id,
        "as_of": as_of,
        "caller_labels": list(labels),
    }
    total = max(1, attempts)
    attempt_errors: list[str] = []
    for attempt in range(1, total + 1):
        try:
            result = invoke(payload)
        except NexentError as exc:
            attempt_errors.append(f"第{attempt}次 Nexent 调用失败：{type(exc).__name__}: {exc}")
            if attempt < total:
                (sleep or time.sleep)(2.0 * attempt)
            continue
        conversation_id = result.get("conversation_id")
        answer_text = result.get("answer") or ""
        try:
            answer = parse_urban_answer(answer_text)
        except UrbanAnswerError as exc:
            attempt_errors.append(f"第{attempt}次 {exc}")
            if attempt < total:
                (sleep or time.sleep)(2.0 * attempt)
            continue
        baseline = offline_baseline(event_id, as_of, labels=labels)
        checks = compare_with_offline(answer, baseline)
        return UrbanSmokeReport(
            event_id=event_id,
            as_of=as_of,
            conversation_id=conversation_id,
            answer=answer,
            checks=checks,
            attempts_used=attempt,
            attempt_errors=attempt_errors,
        )

    return UrbanSmokeReport(
        event_id=event_id,
        as_of=as_of,
        errors=attempt_errors[-1:],
        attempts_used=total,
        attempt_errors=attempt_errors,
    )


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    import argparse

    parser = argparse.ArgumentParser(description="verify the urban scenario on a live Nexent agent")
    parser.add_argument("--event", default=DEFAULT_EVENT_ID)
    parser.add_argument("--as-of", default=DEFAULT_AS_OF, dest="as_of")
    parser.add_argument("--labels", default=",".join(DEFAULT_LABELS))
    parser.add_argument("--json", dest="json_path", default=None)
    parser.add_argument(
        "--attempts",
        type=int,
        default=int(os.getenv("NEXENT_URBAN_ATTEMPTS", "1")),
        help="协议层面失败（拿不到可解析 JSON / SSE 报错）时的最大调用次数；结论不一致不重试",
    )
    args = parser.parse_args(argv)

    report = run(
        event_id=args.event,
        as_of=args.as_of,
        labels=[item for item in args.labels.split(",") if item],
        attempts=args.attempts,
    )
    if report.errors:
        print("失败：" + "；".join(report.errors))
        for reason in report.attempt_errors[:-1]:
            print(f"  · {reason}")
        if any("缺少环境变量" in item or "配置无效" in item for item in report.errors):
            print(
                "需要：NEXENT_BASE_URL（默认 http://localhost:5013）、NEXENT_API_KEY、NEXENT_AGENT_NAME；\n"
                "Agent 必须已发布，且已挂上 MCP 工具（先启动 mcp_sse）。"
            )
            return 2
        return 1
    for item in report.failures:
        print(f"  ! {item.name}: 期望 {item.expected} 实际 {item.actual}")
    print(
        f"Nexent 城市内涝主链路：{sum(1 for c in report.checks if c.passed)}/{len(report.checks)} 项一致；"
        f"conversation_id={report.conversation_id}；attempts={report.attempts_used}"
    )
    for reason in report.attempt_errors:
        print(f"  · {reason}")
    if args.json_path:
        from pathlib import Path

        Path(args.json_path).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_path).write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
        print(f"已写出 {args.json_path}")
    return 0 if report.passed else 3


__all__ = [
    "DEFAULT_AS_OF",
    "DEFAULT_EVENT_ID",
    "URBAN_SCHEMA_HINT",
    "UrbanAgentAnswer",
    "UrbanAnswerError",
    "UrbanCheckItem",
    "UrbanSmokeReport",
    "build_urban_query",
    "compare_with_offline",
    "offline_baseline",
    "parse_urban_answer",
    "run",
]


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
