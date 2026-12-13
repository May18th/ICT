# Nexent 内涝推演与台账问答复测

在仓库根目录运行。先确认本机 Nexent 已发布对应智能体，并在当前进程设置 NEXENT_BASE_URL 和 NEXENT_API_KEY。每次运行会在平台新建会话并使用已配置的模型。结果写入本地 artifacts 目录，避免覆盖历史记录。

```powershell
uv run --locked python scripts/nexent_multi_event.py --agent urban_deduction_agent --json artifacts/nexent/main.json
uv run --locked python scripts/nexent_asset_qa_multihop.py --agent urban_asset_qa --json artifacts/nexent/qa.json
```

## 怎样判断通过

- 四份工单各开一条会话，每单核对八项。按顺序比对冲突编号、类型和对象，防止把工单之间的冲突混用。WO-20261030-021 仅含 C1 和 C2，WO-20261029-007 还含 C3。回归前后读取发布版本，平台无法确认或版本发生变化时版本字段留空。
- 台账三问共用一条会话，依次核对 UP-XH-101 的封控阈值、挡水槛高度和雨水口清掏职责。阈值与高度为演练假设。每题必须含指定文件和主键，单独的引用角标无法通过。脚本检查关键词和格式，答复的其他内容仍需结合平台记录核对。
- 原始答复计入标点、出处和平台角标，最多 300 个字符。用 answer_chars 和 within_limit 查看每次结果。超长或格式异常允许同一会话重试一次，history 保留每次返回。判读时分别看 passed 和 first_try_passed，后者为 3 才表示三问均首答通过。需要核实工具调用或引用角标时，按会话号打开 Nexent 运行记录，核对工具返回和对应切片。

## 场景资源

MCP 容器只读挂载本地 `visualization/blender/scenes`。该目录不随 Git 分发，迁移前请备齐 `asset_manifest.json` 和清单所列的 GLB 文件。已有镜像的机器在调整挂载后可单独更新服务。

```powershell
docker compose -f deploy/docker-compose.mcp.yml up -d --no-deps --no-build --pull never mcp
```

容器健康检查核对 15 个工具是否注册。还需逐一调用 `asset_lookup` 检查 normal、flood、closure、construction 四种场景的 GLB 是否存在。渲染结果和 Blender 源文件可用性需另行验证。

## 离线回归

首次在干净副本中执行全量测试前，先生成演示自检依赖的两份本地产物。

```powershell
uv run --locked python scripts/build_hydro_curve.py
uv run --locked python scripts/build_event_timeline.py
uv run --locked pytest -q
uv run --locked python -m decision_poc.evidence_check
```
