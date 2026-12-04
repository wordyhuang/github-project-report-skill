---
title: "Lin Token Dashboard Skill 深度拆解报告"
author: "Trae AI"
date: "2026-12-04"
version: "1.0"
description: "多源 AI Agent Token 用量看板的架构、口径与工程实践拆解"
---

# Lin Token Dashboard Skill 深度拆解报告

| 项目 | 内容 |
|---|---|
| 文档创建时间 | 2026-12-04 18:09:59 |
| 最后修改时间 | 2026-12-04 18:09:59 |
| 当前版本 | V_1.0 |
| 适用对象 | 想复刻「多源日志采集 + 单文件看板」这类工具的产品经理与工程师 |
| 核心目标 | 把 `lin-token-dashboard-skill` 从定位、架构、数据口径到工程技巧完整拆开，给出可复用的设计结论 |
| 文档简述 | 基于仓库源码、SKILL.md、readme.md 与 references 的一手内容，按「采集 → 口径 → 定价 → 聚合 → 渲染」五层拆解，并单列亮点、风险与借鉴清单 |

## 文档大纲

1. [项目定位](#1-项目定位)
2. [仓库画像与规模](#2-仓库画像与规模)
3. [它到底解决什么问题](#3-它到底解决什么问题)
4. [整体架构](#4-整体架构)
5. [采集层拆解：Factory + Adapter](#5-采集层拆解factory--adapter)
6. [数据口径：这套工具的真正护城河](#6-数据口径这套工具的真正护城河)
7. [定价与积分体系](#7-定价与积分体系)
8. [聚合层拆解](#8-聚合层拆解)
9. [渲染层与看板设计](#9-渲染层与看板设计)
10. [完整运行流程](#10-完整运行流程)
11. [关键工程决策](#11-关键工程决策)
12. [设计亮点](#12-设计亮点)
13. [局限与风险](#13-局限与风险)
14. [可复用的经验清单](#14-可复用的经验清单)
15. [快速上手与扩展方式](#15-快速上手与扩展方式)
16. [附录：文件职责表](#16-附录文件职责表)

---

## 1. 项目定位

**一句话**：把一个开发者本机所有 AI Agent 的真实 Token 用量，从格式各异的日志里抠出来，归一化、定价、聚合，最后塞进一个**双击即开、完全离线、单文件**的 HTML 看板。

关键词拆开看：

| 关键词 | 具体含义 |
|---|---|
| 多源 | WorkBuddy、CodeBuddy、DSH、Codex CLI、Claude Code、Qoder / Qoder CN、Trae CN / SOLO |
| 真实 | 只读日志里的 usage / credit，拿不到就显示「—」，不估算、不用 0 冒充 |
| 单文件 | Vue3、Element Plus、WorkDesktop 组件库全部内嵌，HTML 约 2.2MB+，无外部请求 |
| 离线 | `--offline` 可完全跳过联网；联网只用于抓官方价格页 |
| 可审计 | 请求级粒度，支持项目 → 会话 → 请求三级下钻，看得到每条请求的成本 |

它本质上不是"展示型 BI 看板"，而是一个**成本审计工具**。这个定位决定了它在数据口径上的偏执：宁可显示「—」，也不给一个看起来漂亮的估算值。

## 2. 仓库画像与规模

| 维度 | 情况 |
|---|---|
| 作者 | wordyhuang |
| 形态 | Agent Skill（`SKILL.md` + `scripts/` + `assets/` + `references/`），不是传统 Web 项目 |
| Skill 名 | `lin-token-dashboard` |
| 版本 | 2.1.0 |
| 运行时 | Python 3.8+，默认仅标准库 |
| 前端技术栈 | Vue3 + Element Plus + Icons + WorkDesktop UMD，构建时内嵌 |
| 代码体量（约） | Python 约 110KB；`dashboard_app.js` 约 123KB；模板约 67KB；vendor 约 2.2MB |
| 入口 | `scripts/gen_dashboard.py` |
| 输出 | 单个 `token-dashboard.html` |

从体量看，这是一个"前端重、后端轻"的工具：Python 只负责把数据挖出来并压成 JSON，绝大多数交互和图表都在 `dashboard_app.js` 里。这种分工让 Python 保持零依赖，代价是前端脚本单体较大。

## 3. 它到底解决什么问题

### 3.1 痛点

多 Agent 并行开发后，Token 消耗分散在各家私有格式里：

- WorkBuddy 是 `~/.workbuddy/projects/**/*.jsonl`
- DSH 是 zstd 压缩的 `session.v4.jsonl.zstd`
- Codex 是累计值，需要差分
- Claude Code 的缓存字段是三段式，口径和 OpenAI 系不同
- Trae 干脆存在加密的 SQLCipher 本地库里

想回答"这个月我到底花了多少、花在哪个项目、哪个模型、哪次请求"，几乎没有现成工具能跨这么多源。

### 3.2 产品思路

它没有做"统一网关"或"代理拦截"，而是**事后解析本地日志**。这个选择带来三个好处：

1. 不需要用户改工作流、装代理、重新登录；
2. 历史数据可以一次性回溯；
3. 数据不出本机，隐私风险最低。

代价是**强依赖各家日志格式**，格式一变就可能失效——所以项目把"格式适配"单独抽成了一层（见第 5 节）。

### 3.3 目标用户

- 同时使用 2 个以上 AI Agent 的个人开发者；
- 需要向团队/客户解释 AI 成本的技术负责人；
- 想对比"哪家 Agent 更省钱、哪个模型更划算"的重度用户。

不适合：只用一个 Agent 且不关心成本的人；需要秒级实时监控的团队（本项目明确不做常驻服务）。

## 4. 整体架构

### 4.1 分层图

```text
┌─────────────────────────────────────────────────────────────┐
│ 入口层  scripts/gen_dashboard.py                             │
│ 解析参数 → 触发采集 → 触发定价 → 触发聚合 → 注入模板 → 写文件 │
└───────────────┬─────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────┐
│ 采集层  scripts/providers/                                   │
│                                                             │
│   factory.py      AdapterFactory：注册 / 造实例 / only 过滤   │
│   base.py         UsageAdapter：统一记录 schema + 工具函数    │
│   __init__.py     编排：探测 → 采集 → 组装 meta              │
│                                                             │
│   workbuddy.py  codebuddy.py  dsh.py  codex.py               │
│   claude.py     qoder.py      trae_native.py                 │
└───────────────┬─────────────────────────────────────────────┘
                │ 统一记录：tt / it / ot / ch / cw / th / credit / dur / ok
┌───────────────▼─────────────────────────────────────────────┐
│ 定价层  scripts/pricing.py                                   │
│ 倍率三级回退 → 会员积分单价 → 模型牌价 → 逐模型积分回归       │
└───────────────┬─────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────┐
│ 聚合层  scripts/aggregate.py                                 │
│ 维度整数索引 → 会话打包 → 日聚合 → Agent 汇总 → 项目汇总      │
└───────────────┬─────────────────────────────────────────────┘
                │ JSON payload（字段名压到最短）
┌───────────────▼─────────────────────────────────────────────┐
│ 渲染层  assets/                                              │
│ dashboard_template_v2.html  骨架 + 占位符                     │
│ dashboard_app.js            派生数据 + Vue 组件 + 全部图表    │
│ vendor/                     Vue3 / EP / WorkDesktop 内嵌      │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 职责边界

这套架构最值得学的是**边界干净**：

| 层 | 只负责 | 明确不负责 |
|---|---|---|
| Adapter | 把一种源格式翻译成统一记录 | 不认识其他 Agent，不做聚合 |
| Factory | 造实例、管注册表 | 不做探测、不做采集 |
| 编排层 | 探测、采集、组装 meta | 不认识任何具体格式 |
| 聚合层 | 跨 Agent 汇总、会话打包 | 不做定价、不做渲染 |
| 定价层 | 倍率、积分、牌价、回归 | 不碰原始记录 |
| 渲染层 | 数据派生与展示 | 不做采集与计费 |

因此"改某家口径"和"改界面"是两条互不影响的路径，这是项目能持续扩展到 8 个适配器的根本原因。

## 5. 采集层拆解：Factory + Adapter

### 5.1 抽象基类

`UsageAdapter` 定义了极简契约：

| 方法/属性 | 作用 |
|---|---|
| `detect()` | 快速判断本机是否存在该数据源，要求"不能扫全量文件" |
| `collect()` | 返回 `(records, sessions, notes)` |
| `capabilities()` | 声明 token / credit / sessions 能力，上层不做 instanceof 判断 |
| `source()` | 上报数据源路径，看板回答"这块数字从哪来" |
| `ctx` / `sessions_total` / `sid_is_session` | 可选扩展维度 |

`Collector = UsageAdapter` 保留了旧名兼容，属于典型的"改架构不改调用方"做法。

### 5.2 工厂

```python
f.register('workbuddy', workbuddy.WorkBuddy, {'root': workbuddy.WORKBUDDY_ROOT})
f.register('trae', trae_native.TraeNative, {'db_path': trae_native.default_db_path()})
```

注册顺序即看板顺序；`create()` 按"类默认值 → 注册默认值 → 运行时覆盖"三级注入，`--projects` 之类的参数就是运行时覆盖。新增 Agent 只需要"写适配器 + 加一行注册"，这是 SKILL.md 里明确承诺的两步扩展法。

### 5.3 八个适配器的差异

| 适配器 | 数据源 | 解析难点 | 验证状态 |
|---|---|---|---|
| WorkBuddy | `~/.workbuddy/projects/**/*.jsonl` | 请求级 usage、真实 credit、耗时、子代理归属 | 实测（约 22,719 条） |
| CodeBuddy | `~/.codebuddy/projects/**/*.jsonl` | 与 WorkBuddy 同格式，直接继承 | 按官方文档实现，本机无会话 |
| DSH | `~/.dsh/sessions/**/session.v4.jsonl.zstd` | zstd 解压；`inputTokens` 不含缓存，需归一化 | 实测 |
| Codex CLI | `~/.codex/sessions/**/rollout-*.jsonl` | 日志是累计值，必须差分 | 公开格式 + 模拟数据 |
| Claude Code | `~/.claude/projects/**/*.jsonl` | 缓存三字段口径不同 | 公开格式 + 模拟数据 |
| Qoder / Qoder CN | `%APPDATA%/.../local.db` 的 `chat_message` | IDE 库有真实 token；CLI 转录 token 全 0 | 模拟库验证 |
| Trae CN / SOLO | `ModularData/ai-agent/database.db`（SQLCipher） | B-tree 页级解密、叠加 WAL、全程内存 | 实测（6.2 亿 token / 6942 turn / 621 会话） |

**诚实标注**是这个表最有价值的地方：哪些是实测、哪些只是"按公开格式实现"，写得很清楚，没有把未验证的能力包装成已支持。

### 5.4 Trae 的硬核处理

Trae 的 token 存在 SQLCipher 4 加密库中（page=4096、reserved=80、AES-256-CBC、IV 在页尾）。`trae_native.py` 的做法是：

- 只解密 `project / chat_session / chat_turn` 三张表的 B-tree 页；
- 叠加 `-wal` 里的新页；
- 全程内存完成，**不生成明文副本**；
- Windows 用系统 CNG（`bcrypt.dll` + ctypes），零第三方依赖；
- 单次约 9 秒，内存峰值约 8.6MB。

这是一个"为了避免让用户装 Node / 解密工具"而付出的实现成本，属于典型的**用复杂度换用户体验**。

## 6. 数据口径：这套工具的真正护城河

### 6.1 统一记录 schema

所有适配器最终都归一化成同一条记录，字段名压到最短（因为 HTML 体积敏感）：

| 字段 | 含义 | 关键口径 |
|---|---|---|
| `tt` | 总 Token | 输入（含缓存）+ 输出 |
| `it` | 输入 Token | **总输入，包含命中缓存部分** |
| `ot` | 输出 Token | |
| `ch` | 缓存命中 | 是 `it` 的子集，**不额外加到 `tt`** |
| `cw` | 缓存写入 | 一次性成本，单独计 |
| `th` | 思考 Token | 通常已并入 `ot`，单独列出仅用于分析 |
| `credit` | 平台积分 | **只有 WorkBuddy 有真实值**，其他一律 `None` |
| `dur` | 端到端耗时 | 只有能拿到发送/结束时间的源才有 |
| `ok` | 成功标记 | `error` / `cancelled` 为 False |

### 6.2 `None` 与 `0` 严格区分

这是整个项目最核心的一条原则：

- `None` → 前端渲染「—」，表示"拿不到"；
- `0` → 表示"真实为 0"（例如免费模型当期积分确实为 0）。

在成本审计场景里，把"不知道"显示成 0，会直接导致结论错误。项目在多处（SKILL.md、readme、providers.md、base.py 注释）反复强调这一点，说明它是踩过坑后固化的规则。

### 6.3 四个容易踩的口径陷阱

| 陷阱 | 错误做法 | 正确做法 |
|---|---|---|
| DSH 输入口径 | 直接取 `inputTokens` 当总输入 | `it = inputTokens + cacheReadTokens` |
| Claude Code 输入口径 | 直接取 `input_tokens` | `input_tokens` 不含缓存，需单独加缓存字段 |
| 时间戳 `Z` 结尾 | 按本地时区解析 | 显式按 UTC 解析，否则 GMT+8 机器整体偏 8 小时 |
| 模型名写法 | `glm-5-3-flash` 与 `glm-5.3-flash` 各算一行 | 归一化：数字之间的连字符改成点 |

这些陷阱在 `base.py` 里都有对应代码和注释，是"注释即踩坑记录"的典型样本。

### 6.4 会话标题三级策略

1. 平台 `ai-title` 的 `aiTitle`；
2. 从用户消息提取（先剥 `<system-reminder>` 包装块，再取 `summary` 属性，再剥首层标签，取 42 字）；
3. 兜底「(无标题会话)」。

旧逻辑是"遇 `<` 开头即放弃"，会丢掉大量标题；新逻辑覆盖率实测 100%。这类"文本启发式"是日志解析工具绕不开的成本。

## 7. 定价与积分体系

### 7.1 三条价格线

| 价格线 | 用途 | 来源与回退 |
|---|---|---|
| 官方实际积分 | 主口径，最准 | 直接汇总 WorkBuddy 日志里的逐请求 `credit`，与 App 账单同源 |
| 积分价值锚点 | 把积分折算成人民币 | 抓会员套餐（¥58/月 / 2000 积分 ≈ 0.029 元/积分）；失败读 `membership.json` |
| 同量 API 直购价 | 辅口径，回答"这些 token 按 API 买要多少钱" | 内置国产/国际牌价表 → 实时抓 LiteLLM 价目表 → `prices.json` → 内置兜底 |

三级回退是这套系统的通用模式：**实时抓取 → 本地缓存 → 内置兜底**。抓取失败不会让看板不可用，只会让价格来源标注变成"本地缓存"。

### 7.2 从"倍率公式"到"逐模型回归"

项目早期用"倍率 × 全局系数"估算积分，R² 只有约 0.47，误差很大。现在改成对每个模型独立拟合：

```text
credit = a × 未命中输入 + b × 输出 + g × 命中缓存
```

- 样本 ≥ 30 才回归；
- 同模型内没有倍率假设误差；
- 实测 R² 普遍 ≥ 0.99。

这是一个很关键的认知：**平台积分不是简单的线性倍率**，不同模型的输入/输出/缓存权重不同，必须逐模型解。项目还特别提醒："网上流传的『积分 = 总 Token ÷ 1M × 倍率』刻度偏小数十倍，不要采用。"

### 7.3 抓取链路的脆弱性

官方文档和营销站的 JS chunk 结构会变（项目记录了一次 2026-12 的改版：从 `personal-plans-*.js` 变成 `index-*.js` 平铺结构）。因此抓取不靠文件名硬匹配，而是**扫路由 chunk 内容特征**定位，命中后把 chunk 名写进缓存下次优先试。

即便如此，SKILL.md 仍然明确写了"抓取链路随官网改版会失效"，属于对风险的清醒认知。

## 8. 聚合层拆解

### 8.1 为体积服务的整数索引

```python
midx = {m: i for i, m in enumerate(models)}   # 模型名 → 整数
pidx = {p: i for i, p in enumerate(projects)} # 项目名 → 整数
```

几万条请求如果每条都带模型名和项目名，HTML 会膨胀几十 KB 到几百 KB。压成整数索引后，每条请求变成一个短数组：

```text
[分钟时间戳, 模型索引, tt, it, ot, ch, cw, credit, dur, ok, th, cc]
```

这是"单文件交付"约束倒逼出来的数据设计，值得单独记住。

### 8.2 会话打包

- session id 统一截成 **8 位**；
- 聚合层也必须按 8 位匹配，否则采集器用 8 位、聚合层用 10 位，工具统计永远为 0（项目记录了这个旧 bug）；
- 同一会话的请求按时间排序打包，同时统计工具调用次数、忙碌时长。

### 8.3 日聚合与项目维度

- 日聚合从请求现算，产出每天的 `tot / turns / nsess / in / out / cache / ocred`，供环比、热力图使用；
- 项目维度**跨 Agent 打通**：同名工作空间会合并，回答"这个项目在所有 Agent 上总共花了多少"；
- `coverage_notes()` 生成"哪些有数据、哪些没有、为什么"的说明，直接展示给用户，这是"诚实"原则在输出层的体现。

## 9. 渲染层与看板设计

### 9.1 单文件构建

`build_v2_html()` 做的事情很直接：

```text
读取模板 → 内嵌 CSS（index.css + workdesktop.css）
        → 内嵌 vendor JS（Vue / EP / Icons / WorkDesktop）
        → 替换 __DATA__（JSON payload）
        → 替换 __APP_JS__（dashboard_app.js）
        → 写出单个 HTML
```

硬要求是"不联网、不依赖相对路径、双击即可用"。代价是 vendor 约 2.2MB 全部进 HTML，好处是交付物只有一个文件，发给谁都能打开。

### 9.2 双 UI

| 模式 | 形态 | 适合 |
|---|---|---|
| `--ui wd`（默认） | WorkDesktop 工作台：左侧栏 + 总览 + 每个 Agent 详情页 | 日常看 |
| `--ui legacy` | 原单页看板：11 卡 KPI + 对比条 + 下钻 + 热力图 | 兼容旧习惯 |

两套 UI 共用同一份数据，模板与数据彻底分离。

### 9.3 看板信息架构

**总览视图**（12 卡 KPI + 多面板）：

- KPI：合计 Token / 日均 / 调用与会话 / 输入输出比 / 缓存命中率 / 思考 Token / AI 耗时 / 失败请求 / 官方积分 / 积分折算 / 同量 API 直购 / 使用工具；
- 消耗趋势 + Agent 分布；
- 项目排行 → 会话列表 → 请求明细（三级下钻）；
- 时段分布（24 根按模型堆叠）、单次请求分布（50%/90% 分位）、每日用量构成；
- 活跃热力图（日 × 20 分钟）、上下文构成、Skill 使用排行、积分消耗 TOP。

**Agent 详情视图**：独立口径的 10 卡 KPI，加上趋势、模型 Top10、Skill、项目/时段、会话明细、热力图、每日构成、Adapter 信息表。

### 9.4 前端派生数据的设计

`derive(range, day, agent)` 是核心：

- 一次遍历算出当前窗口的全部派生数据；
- 按 `range|day|agent` 缓存，最多保留 12 份；
- 没有模块级可变 state，避免切换范围时数据串味。

这个模式比"每个图表各自算一遍"更可控，也更容易保证总览和详情页口径一致。

### 9.5 响应式

断点写得很细：≥1180px 侧栏 236px + KPI 6 列；≤1180px 单栏 + 4 列；≤900px 侧栏收窄隐藏数值；≤800px 详情 KPI 2 列；≤640px 改上下布局、侧栏转横向滚动；≤420px 收紧按钮内边距。

这些不是"随便写几个 media query"，而是逐档解决具体溢出问题（例如"5 列会把 100px 宽卡片数值裁掉"），属于实战打磨的痕迹。

## 10. 完整运行流程

```text
1. 解析参数（--out / --only / --offline / --ui ...）
2. 遍历工厂注册的适配器
3. 对每个适配器：
   detect()  → 不存在则标 absent，跳过
   collect() → 异常则标 error，跳过
   组装 meta：status / sessions / records / caps / src / ctx / skills
4. 若没有任何记录与会话 → 报错退出，提示本机可能未使用受支持 Agent
5. 定价：倍率、会员单价、模型牌价、逐模型积分回归
6. 聚合：整数索引、会话打包、日聚合、Agent/项目汇总
7. Skill 事件绑定 Agent 索引；尝试加载本机 Skill 元信息
8. 组装 payload（gen / agents / models / projects / sess / daily / _meta / _skills ...）
9. 若指定 --json-data → 只导出 JSON 并结束
10. 渲染：wd 模式内嵌依赖，legacy 模式单占位符替换
11. 写 HTML；可选 --archive 复制一份带日期的快照
12. 打印各 Agent 会话/请求数与总 Token
```

值得注意的细节：第 3 步"探测失败静默跳过"，因为"用户没装某个工具是常态，不是故障"；但"探测成功却没 token"会保留在报告里并标注「无 token 数据」，不拿 0 冒充。

## 11. 关键工程决策

| 决策 | 做法 | 为什么 |
|---|---|---|
| 不做代理，只读日志 | 事后解析本地文件 | 不改用户工作流，可回溯历史，隐私风险低 |
| Adapter + Factory | 一个 Agent 一个适配器 | 新增 Agent 只改两处，不动主流程 |
| 字段名压到最短 | `tt / it / ot / ch / cw / th` | 单文件交付，几万条请求的体积敏感 |
| 整数索引 | 模型/项目/Agent 全部映射为整数 | 同上，显著压缩 JSON |
| `None` 与 `0` 分离 | 前端「—」vs 真实 0 | 成本审计不能把"未知"伪装成"零" |
| 逐模型回归 | 每个模型独立拟合三系数 | 全局倍率公式误差太大（R² 0.47 → 0.99+） |
| 三级价格回退 | 实时抓取 → 缓存 → 内置表 | 官网改版/断网时看板仍可用 |
| 耗时只挂末条 | 同一 cid 只在最后一条 LLM 调用上记 `dur` | 多 step 请求否则会被重复计时 N 倍 |
| sid 统一截 8 位 | 采集与聚合都按 8 位 | 修复"工具统计永远为 0"的旧 bug |
| UTC 显式解析 | `Z` 结尾补 `+00:00` | 避免 GMT+8 机器整体偏移 8 小时 |
| 单文件内嵌 vendor | 2.2MB 依赖进 HTML | 交付物只有一个文件，离线可用 |
| 双 UI 并存 | wd 默认，legacy 保留 | 新体验不破坏旧用户习惯 |
| 历史快照 | `--archive` 按日期另存 | 想留趋势时有据可查，且同日自动加后缀不覆盖 |

## 12. 设计亮点

1. **诚实优先的数据哲学**。`None` 与 `0` 的区分贯穿全链路，甚至专门写进文档和注释。这比任何图表都更能建立信任。
2. **扩展成本被压到最低**。两步接入新 Agent，且不需要改编排、入口或前端。
3. **能力矩阵而非功能清单**。文档明确区分"实测通过 / 按公开格式实现 / 模拟验证"，不把未验证写成已支持。
4. **单文件交付**。在"要离线、要能发给别人"的场景下，这是最省心的形态。
5. **成本口径做了真正的建模**。从拍脑袋倍率升级到逐模型回归，是把"估算"做成"可审计"的关键一步。
6. **Trae 本地解密**。不依赖第三方工具，页级解密 + WAL 叠加，全程内存，兼顾能力与隐私。
7. **前端派生数据缓存**。`range|day|agent` 三元组缓存 + 无全局可变状态，避免多视图口径漂移。
8. **文档即运维手册**。SKILL.md 里把固定入口、每日自动化、防重复、防堆积都写成了硬规则，考虑到了"跑起来之后怎么长期维护"。

## 13. 局限与风险

| 风险 | 说明 | 影响 |
|---|---|---|
| 强依赖私有日志格式 | 各家格式变更会导致适配器失效 | 需要持续维护 |
| "请求"口径 | KPI 里的"请求"实际是 LLM 调用次数，真实用户请求需按 `conversationRequestId` 去重 | 容易误读 |
| 耗时采样偏少 | 只有日志带完整发送/结束时间的请求才计入 | AI 耗时指标代表性有限 |
| 未实机验证的适配器 | CodeBuddy / Codex / Claude / Qoder 部分只做了模拟或公开格式验证 | 首次使用需核对数值 |
| 抓取链路脆弱 | 官网结构改版会让实时抓价失效 | 降级为缓存/内置表，标注来源 |
| 无秒级实时 | 每次运行全量重采并覆盖写出 | 需要常驻服务才能"打开即最新" |
| Trae 解密成本 | 约 9 秒/次；非 Windows 需 `cryptography` | 首次生成有等待 |
| 单文件体积 | vendor 约 2.2MB 全部内嵌 | HTML 较大，低配设备打开略慢 |
| 会话标题启发式 | 依赖用户消息文本结构 | 极端格式下可能兜底为「(无标题会话)」 |

## 14. 可复用的经验清单

如果你要做类似的"多源数据 → 单文件看板"工具，这份清单可以直接抄：

1. **先定统一 schema，再写适配器**。schema 是契约，适配器只是翻译。
2. **把"未知"建模成 `None`，不要用 0**。展示层用「—」表达，别让用户误判。
3. **能力矩阵要区分验证等级**。实测、公开格式、模拟数据分开标注。
4. **数据压缩优先于图表美化**。整数索引 + 短字段名，是单文件交付的前提。
5. **价格/配置一律三级回退**：实时 → 缓存 → 内置兜底，保证离线可用。
6. **跨层 bug 往往出在"截断长度不一致"**。统一 ID 截断规则并写进注释。
7. **时间戳带时区必须显式解析**。`Z` = UTC，不要交给本机时区。
8. **多 step 请求的耗时只挂末条**，否则会成倍放大。
9. **给"长期运行"设计规则**：固定入口、定时刷新、防重复、防堆积，写进 Skill 文档。
10. **注释写"为什么"而不是"是什么"**。这个项目的注释大量记录了口径陷阱和旧 bug，维护价值很高。

## 15. 快速上手与扩展方式

### 15.1 安装与运行

```bash
# 克隆（GitHub 不通时用 Gitee 备用地址）
git clone --depth 1 https://github.com/wordyhuang/lin-token-dashboard-skill.git <skills目录>/lin-token-dashboard

# 生成看板（默认输出 ./token-dashboard.html，工作台界面）
python scripts/gen_dashboard.py

# 指定输出并留当日快照
python scripts/gen_dashboard.py --out token-dashboard.html --archive

# 只采指定 Agent，断网模式
python scripts/gen_dashboard.py --only workbuddy,trae --offline
```

验证是否装好：能正常输出数字即成功；若提示"一个受支持 Agent 都没找到"，说明本机没有产生过受支持 Agent 的日志，不是安装问题。

### 15.2 常用参数

| 参数 | 作用 |
|---|---|
| `--out <路径>` | 输出 HTML 路径 |
| `--archive` | 生成后按日期另存快照到 `history/` |
| `--archive-dir <目录>` | 自定义快照目录 |
| `--projects <目录>` | 覆盖 WorkBuddy 日志目录 |
| `--only <agent列表>` | 只采指定 Agent |
| `--offline` | 跳过联网抓价 |
| `--json-data <路径>` | 只导出采集 JSON，排查数据问题 |
| `--ui <wd\|legacy>` | 工作台 / 原单页看板 |
| `--quiet` | 只输出结果数字 |

### 15.3 扩展一个新 Agent（两步）

**第一步**：在 `scripts/providers/` 新建适配器，继承 `UsageAdapter`，实现 `detect()` 与 `collect()`，把源格式翻译成统一记录。

```python
class MyAgent(UsageAdapter):
    name = 'myagent'
    label = 'MyAgent'

    def detect(self):
        return os.path.isdir(self.root)

    def collect(self):
        records, sessions, notes = [], [], []
        # 解析日志 → 归一化为 tt / it / ot / ch / cw / th / credit / dur / ok
        return records, sessions, notes
```

**第二步**：在 `providers/__init__.py` 的 `build_factory()` 里注册一行。

```python
f.register('myagent', MyAgent, {'root': '~/.myagent/logs'})
```

注册后自动纳入采集、筛选和看板展示，不需要改 `collect_all()`、入口或前端。

## 16. 附录：文件职责表

| 文件 | 职责 |
|---|---|
| `SKILL.md` | Skill 主文档：执行步骤、能力、口径、注意事项 |
| `readme.md` | 面向人的项目说明与安装提示词 |
| `scripts/gen_dashboard.py` | 主入口：参数 → 采集 → 定价 → 聚合 → 渲染 → 写文件 |
| `scripts/providers/base.py` | 统一记录 schema、时间/模型/技能工具函数、`UsageAdapter` 基类 |
| `scripts/providers/factory.py` | 适配器工厂：注册、造实例、only 过滤 |
| `scripts/providers/__init__.py` | 内置注册清单 + 采集编排 `collect_all()` |
| `scripts/providers/workbuddy.py` | WorkBuddy 解析：usage、credit、耗时、标题、Skill 事件、上下文 |
| `scripts/providers/codebuddy.py` | 复用 WorkBuddy 解析，只换根目录 |
| `scripts/providers/dsh.py` | zstd 解压 + usage 归一化 + step 耗时 |
| `scripts/providers/codex.py` | 累计 token 差分 |
| `scripts/providers/claude.py` | 缓存三字段解析 |
| `scripts/providers/qoder.py` | IDE SQLite（真实 token）+ CLI 转录（仅会话） |
| `scripts/providers/trae_native.py` | SQLCipher 页级解密直读（默认 Trae 适配器） |
| `scripts/providers/trae.py` / `trae_db.py` | 可选降级方案（仅会话 / Node 桥接） |
| `scripts/aggregate.py` | 跨 Agent 汇总、会话打包、日聚合、项目维度、覆盖说明 |
| `scripts/pricing.py` | 倍率、会员单价、牌价、LiteLLM 抓取、逐模型回归 |
| `scripts/skill_catalog.py` | 汇总本机 Skill 元信息，注入 `_skillInfo` |
| `scripts/scan.py` | 旧版单 Agent 扫描器（兼容保留，非主链路） |
| `assets/dashboard_template_v2.html` | 工作台骨架与样式（占位符注入） |
| `assets/dashboard_app.js` | 数据派生、侧边栏、Vue 组件、全部图表 |
| `assets/dashboard_template.html` | legacy 单页看板模板 |
| `assets/vendor/` | Vue3 / Element Plus / Icons / WorkDesktop UMD 与主题 CSS |
| `references/providers.md` | 各家日志格式与采集能力矩阵 |
| `scripts/*.json` | 倍率 / 会员单价 / 牌价离线缓存 |
| `_mock/` | Codex / Claude 适配器验证用的模拟日志 |

---

## 版本变更说明

### V_1.0（2026-12-04）

- 首版拆解报告。
- 相较上一版本：此前无此文档，本次为首次创建；覆盖项目定位、仓库画像、五层架构、八个适配器、数据口径、定价体系、聚合与渲染、运行流程、工程决策、亮点、风险、可复用经验、上手与文件职责表。

> 说明：本报告基于仓库 `main` 分支当前快照（SKILL.md 版本 2.1.0）与源码静态阅读整理；文中"实测"数据引自项目文档自述，未在本机重新执行采集验证。
