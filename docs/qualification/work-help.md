# 员工求助、接管归还与审批记录验证

2026-12-15，No.N+1 0.7.11。[设计与接口](../design/work-help.md)及[证据摘要](../evidence/work-help-20261215/sha256.txt)。以下为工程验证。组织、操作人、员工、问题和资料均为合成数据。

## 浏览器

Chrome 桌面中文界面，1440 × 1080，访问隔离 No.N+1 HTTP 服务与 SQLite。执行端使用公开 SDK 形状的替身。工作已由夹具派发。只读用户从工作列表进入[工作详情](../evidence/work-help-20261215/browser/reader.png)，能查看问题，无写表单。切换到有权操作人后从[待回复列表](../evidence/work-help-20261215/browser/inbox.png)进入同一工作。

| 工作版本 | 操作与观察 |
| --- | --- |
| 3 → 4 | [填写答复](../evidence/work-help-20261215/browser/open.png)。回复回执为 waiting_input。随后 GET 核实为 queued，[审批同步](../evidence/work-help-20261215/browser/received.png)显示工具仍待处理。 |
| 5 → 6 | [请求接管](../evidence/work-help-20261215/browser/pending.png)后等待，核实旧执行已取消才能[填写处理说明与下一轮目标](../evidence/work-help-20261215/browser/owned.png)。 |
| 7 → 8 | [归还后](../evidence/work-help-20261215/browser/returned.png)第二轮已分派，无 Run。回到工作与成果，显式开始执行后生成新 Run。 |

[浏览器回执](../evidence/work-help-20261215/browser/actions.json)与[调用计数](../evidence/work-help-20261215/browser/totals.json)核实 1 次回复、1 次取消、2 次运行。未通过页面作出独立工具审批决定。

## API 和授权

- [独立安装回归](../evidence/work-help-20261215/registry.json)通过 103 项，跳过 0 项。问题专项 8 项覆盖原键恢复、错误回执、连续问题、不同写用户、只读和部门拒绝、请求途中撤权、失效问题、员工停用、主体变更、无回复授权、跨轮、分页、并发限额和超时。
- [MCP](../evidence/work-help-20261215/mcp.txt)通过 7 项。官方客户端访问 ASGI 服务，使用合成授权绑定。缺失、过期、操作者不匹配和修改答案均不能代替本人授权。授权后经原 HTTP 接口及新工具会话重取同一回执，仅一次运行时答复。接管与归还后需单独派发。
- [运行时联验](../evidence/work-help-20261215/runtime.json)使用 No.N+1 ASGI、候选 SDK 0.1.24 与 DiOS 回环 HTTP 测试服务。通过真实主体和 Profile 校验后主动建单、分派和派发，另一个员工读原问题返回 404。首次回复为 queued，独立查询为 succeeded，refresh 校验成果后进入 awaiting_confirmation。重放回执相同，同一 Run、同一轮、一个回复事件。此组运行与上面的浏览器场景独立。
- [脚本回归](../evidence/work-help-20261215/scripts.txt)通过 8 项，固定公开运行时契约比对通过。[前端测试](../evidence/work-help-20261215/frontend.txt)通过 27 项，[生产构建](../evidence/work-help-20261215/build.txt)通过。变更的前端组件通过 ESLint，MCP 文件通过 Ruff 检查与格式验证。

## 复跑

使用独立环境安装本仓依赖及当前应用包。MCP 测试另按[安装说明](../../applications/workforce-mcp/README.md)配置。浏览器脚本需要 Playwright，默认使用 Chromium，也可设置 CHROME_CHANNEL=chrome 和 PLAYWRIGHT_MODULE 指定可导入的模块。输出目录选用新目录。

```sh
python -m unittest discover -s scripts/tests -v
python scripts/qualify_workforce_registry.py --output workspace/help-registry
PYTHONPATH=applications/workforce-registry/tests python -m unittest discover -s applications/workforce-mcp/tests -v
(cd frontend && npm ci && npm test && npm run build)
python scripts/qualify_work_help_browser.py --output workspace/help-browser
(cd docs/evidence/work-help-20261215 && shasum -a 256 -c sha256.txt)
```

另行联验需安装支持求助的 SDK 并启动配套 DiOS 测试服务。先设置环境变量 PRIVATE_SETTINGS 指向隔离私有目录下尚不存在的文件。在 DiOS 测试环境中执行 `PYTHONPATH=backend python backend/tests/serve_external_input.py "$PRIVATE_SETTINGS"`，就绪后在本仓执行 `python scripts/qualify_question_runtime.py --settings "$PRIVATE_SETTINGS"`。脚本仅接受回环测试地址，结果不含配置或凭据。完成后停止测试服务并确认私有配置已清理。

执行器为合成实现，未验生产 Worker、真实企业身份、实际工具审批人、客户应用或人工业务签收。候选 SDK 联验不能替代默认锁定版本升级后的发布验证。

## 配套 SDK 固定与复验

当前集成分支用[运行时契约锁](../../contracts/dios.lock.json)和[安装清单](../../requirements.txt)固定到可获取的 SDK 0.1.24。首次业务接口验证使用候选 SDK，固定后在独立目录用 `python -m pip install --no-deps -r requirements.txt` 安装本仓包及 SDK，核验[安装来源与提交](../evidence/work-help-20261215/sdk/installed.json)。测试依赖由同一 Python 3.12 的预备环境提供。以此目录优先加载应用和 SDK，复查问题、人工回复和员工工具。另对同一提交运行 `python scripts/check_contract_boundaries.py --dios-schema "$DIOS/contracts/v1/domain.schema.json"`。L1 定义一致，15 项[回归](../evidence/work-help-20261215/sdk/checks.txt)通过。发布时按已批准的仓库和不可变提交重新核验，不使用浮动分支。
