# 数字员工、工作和两轮人工验收验证

2026-12-15 · No.N+1 0.7.11 · [操作设计](../design/work-review.md)。Chrome 桌面中文界面，1440 × 1080。浏览器访问实际 No.N+1 HTTP 服务，使用隔离 SQLite、独立测试操作人和合成组织。DiOS 执行与主体管理使用公开 SDK 形状的测试替身。未验证真实 Worker、生产身份、跨运行时切换或客户应用审批。

## 两轮工作

[浏览器回执](../evidence/work-review-20261215/browser/browser.json)记录主要请求的工作 ID、轮次、版本、Run 和状态。[调用计数与拒绝验证](../evidence/work-review-20261215/browser/checks.json)单独统计工作执行。员工试运行使用 run-0，不计入工作执行。

| 工作版本 | 浏览器操作 | 累计工作 Run |
|---|---|---|
| 1、2 | 新建 manual 工作，选择已启用员工并[保存分派](../evidence/work-review-20261215/browser/assigned-1.png) | 0 |
| 3、4 | 开始执行，更新状态，核对 run-1 的成果 | 1 |
| 5 | 第一轮选择[退回并提交意见](../evidence/work-review-20261215/browser/decision-1.png)。另一窗口用旧详情通过，出现 [409 冲突](../evidence/work-review-20261215/browser/conflict.png)并回读退回记录 | 1 |
| 6 | [填写返工目标](../evidence/work-review-20261215/browser/rework.png)，[第二轮已分派](../evidence/work-review-20261215/browser/assigned-2.png)，尚无 Run | 1 |
| 7、8 | 再次点击开始执行，更新状态，核对 run-2 成果 | 2 |
| 9 | [第二轮通过](../evidence/work-review-20261215/browser/decision-2.png)，关闭后重开[检查两轮历史](../evidence/work-review-20261215/browser/completed.png) | 2 |

两轮分别下载同名 result，各 52 字节。脚本按对应轮次的回执核对长度和 SHA-256，摘要不同。只读账号在[第一轮](../evidence/work-review-20261215/browser/reader-1.png)与[第二轮](../evidence/work-review-20261215/browser/reader-2.png)均无操作表单。浏览器结束后用同一应用的 ASGI 接口补验只读派发、确认及返工均返回 403，过期刷新返回 409。原决定和原返工重放未增加决定或轮次，变更意见或目标均被拒绝。

## 员工生命周期与异常

[另一组浏览器请求](../evidence/work-review-20261215/lifecycle/actions.jsonl)只保存方法、路径和状态码。该组使用单独的三名模拟执行主体，操作记录覆盖修改前复现与修改后复查，编号仅在该组内对应。

- 从「员工管理 → 数字员工」创建、编辑、删除并恢复草稿，[绑定模板和空闲账号](../evidence/work-review-20261215/lifecycle/bind.png)。编辑已绑定员工产生配置版本 2。在无试运行、最近试运行失败、恢复后未重新验证三种条件下，[启用被拒](../evidence/work-review-20261215/lifecycle/blocked.png)。选择登记输入并完成试运行后可[启用](../evidence/work-review-20261215/lifecycle/published.png)，直接派工并[查看执行历史](../evidence/work-review-20261215/lifecycle/history.png)。停用后删除并恢复，员工[仍为停用](../evidence/work-review-20261215/lifecycle/disabled.png)。重新配置、试运行、启用，再用其余账号[批量创建两名员工](../evidence/work-review-20261215/lifecycle/batch.png)。
- [原试运行抽屉](../evidence/work-review-20261215/lifecycle/trial.png)已显示成功，历史行仍为尚未观测。调整回读顺序后，[详情与历史一致](../evidence/work-review-20261215/lifecycle/history-fixed.png)。自动场景也从空库完成建档、绑定、[试运行](../evidence/work-review-20261215/browser/trial.png)和发布。
- [原工作详情](../evidence/work-review-20261215/lifecycle/before.png)仅提示客户应用确认。新增表单提交时模拟产物损坏，[校验拒绝](../evidence/work-review-20261215/lifecycle/corrupt.png)后仍为待确认。恢复产物后重新提交成功。
- 另建自动完成工作，模拟[观测超时](../evidence/work-review-20261215/lifecycle/offline.png)返回 503，保留上次状态。执行端报告失败后[填写重试目标](../evidence/work-review-20261215/lifecycle/failed.png)，[新轮次待派发](../evidence/work-review-20261215/lifecycle/retry.png)。显式重派并更新后[自动完成](../evidence/work-review-20261215/lifecycle/retry-complete.png)。

## 复现

按 requirements.txt 安装本仓应用和 SDK，前端按锁文件安装依赖。浏览器脚本要求独立测试环境能导入 Playwright 和启动 Chromium。若 Playwright 位于外部测试环境，设置 PLAYWRIGHT_MODULE 为该包的 index.mjs 绝对路径。使用本机 Chrome 时设置 CHROME_CHANNEL 为 chrome。隔离入口创建回环服务与临时凭据，退出时清理工作状态，输出路径须为新目录。

```sh
(cd frontend && npm test && npm run build)
python scripts/qualify_workforce_registry.py --test test_work_api --test test_rework --test test_authorization --output workspace/work-api
python scripts/qualify_work_review_browser.py --output workspace/work-review
(cd docs/evidence/work-review-20261215 && shasum -a 256 -c sha256.txt)
```

[前端测试](../evidence/work-review-20261215/frontend.txt) 27 项、[应用回归](../evidence/work-review-20261215/work-api.json) 18 项与[构建](../evidence/work-review-20261215/build.txt)通过。变更的 TypeScript 文件 ESLint 通过。[隔离入口](../../scripts/qualify_work_review_browser.py)自动复现两轮工作、调用次数和权限检查。三主体生命周期及故障注入为独立操作记录。

## 对接已授权测试环境

[浏览器脚本](../../frontend/tests/work-review.browser.mjs)会真实写入测试工作，并在指定新员工配置时创建、试运行和启用员工。仅用于可写的隔离测试实例和合成资料。需要中文界面与操作员凭据登录。将 NON1_BASE_URL 设为受信任的工作台根地址，NON1_REVIEW_CONFIG 指向私有 JSON 文件，NON1_REVIEW_OUTPUT 指向独立输出目录，再执行以下命令。

```sh
node frontend/tests/work-review.browser.mjs
```

| 配置字段 | 约束 |
|---|---|
| adminFile、readerFile | 不同操作人的私有凭据文件。前者管理指定部门，后者仅可查看 |
| departmentId、workType、sample | 部门 ID、已绑定工作类型和已登记输入 |
| employeeId | 使用已启用的测试员工时填写 |
| templateId、account、employeeName、jobId | 新建员工时省略 employeeId，指定岗位模板、可用执行身份和唯一员工名。模板已分类时提供 jobId |
| title、goal、revisedGoal | 可选的唯一标题、初始目标和返工目标 |
| timeoutMs、screenshots | 每轮默认等待 120 秒。仅显式启用时截图，输出前检查敏感信息 |

配置文件中的相对文件名按启动时的工作目录解析。连接外部测试环境时，浏览器只核对工作回执与下载内容，实际提交次数仍需独立对照执行端。
