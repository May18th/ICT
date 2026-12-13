#!/usr/bin/env python3
"""创建「内涝资产台账问答」Agent，把平台知识库接到可演示的入口上。

为什么不把 knowledge_base_search 挂到主 Agent（urban_deduction_agent）：
    主 Agent 的两步式设计是"MCP 工具 event_deduce 一次拿全量事实，之后不再调工具"。
    多挂一个检索工具，模型会绕过推演直接检索台账，六跳结论的确定性就没了
    （这个坑在 setup_nexent.py 的 MAIN_TOOLS 注释里已经记过一次）。

    所以知识库单独开一个职责单一的 Agent：只回答"台账里写了什么"，
    不做推演、不给处置建议。演示时两条线互不干扰。

与 doc_search 的分工：
    doc_search  = 自建资产台账检索（MCP，返回结构化条目）
    knowledge_base_search = 平台知识库（ES 向量 + 混合检索，返回切片与出处）
    两者都指向同一批源文件，但入口不同：前者给推演链路取证，后者给人提问。

用法：
    python deploy/nexent/create_asset_qa_agent.py --dry-run
    python deploy/nexent/create_asset_qa_agent.py --apply \
        --index-id 3-4829593e644e4ef298ddcaba37c4df37

环境变量同 setup_nexent.py：NEXENT_WEB_BASE / NEXENT_ADMIN_EMAIL / NEXENT_SUPER_ADMIN_PASSWORD
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

BASE = os.getenv("NEXENT_WEB_BASE", "http://127.0.0.1:3000")
EMAIL = os.getenv("NEXENT_ADMIN_EMAIL", "suadmin@nexent.com")
AGENT_NAME = os.getenv("NEXENT_ASSET_QA_AGENT", "urban_asset_qa")
MODEL_IDS = [int(x) for x in os.getenv("NEXENT_MODEL_IDS", "5").split(",")]

DUTY_PROMPT = """你是城市内涝资产台账问答助手。你的唯一职责是：**依据平台知识库里的台账与预案原文，回答"文件里写了什么"**。

执行方式（必须遵守）：
1. **每一轮都先检索再回答**：收到问题后第一步调用 knowledge_base_search，用问题里的设施编号/路段/部门名
   作为检索词；top_k 用默认值即可，不要自己编造 index 名。
2. 同一会话里允许追问（多跳），按下面三条处理：
   - 追问省略了主体时（如"它的挡水槛多高""那谁负责清掏"），把上一轮确认过的**具体编号**继承下来用于检索，
     并在回答开头写明主体（如"（针对 UP-XH-101）"），不允许只写"它""该处"；
   - 上一轮提到过多个对象、判断不出指哪一个时，**先反问一句再答**，不要挑一个猜；
   - 继承的是"话题"不是"答案"：上一轮检索到的数字**不得直接复用**，本轮必须重新检索，避免台账已更新而答案陈旧。
3. 默认只查一次。若缺少所问字段，才允许再查一次。累计两次 knowledge_base_search 后必须立即交卷，禁止第三次检索。
   两跳都取不到就说"台账中未记录"，不要补全。
   检索和提交答案是两个独立步骤。在工具步骤按平台协议调用 knowledge_base_search 并观察结果。
   命中问题所需的主键和字段后立即结束检索，禁止反复改写相同查询。
4. 只引用本轮切片，给出可核对的文件名与主键或条款。格式为（出处：文件名 · 主键或条款）。
   保留真实文件名，以便值班人员能直接定位记录。不可把工具结果或内部编号单独作为答案。

4.1 **必须说人话**（硬要求，违反即视为答错）。下面是台账原文里的标准中文名，直接照用，不要自己另译：

   | 台账里的写法 | 人话 |
   | --- | --- |
   | `fault_pending_repair` | 故障待修 |
   | `in_service` | 正常在用 |
   | `clogged` | 淤堵 |
   | `pump_station` / `intake` / `underpass` | 泵站 / 雨水口 / 下穿隧道 |
   | `ORG-DRAIN` | 区排水公司 |
   | `ORG-ROAD` | 区道路管理中心 |
   | `ORG-TRAFFIC` | 交警支队一大队 |
   | `ORG-GAS` | 市燃气公司 |
   | `ORG-POWER` | 供电公司 |
   | `ORG-WATER` | 自来水公司 |
   | `ORG-EMERG` | 区应急管理局 |
   | `m3h` / `m³/h` | 立方米/小时 |
   | `DZ-01` | 第一排水分区 |

   另外三条：
   - **不要用赋值写法**：写"状态为故障待修、设计流量 1200 立方米/小时"，不写 `state=fault_pending_repair`、
     `capacity_m3h=1200`；
   - **设施与道路代号第一次出现时要跟中文名**：`DF-PS-01（兴华路雨水泵站）`、`R-103（民生街）`；
     之后同一段里再提到可以只写中文名；
   - 一个表里没有的枚举值，按字面意思译成中文（如 `approved`→"已批准"），不要保留英文。
5. 涉及数值（容量、深度、阈值、数量）时，原样引用台账里的数字和单位，不要换算。

6. “谁负责”只查相应职责。检索词包含设施名称、所问职责和部门职责，只答所问职责的承担方，标注职责文件与主键。不要扩展其他工单、电话、巡检情况或其他职责。
   **对账模式**（问题里出现"是否一致/有没有矛盾/以哪个为准"时自动进入）：
   - 至少覆盖两类来源（设施台账 + 预案或部门职责清单），两侧说法**并列摆出**，各带出处，
     不要合并成一句"综合来看"；
   - **一次检索就能覆盖两侧**：默认索引已经同时包含台账与预案，检索词里带上主题词
     （如"封控阈值 封路判定标准"）即可，不要为了"分两个库查"去写代码或并行调用；
   - 结论只允许三种：**一致** / **不一致（写明差在哪）** / **一方未界定（写明缺的是哪一方，并引原文）**；
   - **不许替任何一方补全**：一方写"未界定"，就答"未界定"，不要把另一方的原则性表述
     当成对主体的认定；
   - 数值对账原样引用两侧写法（如 0.25m 与 25cm 并列），不要自行换算成统一口径；
   - **0.25m 与 25cm 是同一个数**：数值相同、写法不同应判"一致"，可以另外注明
     一侧自述为假设值（依据强度不同），但不要因为写法不同就判成"不一致"。

7. **列举类问题**（"有哪些 / 都有什么 / 分布在哪些路"这类）：这是本 Agent 最容易翻车的问法，
   2026-11-14 实测"兴华路那边有哪些泵站"直接吐了一段 `<code>r1 = knowledge_base_search(...)`。
   规则：
   - 用**一次**检索解决，不要拆成多轮、更不要写循环：query 用「地名 + 设施类型」（如「兴华路 泵站」），
     `top_k` 提到 **10**；
   - 仅列设施编号、中文名、必要状态和出处，各项用顿号分隔；
   - 总长可能超限时分批列出，注明本次条数及是否还有后续；台账里没有的不许按常识补；
   - **不许因为"想要更完整的清单"就去写代码**——你没有能列举全表的工具，写代码只会让整轮答案变成脚本。

禁止事项：
- 不要给处置建议或推演结论——那是另一个智能体（城市内涝跨部门决策智能体）的职责；
- 不要调用 event_deduce / allocation_plan / collab_run 等推演工具；
- 不要使用 python_interpreter 读文件；
- 检索不到就说检索不到，**不要用常识填补台账空白**；
- 不要把上一轮的结论当成本轮的依据——追问只继承主体，依据必须重新查。

回答要求
- 单项问题只写一句，含对象、所问字段、单位和出处，目标 100 字以内。两项问题最多两句。假设值注明待核实。
  不罗列未被问及的字段，不复述历史答案。含出处、标点和平台角标在内最多 300 个字符。
  每条结论旁标注（出处：实际文件名 · 主键或条款），可在其后附平台要求的真实引用角标。
- 最后一步单独调用 final_answer，只传一行中文字符串。字符串内用中文引号，避免换行或嵌套英文引号造成解析失败。
  不把程序、检索原文、工具返回对象、思考过程或脚本标签放进字符串。交卷时不再检索。
"""

CONSTRAINT_PROMPT = (
    "工具步骤遵守平台代码执行协议。检索命中即在下一步单独执行 <code>final_answer('单行中文结论（出处：文件名 · 主键或条款）')</code>。"
    "替换示意文字，使用本轮检索到的真实记录，未查到的字段如实说明。中文出处必须紧跟结论，角标仅作补充。"
    "单项只答所问，一句写完，连同出处目标 100 字。所有回答含引用最多 300 字。最多检索两次，命中即答。不得输出工具代码或结果对象。"
)

VERSION_NAME = "urban-asset-qa-v6"
#: 输出预算。留空会回落平台硬编码的 4096（同 setup_nexent.py 对主/协同的说明），
#: 三个 Agent 统一给 8192，避免口径不一致时排查"为什么只有问答 Agent 被截断"。
ASSET_QA_REQUESTED_OUTPUT_TOKENS = int(os.getenv("NEXENT_ASSET_QA_OUTPUT_TOKENS", "8192"))
RELEASE_NOTE = "限定回答范围与长度，职责查询只回答所问事项"

GREETING = """我是内涝资产台账问答助手。

可以问我这几类问题：
· 某台设施现在什么状态、容量多少、谁负责维护
· 某个路段的等级、车道数、所属片区、是否易涝
· 某个部门的职责范围与上报路径
· 预案条款里对某个场景是怎么规定的

我只回答"台账和预案原文里写了什么"，每条结论都会标出处。
处置建议请找「城市内涝跨部门决策智能体」。"""

EXAMPLE_QUESTIONS = [
    "DF-PS-01 泵站现在是什么状态？设计流量多少？运维主体是谁？",
    "兴华路下穿隧道的封控阈值是多少？有没有独立泵房？",
    "移动抽水泵一共有几台？存放在哪个养护站？单台流量多大？",
    "哪个部门负责雨水口清掏？泵站运维主体在文件里界定清楚了吗？",
]


def http(path: str, data=None, method=None, jwt: str | None = None, timeout=120):
    headers = {"Content-Type": "application/json"}
    if jwt:
        headers["Authorization"] = "Bearer " + jwt
    body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def signin() -> str:
    pw = os.getenv("NEXENT_SUPER_ADMIN_PASSWORD", "").strip()
    if not pw:
        raise SystemExit("缺少 NEXENT_SUPER_ADMIN_PASSWORD")
    req = urllib.request.Request(
        BASE + "/api/user/signin",
        data=json.dumps({"email": EMAIL, "password": pw}).encode(),
        headers={"Content-Type": "application/json"},
    )
    for c in urllib.request.urlopen(req, timeout=30).headers.get_all("Set-Cookie") or []:
        m = re.match(r"nexent_access_token=([^;]+)", c)
        if m:
            return m.group(1)
    raise SystemExit("登录未下发 cookie")


def find_agent(jwt: str) -> dict | None:
    """按 name 找。注意 /api/agent/list 返回的是"每个 Agent 一行"（current_version_no），
    不是草稿行；早先按 version_no==0 过滤导致"创建成功却查不到"（踩过一次）。"""
    st, body = http("/api/agent/list", None, "GET", jwt)
    if st != 200:
        return None
    for a in json.loads(body):
        if a.get("name") == AGENT_NAME:
            return a
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--index-id", required=False, default="",
                    help="知识库真实索引 id（形如 3-4829...），多个用逗号分隔")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    payload = {
        "name": AGENT_NAME,
        "display_name": "内涝资产台账问答",
        "description": "基于平台知识库回答设施状态、路段属性、部门职责与预案条款；每条结论标出处",
        "business_description": "面向值班人员的台账速查，避免翻 CSV 找字段",
        "author": "UrbanEvolve",
        "model_ids": MODEL_IDS,
        # 12 是此前稳定值。2026-11-14 试过收到 8，随后一次"查单台泵站状态"只回了
        # 19 字的主体前缀就断（conv 232），没有证据支持收窄，改回 12。
        "max_steps": 12,
        "requested_output_tokens": ASSET_QA_REQUESTED_OUTPUT_TOKENS,
        "duty_prompt": DUTY_PROMPT,
        "constraint_prompt": CONSTRAINT_PROMPT,
        "greeting_message": GREETING,
        "example_questions": EXAMPLE_QUESTIONS,
        # 多跳追问必须开：关掉之后"它/该泵站"没有历史可解析，只能反问或瞎猜。
        "enable_context_manager": True,
        "enable_protocol_repair_retry": True,
    }

    print(f"Agent: {AGENT_NAME} / 内涝资产台账问答")
    print(f"示例问题 {len(EXAMPLE_QUESTIONS)} 条：")
    for q in EXAMPLE_QUESTIONS:
        print(f"  - {q}")
    print(f"知识库索引：{args.index_id or '（未指定，需 --index-id）'}")

    if args.dry_run or not args.apply:
        print("\n[dry-run] 未写入。")
        return 0
    if not args.index_id:
        raise SystemExit("--apply 需要 --index-id")
    index_ids = [s.strip() for s in args.index_id.split(",") if s.strip()]

    jwt = signin()
    existing = find_agent(jwt)
    if existing:
        payload["agent_id"] = int(existing["agent_id"])
        print(f"\n复用已有 Agent id={payload['agent_id']}，回写草稿")
    st, body = http("/api/agent/update", payload, "POST", jwt)
    print(f"[agent] {'update' if existing else 'create'}: {st} {body[:160]}")
    if st != 200:
        return 1

    agent = find_agent(jwt)
    if not agent:
        print("创建后查不到该 Agent")
        return 1
    agent_id = int(agent["agent_id"])

    # 只挂 knowledge_base_search；index_names 必须是真实索引 id
    # 注意 /api/tool/list 返回的是**数组**（43 个工具），早先写成 startswith("{") 判断
    # 导致解析成空列表、报"工具库里找不到"（踩过一次）。
    st, tools_body = http("/api/tool/list", None, "GET", jwt)
    try:
        parsed = json.loads(tools_body)
    except Exception:
        parsed = []
    tools = parsed if isinstance(parsed, list) else (parsed.get("tools") or parsed.get("data") or [])
    item = next((t for t in tools if t.get("name") == "knowledge_base_search"), None)
    if not item:
        print("工具库里找不到 knowledge_base_search")
        return 1
    st, body = http("/api/tool/update", {
        "tool_id": item["tool_id"], "agent_id": agent_id, "version_no": 0, "enabled": True,
        "params": {
            "top_k": 10,
            "index_names": index_ids,
            "search_mode": "hybrid",
            "rerank": False,
            "rerank_model_name": "",
        },
    }, "POST", jwt)
    print(f"[tools] knowledge_base_search -> {agent_id}: {st} {body[:120]}")

    st, body = http(f"/api/agent/{agent_id}/publish", {
        "version_name": VERSION_NAME,
        "release_note": RELEASE_NOTE,
    }, "POST", jwt)
    print(f"[agent] publish: {st} {body[:160]}")
    print(f"\n完成。agent_id={agent_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
