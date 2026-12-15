# 空间与资料工作台验证

2026-12-15，基于 No.N+1 `6e2fcfb`。范围为 [#26 空间](../design/workspaces-26.md)、[#27 工作引用](../design/knowledge-27.md) 和 [#32 上传及生命周期](../design/document-upload-32.md)。Chrome 访问隔离 No.N+1 HTTP 服务、实际应用 SQLite 与合成 SDK 服务。已发布员工、已完成工作、来源及员工检索回执由夹具提供。没有部署对象存储、索引、真实 Worker、目录或外部授权服务。检索基于预设命中，本次未选择检索算法或测试索引构建。

## 两处页面差异

- 原页面中，上传第二版后工作详情的「选择资料」同时出现「外部规范」和未接入检索来源的「资料2.txt」，而知识库已隐藏该文件的检索页签。原接口会拒绝未建索引的检索。空间和工作内的选择器现仅列出本空间使用中、已启用且有来源编号的资料。空间归档后隐藏检索入口，空间版本变更后重新读取。
- 原页面中，只读用户打开资料，随后对象服务撤权，再点击下载收到 502 OBJECT_ACCESS_DENIED，原文仍留在预览。现在下载失败会清除预览及旧检索结果，离开内容页停止该次预览，返回时重新核验。拒绝时[不再展示原文](../evidence/workspace-browser-20261215/browser/denied.png)。该行为依赖下一次请求获知撤权，不支持收回此前已下载的副本。

## 操作与断言

| 入口 | 已验证结果 |
| --- | --- |
| 工作空间 | 创建、改名、[归档](../evidence/workspace-browser-20261215/browser/archived-space.png)、恢复。关联工作并按轮次下载成果，关联员工再解除，登记资料对象并[核验版本和下载](../evidence/workspace-browser-20261215/browser/links.png)。 |
| 知识库 · 引用已有资料 | 引用已有对象、编辑名称、保存[外部来源编号和修订](../evidence/workspace-browser-20261215/browser/source.png)，从[检索页](../evidence/workspace-browser-20261215/browser/search.png)查看匹配结果。 |
| 知识库 · 添加资料 | 上传并预览第一版，上传第二版后按[历史版本](../evidence/workspace-browser-20261215/browser/versions.png)分别下载校验。归档后旧链接读取 409，删除至[回收站](../evidence/workspace-browser-20261215/browser/recycle.png)，先恢复到已归档，再恢复使用。 |
| 工作与成果 | 进入工作详情，经关联空间就地检索，刷新并[读取本轮员工工具出处](../evidence/workspace-browser-20261215/browser/citation.png)。刷新后仅保留一条出处。此记录证明工具返回资料，与具体结论的引用关系需核对成果正文。 |
| 权限 | 只读用户可查看和下载，无法归档或写入工作出处。跨部门直链、下载、检索和查看工作出处均返回 403。对象服务撤权后下载失败、检索 unavailable 且无正文，切回内容页仍不可读。恢复后重开资料，下载摘要与撤权前相同。 |

[真实页面请求与下载摘要](../evidence/workspace-browser-20261215/browser/actions.json)区分页面操作和补充 HTTP 拒绝检查。[应用回读](../evidence/workspace-browser-20261215/browser/checks.json)在关闭浏览器服务后使用另一应用实例访问原状态，保留四项关联、一条工作出处和两份上传版本。初始运行一次，无新增派发。[应用侧 28 项测试](../evidence/workspace-browser-20261215/api.txt)通过，覆盖提交重放、员工调动、撤权、来源故障、版本变更与原成果引用。[前端 27 项测试](../evidence/workspace-browser-20261215/frontend.txt)、[生产构建](../evidence/workspace-browser-20261215/build.txt)与三个变更组件 ESLint 通过。

## 复跑

安装当前应用依赖、Playwright 和浏览器。可通过 PLAYWRIGHT_MODULE 指定已有模块，CHROME_CHANNEL=chrome 选择 Chrome。使用新输出目录。

```sh
PYTHONPATH=applications/workforce-registry/tests python -m unittest test_spaces test_knowledge test_knowledge_citations test_document_upload test_document_lifecycle test_external_source.ExternalSourceTests -v
(cd frontend && npm ci && npm test && npm run build && npx eslint src/apps/workforce/KnowledgeLookup.tsx src/apps/workforce/KnowledgePanel.tsx src/apps/workforce/SpacePanel.tsx)
python scripts/qualify_workspace_browser.py --output workspace/browser-library
(cd docs/evidence/workspace-browser-20261215 && shasum -a 256 -c sha256.txt)
```

[隔离夹具](../../scripts/qualify_workspace_browser.py)与[浏览器断言](../../frontend/tests/workspace.browser.mjs)仅使用合成数据。未执行真实客户资料联测或用户签收。
