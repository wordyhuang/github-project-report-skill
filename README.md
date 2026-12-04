# GitHub 项目报告生成工具

将 GitHub 仓库拆解为结构化可读报告的命令行工具。

## 用途

当用户给出 GitHub 链接并要求简介、解读、拆解、报告或教程时使用本工具生成报告。

## 功能特性

- 自动获取 GitHub 仓库的 README 和关键文件
- 提取目录结构和源码文件
- 获取 Issues 和 Releases 信息
- 提取外部链接和文档
- 支持缓存机制加速重复查询
- 支持自定义 GitHub Token 提升 API 限制

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

```bash
python github_report.py <github_url> [--depth <shallow|medium|deep>] [--token <github_token>] [--lang <zh|en>] [--format <markdown|text|json>] [--output <dir>]
```

### 参数说明

- `github_url`: GitHub 仓库地址
- `--depth`: 采集深度 (shallow/medium/deep)，默认为 shallow
- `--token`: GitHub Personal Access Token（可选，用于提升 API 限制）
- `--lang`: 输出语言 (zh/en)，默认为 zh
- `--format`: 输出格式 (markdown/text/json)，默认为 markdown
- `--output`: 输出目录，默认为 ./output

## 输出结构

报告包含以下六部分：

1. **项目是什么** - 项目简介和基本描述
2. **项目解决什么问题** - 解决的问题和痛点
3. **项目的解决思路** - 整体的解决思路
4. **解决这些问题的具体办法** - 具体的实现方法和功能
5. **使用者应该如何使用** - 使用指南和示例
6. **其他必要说明** - 注意事项和其他补充信息

报告中会逐段引用仓库原文并标注出处。

## 写作规范

- 去掉 AI 味，保持自然语言风格
- 句子简洁有力，避免冗长表达
- 保留关键术语和概念
- 使用主动语态

## 依赖

- Python 3.8+
- requests
- 其他依赖见 requirements.txt

## 许可证

根据原仓库的许可证而定。