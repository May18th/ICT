"""验证真实回归使用的判据，不访问平台或读取本机凭据。"""

from pathlib import Path
import sys

import httpx
import pytest

from decision_poc.nexent_transport import NexentSettings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import nexent_asset_qa_multihop as qa  # noqa: E402
import nexent_multi_event as multi  # noqa: E402

SILL = "UP-XH-101 挡水槛 0.15 米（出处：underpasses.csv · UP-XH-101）"
LIMIT = "UP-XH-101 封控阈值 0.25 米（出处：underpasses.csv · UP-XH-101）"
DUTY = "区排水公司（出处：department_duties.csv · ORG-DRAIN）"


@pytest.mark.parametrize("answer", [
    "<code>final_answer('内容')</code>", '{"results": []}', "final_answer('内容')",
])
def test_raw_answer_is_rejected(answer):
    assert not qa.check_presentation(answer)[1]


@pytest.mark.parametrize("answer", [
    "0.25（出处：fake.csv · UP-XH-101）",
    "0.25（出处：underpasses.csv · UP-XH-1010）",
    "0.25 [[a3]]",
])
def test_source_must_identify_the_expected_row(answer):
    assert not qa.cites_expected_row(answer, qa.TURNS[0]["source"])


def simulate(monkeypatch, replies):
    calls = []
    answers = iter(replies)

    def fake(payload):
        calls.append(payload.copy())
        cid, text = next(answers)
        return {"conversation_id": cid, "answer": text}

    monkeypatch.setattr(qa, "NexentHttpTransport", lambda **kwargs: fake)
    return qa.run_turns(base="http://localhost", key="test", agent="qa"), calls


def test_keep_first_response_and_reuse_session(monkeypatch):
    at_limit = LIMIT.ljust(300, "。")
    over_limit = at_limit + "字"
    assert qa.check_presentation(at_limit) == (True, True)
    assert qa.check_presentation(over_limit) == (True, False)
    report, calls = simulate(monkeypatch, [(1, over_limit), (1, LIMIT), (1, SILL), (1, DUTY)])
    assert report["passed"] and report["first_try_passed"] == 2
    first = report["turns"][0]["history"][0]
    assert first["answer"] == over_limit and first["answer_chars"] == 301
    assert not first["within_limit"] and report["turns"][0]["within_limit"]
    raw, _ = simulate(monkeypatch, [(1, "<code>"), (1, LIMIT), (1, SILL), (1, DUTY)])
    assert raw["turns"][0]["history"][0]["answer"] == "<code>"
    assert all(c["conversation_id"] == 1 for c in calls[1:])


def test_session_drift_on_retry_fails(monkeypatch):
    report, _ = simulate(monkeypatch, [(1, "{}"), (2, LIMIT), (2, SILL), (2, DUTY)])
    assert not report["passed"] and not report["same_conversation"]


def test_wrong_row_with_valid_format_is_not_retried(monkeypatch):
    report, calls = simulate(monkeypatch, [(1, LIMIT.replace("underpasses", "fake")), (1, SILL), (1, DUTY)])
    assert len(calls) == 3 and not report["passed"]


def test_live_version_or_unknown(monkeypatch):
    settings = NexentSettings("http://localhost", "test", "demo")
    payload = {"data": [{"name": "demo", "current_version_no": 38, "model_name": "model"}]}
    response = httpx.Response(200, request=httpx.Request("GET", "http://localhost"), json=payload)
    monkeypatch.setattr(httpx, "get", lambda *a, **kw: response)
    assert multi.platform_release(settings) == (38, "model")

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "get", offline)
    assert multi.platform_release(settings) == (None, None)


def test_scene_mount_is_read_only():
    compose = (ROOT / "deploy/docker-compose.mcp.yml").read_text(encoding="utf8")
    assert "../visualization/blender/scenes:/app/visualization/blender/scenes:ro" in compose
