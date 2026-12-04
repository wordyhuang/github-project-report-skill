# github-project-report-skill

把一个 GitHub 仓库整理成可读的项目报告：`SKILL.md` 定义报告怎么写，`github_report.py` 负责把写报告需要的材料抓下来。

报告固定七部分：项目是什么、解决什么问题、解决思路、具体办法、如何使用、项目口碑如何、其他说明。所有判断要求能回到仓库原文，引用逐字保留并标注出处。

## 交给 AI 助手

把下面这段话和仓库地址一起发给支持 Skill 的 AI 助手：

```text
安装 github-project-report 技能，仓库地址：
https://gitee.com/wordy_huang/github-project-report-skill.git

步骤：
1. 把仓库克隆到你的 skills 目录，目录名用 github-project-report。
2. 读取 github-project-report/SKILL.md，按里面的七部分结构、三档采集深度和引用规则执行。
3. 先问我选 lite、standard 还是 full，再运行 github_report.py 采集。
4. 按 SKILL.md 输出报告，最后逐项执行自检清单。
```

助手不具备克隆能力时，把仓库文件下载到本地，再让它读取 `SKILL.md`。

| 文档信息 | |
| --- | --- |
| 创建时间 | 2026-12-04 17:40:28 |
| 最后修改 | 2026-12-04 23:07:22 |
| 版本 | V1.1 |
| 适用对象 | 需要快速评估或上手一个开源项目的开发者 |
| 核心目标 | 采集仓库材料，并按统一结构写出有出处的项目报告 |

## 组成

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 报告规范：七部分结构、三档采集深度、项目口碑判断口径、原文引用规则、教育者视角写作规范、生成流程与自检清单 |
| `github_report.py` | 采集脚本：调用 GitHub API 获取仓库数据，产出 JSON 与 Markdown 汇总 |

两者可以分开用。只跑脚本能得到原始材料；把 `SKILL.md` 交给支持 Skill 的 AI 助手，由它依据材料撰写报告。

## 环境

Python 3.10 及以上，只用标准库，没有第三方依赖。公开仓库无需 Token；私有仓库或频繁调用触发限流时，提供 GitHub Personal Access Token。

Token 的传递顺序为 `--token`、环境变量 `GITHUB_TOKEN`、环境变量 `GH_TOKEN`。

## 快速开始

```bash
git clone https://gitee.com/wordy_huang/github-project-report-skill.git
cd github-project-report-skill

python github_report.py https://github.com/psf/requests --depth lite
```

默认在 `./requests-report/` 下生成两个文件：

```text
requests-report/
├── collected_data.json     原始数据，供后续撰写使用
└── collected_summary.md    可读汇总，首行记录采集深度
```

`collected_summary.md` 末尾有一节“如何提升输出内容”，按当前档位给出升级命令。

## 采集深度

| 档位 | 采集内容 | 需要 Token | 适用场景 |
| --- | --- | --- | --- |
| `lite`（默认） | 仓库元数据、README、外部链接 | 否 | 先判断项目是什么 |
| `standard` | 加关键配置文件、`docs/`、目录结构、示例目录清单、源码入口与核心模块 | 否，有 Token 可提高限额 | 写完整报告 |
| `full` | 加未关闭 Issue 前 10 条（含正文）、最近关闭 Issue 前 10 条（含正文）、最近 5 个 Release | 是 | 需要维护状态、用户口碑与版本变化 |

同一输出目录上提高档位重跑即可升级，已采集的内容走缓存，不会重复请求。`full` 未提供 Token 时自动降级为 `standard`，并在输出中给出警告。

## 参数

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `url` | 必填 | 仓库地址，支持带路径、查询串和锚点的写法 |
| `--depth`, `-d` | `lite` | `lite`、`standard`、`full` |
| `--output-dir`, `-o` | `./{repo}-report` | 输出目录 |
| `--token`, `-t` | 无 | GitHub Token |
| `--format`, `-f` | `html` | `html`、`md`、`json`，写入元数据，供撰写报告时取用 |
| `--language`, `-l` | `zh` | `zh`、`en` |
| `--max-readme-chapters` | `20` | README 保留的最大章节数 |
| `--no-cache` | 关闭 | 忽略本地缓存，强制重新请求 |
| `--verbose`, `-v` | 关闭 | 输出调试信息 |
| `--quiet`, `-q` | 关闭 | 只输出错误 |

本地缓存位于 `~/.cache/github-report-skill`，数据不长期保留，需要最新内容时加 `--no-cache`。

## 典型用法

只判断项目是否值得继续了解：

```bash
python github_report.py https://github.com/owner/repo --depth lite
```

写完整报告，需要源码与文档佐证：

```bash
python github_report.py https://github.com/owner/repo --depth standard -o repo-report
```

连 Issue 和 Release 一起看：

```bash
python github_report.py https://github.com/owner/repo --depth full --token ghp_xxx -o repo-report
```

从 `lite` 直接升到 `full` 也可以，缓存会复用已有结果：

```bash
python github_report.py https://github.com/owner/repo --depth full --token ghp_xxx -o repo-report
```

## 配合 AI 使用

把 `SKILL.md` 放入助手的 skills 目录，或直接让助手读取该文件，然后给出仓库链接。助手会先确认采集深度，再运行脚本、整理证据、按七部分撰写。

报告输出为 Markdown 或 HTML。HTML 版式由 `md2htmlSkill` 转换，正文规则以 `SKILL.md` 为准。

## 行为说明

- README 有中文版时优先取中文版。
- `raw.githubusercontent.com` 不可达时自动改用 GitHub contents API，仍能取到文件，但会消耗 API 配额。
- 采集只覆盖选定的档位，缺少的部分在报告中标注“该档未采集”，不用常识补写。
- 报告不评价项目好坏，README 与代码冲突时以代码为准并写出冲突点。

## 版本变更

V1.0：初版，含 AI 助手安装提示，以及项目组成、环境要求、采集深度、参数与典型用法。
