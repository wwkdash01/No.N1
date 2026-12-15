# 工作事件、轮次与操作人回查

2026-12-15，No.N+1 `8baa839` 基线。工作列表打开一项工作，沿「工作与成果」核对各轮成果，切到「事件记录」核对工作编号、事件时间、所属轮次、该轮执行和有权限查看的操作人。采用原工作详情 API，没有新增历史查询接口、身份映射或运行时写入。

## 展示规则

- 打开事件记录时重新读取当前工作。以 details.round_number 查找相应轮次，审批观测按 source_round 定位。若事件中直接记录的 Run 与轮次冲突，则不展示该执行编号。缺轮次的记录保留原事件名及时间。
- 仅当登录者具备管理角色且最新工作详情允许管理时，事件列表显示已记录的应用操作人。创建使用 metadata.created_by，分派、派发、人工验收等使用明确的 actor，求助与接管使用 operator。自动完成策略、未知事件、嵌套身份和任意事件载荷不作为真人操作人展示。[字段映射](../../frontend/src/apps/workforce/workEvents.ts)限定来源，[界面](../../frontend/src/apps/workforce/WorkEventList.tsx)只呈现选定字段。
- 收到部门范围拒绝时关闭详情并重读列表。应用会话失效沿用原清理方式。本次限制仅针对新事件显示，未改变既有 HTTP 返回字段、人工验收与接管页，不提供主动撤权推送。历史事件能标明工作操作记录，运行时的工具、模型和耗时诊断仍需对应执行服务证据。

## 工程验证

使用真实 No.N+1 HTTP 服务与隔离 SQLite，预先通过应用 API 创建两轮工作，第一轮由 reviewer 退回，第二轮由 admin 通过。Chrome 以三个独立会话打开工作列表，核对[事件及访问结果](../evidence/work-events-20261215/events.json)。

| 身份 | 实测 |
| --- | --- |
| 有管理权 | [事件页](../evidence/work-events-20261215/admin.png)分别关联第一轮 run-0 与 reviewer、第二轮 run-1 与 admin。 |
| 只读 | [事件页](../evidence/work-events-20261215/reader.png)能核对两个运行号，事件列表未显示操作人。 |
| 其他部门 | 列表无工作，直接访问原工作返回 403。 |
| 授权范围收缩 | 原管理者打开详情后，夹具将可见范围改为其他部门。再次进入事件记录返回 403，[详情关闭且原工作不可见](../evidence/work-events-20261215/revoked.png)。 |

[运行计数](../evidence/work-events-20261215/checks.json)为两轮两次提交，查看历史未新增派发。执行器和用户均为合成夹具，未验证真实目录、生产执行或用户签收。[前端 29 项测试](../evidence/work-events-20261215/frontend.txt)、[构建](../evidence/work-events-20261215/build.txt)、三个改动组件及模型的 ESLint 检查通过。相同构建还分别复跑了[退回与成果回查](../evidence/work-events-20261215/regression/review.json)、[求助和接管](../evidence/work-events-20261215/regression/help.json)、[切换连续性](../evidence/work-events-20261215/regression/continuity.json)、[资料与出处](../evidence/work-events-20261215/regression/workspace.json)。

## 复跑

先安装当前应用、Playwright 与浏览器，按需配置 CHROME_CHANNEL、PLAYWRIGHT_MODULE。脚本使用新输出目录。

```sh
(cd frontend && npm ci && npm test && npm run build && npx eslint src/apps/workforce/WorkPanel.tsx src/apps/workforce/WorkEventList.tsx src/apps/workforce/workEvents.ts)
python scripts/qualify_work_events.py --output workspace/work-events
for suite in work_review_browser work_help_browser work_continuity workspace_browser
do
  python "scripts/qualify_${suite}.py" --output "workspace/events-${suite}"
done
(cd docs/evidence/work-events-20261215 && shasum -a 256 -c sha256.txt)
```

[浏览器断言](../../frontend/tests/work-events.browser.mjs)与[测试服务](../../scripts/qualify_work_events.py)只供隔离验证。
