#!/usr/bin/env python3
"""
GitHub Project Report Skill — 自动化信息收集器（增强版）

用法:
    python github_report.py <github_url> [选项]

示例:
    python github_report.py https://github.com/calesthio/OpenMontage --depth lite
    python github_report.py https://github.com/calesthio/OpenMontage --depth standard
    python github_report.py https://github.com/calesthio/OpenMontage --depth full --token ghp_xxx
    python github_report.py https://github.com/calesthio/OpenMontage -v --max-readme-chapters 10
    python github_report.py https://github.com/calesthio/OpenMontage --language en --format md
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

# ========== 配置 ==========
README_CANDIDATES = [
    "README_zh-CN.md",
    "README_zh.md",
    "README_CN.md",
    "README.md",
    "readme.md",
    "Readme.md",
    "README.rst",
    "README",
]

KEY_FILES = [
    "config.yaml",
    "config.json",
    "pyproject.toml",
    "package.json",
    "Makefile",
    "setup.py",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "Dockerfile",
    ".env.example",
    "AGENT_GUIDE.md",
    "PROJECT_CONTEXT.md",
    "ARCHITECTURE.md",
    "CONTRIBUTING.md",
    "LICENSE",
]

DOCS_KEY_FILES = [
    "ARCHITECTURE.md",
    "PROVIDERS.md",
    "API.md",
    "DEPLOYMENT.md",
    "DESIGN.md",
    "TROUBLESHOOTING.md",
]

# 示例目录：只获取文件清单，供报告第五部分「使用实例」取材
EXAMPLE_DIRS = ["examples", "example", "demo", "demos", "samples"]

# 源码采集：入口文件优先，最多 6 个，单文件超过 100KB 截断
SOURCE_ROOTS = ["src", "lib", "app", "pkg", "cmd", "internal"]
SOURCE_FILE_LIMIT = 6
SOURCE_FILE_MAX_BYTES = 100_000
SOURCE_EXTS = {".py", ".js", ".ts", ".mjs", ".cjs", ".go", ".rs", ".java", ".rb", ".php"}
ENTRY_NAME_HINTS = {"main", "cli", "app", "index", "server", "core", "run", "agent"}
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", "third_party", "testdata", "fixtures", ".git", ".github"}
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tar",
    ".whl", ".jar", ".so", ".dll", ".exe", ".bin", ".mp4", ".mp3", ".woff", ".woff2", ".ttf",
}

# Issue 与 Release 只在 full 档且提供 token 时采集，避免无 token 触发限流
ISSUE_LIMIT = 10
CLOSED_ISSUE_LIMIT = 10
ISSUE_BODY_MAX_CHARS = 1200
RELEASE_LIMIT = 5

# 采集深度：lite 只读元数据与 README；standard 为无 Token 条件下的最大范围；full 额外取未关闭 Issue、已关闭 Issue 与 Release
DEPTH_CHOICES = ["lite", "standard", "full"]
DEPTH_STEPS = {"lite": 2, "standard": 7, "full": 10}

GITHUB_API_BASE = "https://api.github.com/repos"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com"

CACHE_DIR = Path.home() / ".cache" / "github-report-skill"

# raw.githubusercontent.com 不可达时置为 True，后续文件直接走 contents API
_raw_down = False


# ========== 国际化 ==========
_I18N = {
    "zh": {
        "debug": "调试",
        "warn": "警告",
        "error": "错误",
        "rate_limit": "GitHub API 请求频率超限。请使用 --token 传入 Personal Access Token 以提高限额。",
        "parse_url_fail": "无法解析 GitHub URL: {url}",
        "collecting": "[→] 正在收集 {owner}/{repo} 的信息...",
        "step_meta": "  [{idx}/{total}] 获取仓库元数据...",
        "step_readme": "  [{idx}/{total}] 获取 README...",
        "found_readme": "      ✓ 找到 {filename} ({chars} 字符, {chapters} 个章节)",
        "no_readme": "      ✗ 未找到 README",
        "step_keyfiles": "  [{idx}/{total}] 获取关键配置文件...",
        "found_keyfiles": "      ✓ 找到 {count} 个文件: {files}",
        "no_keyfiles": "      ✗ 未找到关键配置文件",
        "step_docs": "  [{idx}/{total}] 获取 docs/ 文档...",
        "found_docs": "      ✓ 找到 {count} 个 docs 文件: {files}",
        "no_docs": "      ✗ 未找到 docs/ 文档",
        "step_dir": "  [{idx}/{total}] 获取目录结构...",
        "found_dir": "      ✓ 根目录共 {count} 项",
        "step_examples": "  [{idx}/{total}] 获取示例目录清单...",
        "found_examples": "      ✓ 找到示例目录: {dirs}",
        "no_examples": "      ✗ 未找到示例目录",
        "step_source": "  [{idx}/{total}] 获取源码入口与核心模块...",
        "found_source": "      ✓ 找到 {count} 个源码文件: {files}",
        "no_source": "      ✗ 未找到源码文件",
        "step_issues": "  [{idx}/{total}] 获取未关闭 Issue 摘要与正文...",
        "found_issues": "      ✓ 未关闭 issue 约 {count}{capped} 条，记录前 {items} 条",
        "skip_issues": "      跳过 Issue 采集（未提供 token）",
        "no_issues": "      ✗ 未找到未关闭 Issue",
        "step_closed_issues": "  [{idx}/{total}] 获取最近关闭 Issue 摘要与正文...",
        "found_closed_issues": "      ✓ 最近关闭 issue {count} 条，记录修复线索",
        "skip_closed_issues": "      跳过已关闭 Issue 采集（未提供 token）",
        "no_closed_issues": "      ✗ 未找到已关闭 Issue",
        "step_releases": "  [{idx}/{total}] 获取最近 Release...",
        "found_releases": "      ✓ 记录最近 {count} 个 Release",
        "skip_releases": "      跳过 Release 采集（未提供 token）",
        "no_releases": "      ✗ 未找到 Release",
        "saved_json": "[✓] JSON 数据: {path}",
        "saved_md": "[✓] Markdown 汇总: {path}",
        "done": "[✓] 信息收集完成。数据保存在: {dir}/",
        "hint_html": "    格式偏好: HTML。按七部分撰写报告：项目是什么 / 解决什么问题 / 解决思路 / 具体办法 / 使用实例 / 项目口碑如何 / 其他说明。",
        "hint_md": "    格式偏好: Markdown。按七部分撰写报告：项目是什么 / 解决什么问题 / 解决思路 / 具体办法 / 使用实例 / 项目口碑如何 / 其他说明。",
        "hint_default": "    接下来按七部分结构撰写报告：项目是什么 / 解决什么问题 / 解决思路 / 具体办法 / 使用实例 / 项目口碑如何 / 其他说明。",
        "dir_label": "目录",
        "file_label": "文件",
        "summary_title": "信息收集汇总",
        "summary_repo": "仓库",
        "summary_stars": "Stars",
        "summary_forks": "Forks",
        "summary_license": "License",
        "summary_lang": "Language",
        "summary_branch": "Default Branch",
        "section_readme": "README",
        "section_docs": "docs/ 文档",
        "section_examples": "示例目录",
        "section_source": "源码入口与核心模块",
        "section_issues": "未关闭 Issue（前 10 条，含正文摘要）",
        "section_closed_issues": "最近关闭 Issue（前 10 条，含正文摘要）",
        "section_releases": "最近 Release",
        "section_links": "外部链接",
        "issue_open_count": "未关闭 issue 约 {count}{capped} 条（最多统计 100 条）",
        "issue_comments": "{count} 条评论",
        "release_published": "发布时间",
        "section_keyfiles": "关键配置文件",
        "section_dir": "目录结构",
        "depth_lite": "简略：仅元数据与 README 等介绍文件",
        "depth_standard": "标准：无 Token 条件下能取到的最大范围",
        "depth_full": "完整：Token 参与，含未关闭 Issue、已关闭 Issue 与 Release",
        "depth_label": "深度",
        "summary_depth": "采集深度",
        "full_needs_token": "完整模式需要 Token（--token 或环境变量 GITHUB_TOKEN），已降级为标准模式。",
        "depth_hint_lite": "    当前为简略模式。如需更多内容，可改用 --depth standard 或 --depth full。",
        "depth_hint_standard": "    当前为标准模式。如需未关闭 Issue、已关闭 Issue 与 Release，可改用 --depth full 并提供 Token。",
        "section_upgrade": "如何提升输出内容",
        "upgrade_state_lite": "当前为简略档，只采集了仓库元数据与 README。",
        "upgrade_state_standard": "当前为标准档，已采集配置、docs/、目录、示例与源码，未采集未关闭 Issue、已关闭 Issue 与 Release。",
        "upgrade_state_full": "当前为完整档，已是最高深度。",
        "upgrade_cmd_standard": "- 升级到标准档（增加关键配置、docs/、目录结构、示例目录、源码入口）：`python github_report.py {url} --depth standard -o {out}`",
        "upgrade_cmd_full": "- 升级到完整档（增加未关闭 Issue、已关闭 Issue 与 Release，需要 Token）：`python github_report.py {url} --depth full --token <token> -o {out}`",
        "upgrade_cache_note": "- 对同一输出目录重跑即可，已采集内容会命中缓存；要强制拉取最新数据，加 `--no-cache`。",
    },
    "en": {
        "debug": "DEBUG",
        "warn": "WARN",
        "error": "ERROR",
        "rate_limit": "GitHub API rate limit exceeded. Use --token with a Personal Access Token to increase the quota.",
        "parse_url_fail": "Unable to parse GitHub URL: {url}",
        "collecting": "[→] Collecting info for {owner}/{repo}...",
        "step_meta": "  [{idx}/{total}] Fetching repository metadata...",
        "step_readme": "  [{idx}/{total}] Fetching README...",
        "found_readme": "      ✓ Found {filename} ({chars} chars, {chapters} chapters)",
        "no_readme": "      ✗ README not found",
        "step_keyfiles": "  [{idx}/{total}] Fetching key config files...",
        "found_keyfiles": "      ✓ Found {count} files: {files}",
        "no_keyfiles": "      ✗ No key config files found",
        "step_docs": "  [{idx}/{total}] Fetching docs/ documents...",
        "found_docs": "      ✓ Found {count} docs files: {files}",
        "no_docs": "      ✗ No docs/ documents found",
        "step_dir": "  [{idx}/{total}] Fetching directory structure...",
        "found_dir": "      ✓ Root directory has {count} items",
        "step_examples": "  [{idx}/{total}] Fetching example directory listings...",
        "found_examples": "      ✓ Found example directories: {dirs}",
        "no_examples": "      ✗ No example directories found",
        "step_source": "  [{idx}/{total}] Fetching source entry and core modules...",
        "found_source": "      ✓ Found {count} source files: {files}",
        "no_source": "      ✗ No source files found",
        "step_issues": "  [{idx}/{total}] Fetching open issue summaries and bodies...",
        "found_issues": "      ✓ About {count}{capped} open issues, recorded first {items}",
        "skip_issues": "      Skipping issue collection (no token provided)",
        "no_issues": "      ✗ No open issues found",
        "step_closed_issues": "  [{idx}/{total}] Fetching recently closed issue summaries and bodies...",
        "found_closed_issues": "      ✓ Recorded {count} recently closed issues",
        "skip_closed_issues": "      Skipping closed issue collection (no token provided)",
        "no_closed_issues": "      ✗ No closed issues found",
        "step_releases": "  [{idx}/{total}] Fetching recent releases...",
        "found_releases": "      ✓ Recorded latest {count} releases",
        "skip_releases": "      Skipping release collection (no token provided)",
        "no_releases": "      ✗ No releases found",
        "saved_json": "[✓] JSON data: {path}",
        "saved_md": "[✓] Markdown summary: {path}",
        "done": "[✓] Collection complete. Data saved to: {dir}/",
        "hint_html": "    Format preference: HTML. Write the report in seven parts: what it is / what problem it solves / approach / concrete methods / usage examples / user feedback / other notes.",
        "hint_md": "    Format preference: Markdown. Write the report in seven parts: what it is / what problem it solves / approach / concrete methods / usage examples / user feedback / other notes.",
        "hint_default": "    Next, write the report in seven parts: what it is / what problem it solves / approach / concrete methods / usage examples / user feedback / other notes.",
        "dir_label": "DIR",
        "file_label": "FILE",
        "summary_title": "Information Collection Summary",
        "summary_repo": "Repository",
        "summary_stars": "Stars",
        "summary_forks": "Forks",
        "summary_license": "License",
        "summary_lang": "Language",
        "summary_branch": "Default Branch",
        "section_readme": "README",
        "section_docs": "docs/ Documents",
        "section_examples": "Example Directories",
        "section_source": "Source Entry and Core Modules",
        "section_issues": "Open Issues (Top 10, with body excerpts)",
        "section_closed_issues": "Recently Closed Issues (Top 10, with body excerpts)",
        "section_releases": "Recent Releases",
        "section_links": "External Links",
        "issue_open_count": "About {count}{capped} open issues (counts up to 100)",
        "issue_comments": "{count} comments",
        "release_published": "Published",
        "section_keyfiles": "Key Config Files",
        "section_dir": "Directory Structure",
        "depth_lite": "Lite: metadata and README only",
        "depth_standard": "Standard: maximum content available without a token",
        "depth_full": "Full: token-enabled, includes open issues, closed issues and releases",
        "depth_label": "Depth",
        "summary_depth": "Collection Depth",
        "full_needs_token": "Full mode requires a token (--token or GITHUB_TOKEN). Downgraded to standard mode.",
        "depth_hint_lite": "    Lite mode. Use --depth standard or --depth full for more content.",
        "depth_hint_standard": "    Standard mode. Use --depth full with a token for open issues, closed issues and releases.",
        "section_upgrade": "How to Get More Content",
        "upgrade_state_lite": "This is the lite level: metadata and README only.",
        "upgrade_state_standard": "This is the standard level: configs, docs/, directory, examples and source are included; open issues, closed issues and releases are not.",
        "upgrade_state_full": "This is the full level, the maximum depth.",
        "upgrade_cmd_standard": "- Upgrade to standard (adds key configs, docs/, directory structure, examples, source entry points): `python github_report.py {url} --depth standard -o {out}`",
        "upgrade_cmd_full": "- Upgrade to full (adds open issues, closed issues and releases; requires a token): `python github_report.py {url} --depth full --token <token> -o {out}`",
        "upgrade_cache_note": "- Re-run against the same output directory; cached files are reused. Add `--no-cache` to force fresh data.",
    },
}


def _T(key: str, lang: str = "zh", **kwargs) -> str:
    """获取国际化文本。"""
    text = _I18N.get(lang, _I18N["zh"]).get(key, key)
    if kwargs:
        return text.format(**kwargs)
    return text


# ========== 日志工具 ==========
class Logger:
    def __init__(self, verbose: bool = False, quiet: bool = False, lang: str = "zh"):
        self.verbose = verbose
        self.quiet = quiet
        self.lang = lang

    def debug(self, msg: str) -> None:
        if self.verbose and not self.quiet:
            print(f"[{_T('debug', self.lang)}] {msg}")

    def info(self, msg: str) -> None:
        if not self.quiet:
            print(msg)

    def warn(self, msg: str) -> None:
        if not self.quiet:
            print(f"[{_T('warn', self.lang)}] {msg}", file=sys.stderr)

    def error(self, msg: str) -> None:
        if not self.quiet:
            print(f"[{_T('error', self.lang)}] {msg}", file=sys.stderr)


# ========== 缓存工具 ==========
def cache_path(url: str) -> Path:
    h = hashlib.sha256(url.encode()).hexdigest()[:16]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{h}.json"


def load_cache(url: str) -> str | None:
    cp = cache_path(url)
    if cp.exists():
        try:
            data = json.loads(cp.read_text(encoding="utf-8"))
            return data.get("content")
        except Exception:
            pass
    return None


def save_cache(url: str, content: str, etag: str | None = None) -> None:
    cp = cache_path(url)
    try:
        cp.write_text(
            json.dumps({"url": url, "etag": etag, "content": content}, ensure_ascii=False),
            encoding="utf-8",
        )
    except Exception:
        pass


# ========== 网络工具 ==========
def fetch_text(url: str, timeout: int = 15, token: str | None = None, use_cache: bool = True, logger: Logger | None = None) -> tuple[str | None, str | None]:
    """获取 URL 的文本内容。返回 (内容, 错误提示)。"""
    log = logger or Logger()
    global _raw_down

    # 缓存命中
    if use_cache:
        cached = load_cache(url)
        if cached is not None:
            log.debug(f"cache hit: {url}")
            return cached, None

    # raw 域名已确认不可达，直接走 contents API
    if url.startswith(GITHUB_RAW_BASE) and _raw_down:
        api_content = _fetch_via_api(url, timeout, token, log)
        if api_content is not None and use_cache:
            save_cache(url, api_content)
        return api_content, None

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; GitHub-Report-Skill/2.0)",
        "Accept": "text/plain, text/html, application/json",
    }
    if token:
        headers["Authorization"] = f"token {token}"

    # 尝试 urllib
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                content = resp.read().decode("utf-8", errors="replace")
                etag = resp.headers.get("ETag")
                if use_cache:
                    save_cache(url, content, etag)
                return content, None
    except urllib.error.HTTPError as e:
        if e.code == 403:
            return None, _T("rate_limit", log.lang)
        if e.code == 404:
            return None, None  # 静默 404
        log.debug(f"urllib HTTPError {e.code} for {url}")
    except Exception as e:
        log.debug(f"urllib error for {url}: {e}")

    # 回退到 curl
    try:
        cmd = ["curl", "-sL", "--max-time", str(timeout)]
        if token:
            cmd.extend(["-H", f"Authorization: token {token}"])
        cmd.append(url)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 5,
        )
        if result.returncode == 0 and result.stdout:
            if use_cache:
                save_cache(url, result.stdout)
            return result.stdout, None
    except Exception as e:
        log.debug(f"curl error for {url}: {e}")

    # raw 域名不可达时，回退到 GitHub contents API
    if url.startswith(GITHUB_RAW_BASE):
        _raw_down = True
    api_content = _fetch_via_api(url, timeout, token, log)
    if api_content is not None:
        if use_cache:
            save_cache(url, api_content)
        return api_content, None

    return None, None


def fetch_json(url: str, timeout: int = 15, token: str | None = None, use_cache: bool = True, logger: Logger | None = None) -> dict[str, Any] | None:
    text, err = fetch_text(url, timeout, token, use_cache, logger)
    if err:
        return {"__error": err}
    if text:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    return None


def _fetch_via_api(url: str, timeout: int, token: str | None, log: Logger) -> str | None:
    """用 GitHub contents API 取 raw 地址对应的文件，base64 解码后返回。"""
    prefix = GITHUB_RAW_BASE + "/"
    if not url.startswith(prefix):
        return None

    parts = url[len(prefix):].split("/", 3)
    if len(parts) != 4:
        return None
    owner, repo, branch, path = parts

    api_url = f"{GITHUB_API_BASE}/{owner}/{repo}/contents/{path}?ref={branch}"
    data = fetch_json(api_url, timeout=timeout, token=token, use_cache=False, logger=log)
    if not isinstance(data, dict) or data.get("encoding") != "base64" or not data.get("content"):
        return None

    try:
        return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    except Exception:
        return None


# ========== 解析工具 ==========
def parse_github_url(url: str) -> tuple[str, str]:
    """从 GitHub URL 提取 owner 和 repo，兼容带 path/fragment 的 URL。"""
    patterns = [
        r"github\.com/([^/]+)/([^/]+?)(?:\.git)?(?:/|$|#)",
        r"github\.com/([^/]+)/([^/]+?)/?\?",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1), match.group(2)
    raise ValueError(f"无法解析 GitHub URL: {url}")


# ========== 数据获取 ==========
def find_readme(owner: str, repo: str, branch: str, token: str | None, use_cache: bool, logger: Logger) -> tuple[str, str] | None:
    """尝试多个 README 文件名，返回 (文件名, 内容)。"""
    for name in README_CANDIDATES:
        url = f"{GITHUB_RAW_BASE}/{owner}/{repo}/{branch}/{name}"
        content, err = fetch_text(url, token=token, use_cache=use_cache, logger=logger)
        if err:
            logger.warn(err)
        if content:
            return name, content
    return None


def fetch_single_file(url: str, filename: str, token: str | None, use_cache: bool, logger: Logger) -> tuple[str, str] | None:
    """获取单个文件，返回 (文件名, 内容)。"""
    content, err = fetch_text(url, token=token, use_cache=use_cache, logger=logger)
    if err:
        logger.warn(err)
    if content:
        return filename, content
    return None


def fetch_key_files(owner: str, repo: str, branch: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, str]:
    """并发获取关键配置文件。"""
    results: dict[str, str] = {}
    urls = [(f"{GITHUB_RAW_BASE}/{owner}/{repo}/{branch}/{fn}", fn) for fn in KEY_FILES]

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {
            executor.submit(fetch_single_file, url, fn, token, use_cache, logger): fn
            for url, fn in urls
        }
        for future in as_completed(futures):
            res = future.result()
            if res:
                results[res[0]] = res[1]

    return results


def fetch_docs_files(owner: str, repo: str, branch: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, str]:
    """获取 docs/ 子目录下的关键文档。"""
    results: dict[str, str] = {}

    # 先获取 docs/ 目录内容
    docs_api_url = f"{GITHUB_API_BASE}/{owner}/{repo}/contents/docs?ref={branch}"
    docs_list = fetch_json(docs_api_url, token=token, use_cache=use_cache, logger=logger)
    if not docs_list or not isinstance(docs_list, list):
        return results

    # 构建要获取的文件列表
    docs_files = []
    for item in docs_list:
        if item.get("type") != "file":
            continue
        name = item.get("name", "")
        if name.endswith(".md") or name in DOCS_KEY_FILES:
            docs_files.append(name)

    # 并发获取
    urls = [(f"{GITHUB_RAW_BASE}/{owner}/{repo}/{branch}/docs/{fn}", f"docs/{fn}") for fn in docs_files]
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = {
            executor.submit(fetch_single_file, url, fn, token, use_cache, logger): fn
            for url, fn in urls
        }
        for future in as_completed(futures):
            res = future.result()
            if res:
                results[res[0]] = res[1]

    return results


def fetch_example_listings(owner: str, repo: str, branch: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, list[str]]:
    """获取示例类目录（examples/、demo/ 等）的文件清单，不下载内容。"""
    results: dict[str, list[str]] = {}

    def _fetch(dirname: str) -> tuple[str, list[str]] | None:
        url = f"{GITHUB_API_BASE}/{owner}/{repo}/contents/{dirname}?ref={branch}"
        data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
        if isinstance(data, list):
            names = [str(item.get("name")) for item in data if item.get("name")]
            if names:
                return dirname, names[:50]
        return None

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(_fetch, dirname) for dirname in EXAMPLE_DIRS]
        for future in as_completed(futures):
            res = future.result()
            if res:
                results[res[0]] = res[1]

    return results


def _python_module_to_path(value: str) -> str | None:
    """把 pkg.module:func 或 pkg.module 转成源码路径。"""
    value = value.split("=")[-1].strip().strip("\"'")
    module = value.split(":")[0].strip()
    if not module or " " in module:
        return None
    return module.replace(".", "/") + ".py"


def _toml_script_values(text: str) -> list[str]:
    """提取 pyproject.toml 中 scripts 段声明的入口。"""
    values: list[str] = []
    for header in ("[project.scripts]", "[tool.poetry.scripts]", "[tool.poetry.plugins]"):
        start = text.find(header)
        if start == -1:
            continue
        block = text[start + len(header):]
        nxt = re.search(r"^\[", block, re.MULTILINE)
        if nxt:
            block = block[:nxt.start()]
        values.extend(m.group(1) for m in re.finditer(r'=\s*["\']([^"\']+)["\']', block))
    return values


def extract_entry_points(key_files: dict[str, str], directory: list[dict[str, Any]]) -> list[str]:
    """从依赖清单和根目录推断源码入口。"""
    candidates: list[str] = []

    def add(path: str) -> None:
        path = path.strip().strip("\"'")
        if path.startswith("./"):
            path = path[2:]
        if path and path not in candidates:
            candidates.append(path)

    pkg = key_files.get("package.json")
    if pkg:
        try:
            data = json.loads(pkg)
            for key in ("bin", "main", "module"):
                val = data.get(key)
                if isinstance(val, str):
                    add(val)
                elif isinstance(val, dict):
                    for v in val.values():
                        if isinstance(v, str):
                            add(v)
        except Exception:
            pass

    pyproject = key_files.get("pyproject.toml")
    if pyproject:
        for value in _toml_script_values(pyproject):
            path = _python_module_to_path(value)
            if path:
                add(path)

    setup_py = key_files.get("setup.py")
    if setup_py:
        for m in re.finditer(r"[\w.-]+\s*=\s*([\w.]+):([\w.]+)", setup_py):
            add(m.group(1).replace(".", "/") + ".py")

    if key_files.get("Cargo.toml"):
        add("src/main.rs")
        add("src/lib.rs")

    if key_files.get("go.mod"):
        add("main.go")

    for item in directory:
        if item.get("type") != "file":
            continue
        name = str(item.get("name", ""))
        if Path(name).stem.lower() in ENTRY_NAME_HINTS and Path(name).suffix.lower() in SOURCE_EXTS:
            add(name)

    return candidates


def _is_skipped_path(path: str) -> bool:
    parts = path.split("/")
    return any(p in SKIP_DIRS for p in parts) or Path(path).suffix.lower() in BINARY_EXTS


def fetch_source_files(owner: str, repo: str, branch: str, key_files: dict[str, str], directory: list[dict[str, Any]], token: str | None, use_cache: bool, logger: Logger) -> dict[str, str]:
    """按入口清单抓取源码，不足时从常见源码根目录补入口风格文件。"""
    candidates = [p for p in extract_entry_points(key_files, directory) if not _is_skipped_path(p)]

    if len(candidates) < SOURCE_FILE_LIMIT:
        root_names = [str(i.get("name")) for i in directory if i.get("type") == "dir"]
        roots = [r for r in SOURCE_ROOTS if r in root_names][:2]

        def _list(root: str) -> tuple[str, Any]:
            url = f"{GITHUB_API_BASE}/{owner}/{repo}/contents/{root}?ref={branch}"
            return root, fetch_json(url, token=token, use_cache=use_cache, logger=logger)

        listings: list[tuple[str, Any]] = []
        with ThreadPoolExecutor(max_workers=2) as executor:
            for res in executor.map(_list, roots):
                listings.append(res)

        for root, data in listings:
            if not isinstance(data, list):
                continue
            items = [i for i in data if i.get("type") == "file"]
            hinted = [i for i in items if Path(str(i.get("name"))).stem.lower() in ENTRY_NAME_HINTS]
            rest = [i for i in items if Path(str(i.get("name"))).suffix.lower() in SOURCE_EXTS]
            for item in hinted + rest:
                path = f"{root}/{item.get('name')}"
                if path in candidates or _is_skipped_path(path):
                    continue
                candidates.append(path)
                if len(candidates) >= SOURCE_FILE_LIMIT:
                    break

    candidates = candidates[:SOURCE_FILE_LIMIT]
    results: dict[str, str] = {}

    def _fetch(path: str) -> tuple[str, str] | None:
        url = f"{GITHUB_RAW_BASE}/{owner}/{repo}/{branch}/{urllib.parse.quote(path)}"
        content, err = fetch_text(url, token=token, use_cache=use_cache, logger=logger)
        if err:
            logger.warn(err)
        if not content:
            return None
        if len(content) > SOURCE_FILE_MAX_BYTES:
            content = content[:SOURCE_FILE_MAX_BYTES] + "\n... (truncated)"
        return path, content

    with ThreadPoolExecutor(max_workers=min(6, max(1, len(candidates)))) as executor:
        for res in executor.map(_fetch, candidates):
            if res:
                results[res[0]] = res[1]

    return results


def _summarize_issue(issue: dict[str, Any]) -> dict[str, Any]:
    """把 issue 压成报告可引用的字段，正文折叠空白后截断。"""
    body = re.sub(r"\s+", " ", issue.get("body") or "").strip()
    if len(body) > ISSUE_BODY_MAX_CHARS:
        body = body[:ISSUE_BODY_MAX_CHARS] + "…"
    return {
        "title": issue.get("title"),
        "body": body,
        "comments": issue.get("comments"),
        "labels": [label.get("name") for label in issue.get("labels", [])],
        "created_at": issue.get("created_at"),
        "closed_at": issue.get("closed_at"),
        "html_url": issue.get("html_url"),
    }


def fetch_issues(owner: str, repo: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, Any] | None:
    """获取未关闭 issue 数量、前 10 条标题与正文摘要，仅在提供 token 时调用。"""
    if not token:
        return None

    url = f"{GITHUB_API_BASE}/{owner}/{repo}/issues?state=open&per_page=100&sort=comments&direction=desc"
    data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
    if not isinstance(data, list):
        return None

    issues = [i for i in data if not i.get("pull_request")]
    items = [_summarize_issue(issue) for issue in issues[:ISSUE_LIMIT]]
    return {"open_count": len(issues), "capped": len(data) >= 100, "items": items}


def fetch_closed_issues(owner: str, repo: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, Any] | None:
    """获取最近关闭的 issue，用于判断哪些问题已修、哪些只是关闭，仅在提供 token 时调用。"""
    if not token:
        return None

    url = f"{GITHUB_API_BASE}/{owner}/{repo}/issues?state=closed&per_page=100&sort=updated&direction=desc"
    data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
    if not isinstance(data, list):
        return None

    issues = [i for i in data if not i.get("pull_request")]
    items = [_summarize_issue(issue) for issue in issues[:CLOSED_ISSUE_LIMIT]]
    return {"closed_count": len(data), "items": items}


def fetch_releases(owner: str, repo: str, token: str | None, use_cache: bool, logger: Logger) -> list[dict[str, Any]] | None:
    """获取最近几个 release 的说明，仅在提供 token 时调用。"""
    if not token:
        return None

    url = f"{GITHUB_API_BASE}/{owner}/{repo}/releases?per_page={RELEASE_LIMIT}"
    data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
    if not isinstance(data, list):
        return None

    return [
        {
            "tag_name": release.get("tag_name"),
            "name": release.get("name"),
            "published_at": release.get("published_at"),
            "html_url": release.get("html_url"),
            "body": (release.get("body") or "")[:2000],
        }
        for release in data[:RELEASE_LIMIT]
    ]


def extract_external_links(readme: tuple[str, str] | None, metadata: dict[str, Any]) -> list[dict[str, str]]:
    """从元数据和 README 中提取文档站、Wiki、演示等外部链接，只记录不抓取。"""
    links: list[dict[str, str]] = []
    repo_url = str(metadata.get("html_url") or "")

    def add(label: str, url: str) -> None:
        url = url.strip().rstrip(").,")
        if not url.startswith(("http://", "https://")):
            return
        if repo_url and url.rstrip("/") == repo_url.rstrip("/"):
            return
        if any(x in url for x in ("img.shields.io", "badge", "travis-ci", "circleci")):
            return
        if any(item["url"] == url for item in links):
            return
        links.append({"label": label.strip() or url, "url": url})

    if metadata.get("homepage"):
        add("Homepage", str(metadata["homepage"]))

    content = readme[1] if readme else ""
    keywords = ("doc", "wiki", "discord", "slack", "demo", "video", "youtube", "website", "homepage", "blog", "guide")

    for m in re.finditer(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", content):
        label, url = m.group(1), m.group(2)
        if any(k in (label + " " + url).lower() for k in keywords):
            add(label, url)

    for m in re.finditer(r"(?<![(\"'])(https?://[^\s<>)\]]+)", content):
        url = m.group(1)
        if any(k in url.lower() for k in keywords):
            add("", url)

    return links[:10]


def fetch_repo_metadata(owner: str, repo: str, token: str | None, use_cache: bool, logger: Logger) -> dict[str, Any]:
    """获取仓库元数据。"""
    url = f"{GITHUB_API_BASE}/{owner}/{repo}"
    data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
    if data is None:
        return {}
    if isinstance(data, dict) and "__error" in data:
        logger.error(data["__error"])
        return {}

    return {
        "name": data.get("name"),
        "full_name": data.get("full_name"),
        "description": data.get("description"),
        "stars": data.get("stargazers_count"),
        "forks": data.get("forks_count"),
        "language": data.get("language"),
        "license": data.get("license", {}).get("name") if data.get("license") else None,
        "default_branch": data.get("default_branch", "main"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
        "topics": data.get("topics", []),
        "homepage": data.get("homepage"),
        "html_url": data.get("html_url"),
    }


def fetch_directory_structure(owner: str, repo: str, branch: str, token: str | None, use_cache: bool, logger: Logger) -> list[dict[str, Any]]:
    """获取仓库根目录的文件列表。"""
    url = f"{GITHUB_API_BASE}/{owner}/{repo}/contents?ref={branch}"
    data = fetch_json(url, token=token, use_cache=use_cache, logger=logger)
    if isinstance(data, dict) and "__error" in data:
        logger.error(data["__error"])
        return []
    if isinstance(data, list):
        return [
            {
                "name": item.get("name"),
                "type": item.get("type"),
                "path": item.get("path"),
                "html_url": item.get("html_url"),
            }
            for item in data
        ]
    return []


# ========== 内容处理 ==========
def truncate_readme_by_chapters(content: str, max_chapters: int = 20) -> str:
    """基于 Markdown H2 章节智能截断 README，保留前 N 个章节。"""
    if not content:
        return content

    # 匹配 ## 开头的章节
    chapter_pattern = re.compile(r"^(##\s+.+)$", re.MULTILINE)
    matches = list(chapter_pattern.finditer(content))

    if len(matches) <= max_chapters:
        return content

    # 保留到第 N 个章节开头之前的内容
    cutoff = matches[max_chapters].start()
    truncated = content[:cutoff].rstrip()
    return truncated + f"\n\n... ({len(matches) - max_chapters} more chapters truncated)"


# ========== 输出保存 ==========
def save_collected_data(
    output_dir: Path,
    owner: str,
    repo: str,
    metadata: dict[str, Any],
    readme: tuple[str, str] | None,
    key_files: dict[str, str],
    docs_files: dict[str, str],
    examples: dict[str, list[str]],
    source_files: dict[str, str],
    issues: dict[str, Any] | None,
    closed_issues: dict[str, Any] | None,
    releases: list[dict[str, Any]] | None,
    external_links: list[dict[str, str]],
    directory: list[dict[str, Any]],
    depth: str,
    max_readme_chapters: int,
    format_pref: str,
    lang: str,
    logger: Logger,
) -> None:
    """将收集到的数据保存为 JSON 和 Markdown。"""
    output_dir.mkdir(parents=True, exist_ok=True)

    # 保存原始数据 JSON
    raw_data = {
        "repo": f"{owner}/{repo}",
        "language_preference": lang,
        "format_preference": format_pref,
        "depth": depth,
        "metadata": metadata,
        "readme": {"filename": readme[0], "content": readme[1]} if readme else None,
        "key_files": key_files,
        "docs_files": docs_files,
        "examples": examples,
        "source_files": source_files,
        "issues": issues,
        "closed_issues": closed_issues,
        "releases": releases,
        "external_links": external_links,
        "directory": directory,
    }
    json_path = output_dir / "collected_data.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(raw_data, f, ensure_ascii=False, indent=2)
    logger.info(_T("saved_json", lang, path=json_path))

    # 保存汇总 Markdown
    md_path = output_dir / "collected_summary.md"
    lines: list[str] = []
    lines.append(f"# {metadata.get('name', repo)} — {_T('summary_title', lang)}")
    lines.append("")
    lines.append(f"- **{_T('summary_repo', lang)}**: {metadata.get('html_url', f'https://github.com/{owner}/{repo}')}")
    lines.append(f"- **{_T('summary_stars', lang)}**: {metadata.get('stars', 'N/A')} | **{_T('summary_forks', lang)}**: {metadata.get('forks', 'N/A')}")
    lines.append(f"- **{_T('summary_license', lang)}**: {metadata.get('license', 'N/A')} | **{_T('summary_lang', lang)}**: {metadata.get('language', 'N/A')}")
    lines.append(f"- **{_T('summary_branch', lang)}**: {metadata.get('default_branch', 'main')}")
    lines.append(f"- **{_T('summary_depth', lang)}**: {_T(f'depth_{depth}', lang)}")
    lines.append("")

    if metadata.get("description"):
        lines.append(f"> {metadata['description']}")
        lines.append("")

    if readme:
        lines.append(f"## {_T('section_readme', lang)} ({readme[0]})")
        lines.append("")
        lines.append("```markdown")
        content = truncate_readme_by_chapters(readme[1], max_readme_chapters)
        lines.append(content)
        lines.append("```")
        lines.append("")

    if docs_files:
        lines.append(f"## {_T('section_docs', lang)}")
        lines.append("")
        for fname in sorted(docs_files.keys()):
            fcontent = docs_files[fname]
            lines.append(f"### {fname}")
            lines.append("```markdown")
            lines.append(truncate_readme_by_chapters(fcontent, 5))
            lines.append("```")
            lines.append("")

    if examples:
        lines.append(f"## {_T('section_examples', lang)}")
        lines.append("")
        for dirname in sorted(examples.keys()):
            lines.append(f"### {dirname}/")
            lines.append("")
            for name in examples[dirname]:
                lines.append(f"- `{name}`")
            lines.append("")

    if source_files:
        lines.append(f"## {_T('section_source', lang)}")
        lines.append("")
        for fname in sorted(source_files.keys()):
            lines.append(f"### {fname}")
            lines.append("```")
            lines.append(source_files[fname])
            lines.append("```")
            lines.append("")

    if issues:
        lines.append(f"## {_T('section_issues', lang)}")
        lines.append("")
        count = issues.get("open_count", 0)
        lines.append(_T("issue_open_count", lang, count=count, capped="+" if issues.get("capped") else ""))
        lines.append("")
        for item in issues.get("items", []):
            labels = ", ".join(item.get("labels") or [])
            suffix = f" | {labels}" if labels else ""
            lines.append(f"- [{item.get('title')}]({item.get('html_url')}) | {_T('issue_comments', lang, count=item.get('comments') or 0)}{suffix}")
            if item.get("body"):
                lines.append(f"  > {item['body']}")
        lines.append("")

    if closed_issues:
        lines.append(f"## {_T('section_closed_issues', lang)}")
        lines.append("")
        for item in closed_issues.get("items", []):
            labels = ", ".join(item.get("labels") or [])
            suffix = f" | {labels}" if labels else ""
            lines.append(f"- [{item.get('title')}]({item.get('html_url')}) | {_T('issue_comments', lang, count=item.get('comments') or 0)} | closed_at: {item.get('closed_at')}{suffix}")
            if item.get("body"):
                lines.append(f"  > {item['body']}")
        lines.append("")

    if releases:
        lines.append(f"## {_T('section_releases', lang)}")
        lines.append("")
        for rel in releases:
            name = rel.get("name") or rel.get("tag_name")
            lines.append(f"### {rel.get('tag_name')} — {name}")
            lines.append(f"{_T('release_published', lang)}: {rel.get('published_at')} | {rel.get('html_url')}")
            lines.append("")
            if rel.get("body"):
                lines.append(rel["body"])
                lines.append("")

    if external_links:
        lines.append(f"## {_T('section_links', lang)}")
        lines.append("")
        for link in external_links:
            lines.append(f"- [{link.get('label')}]({link.get('url')})")
        lines.append("")

    if key_files:
        lines.append(f"## {_T('section_keyfiles', lang)}")
        lines.append("")
        for fname in sorted(key_files.keys()):
            fcontent = key_files[fname]
            lines.append(f"### {fname}")
            lines.append("```")
            lines.append(fcontent[:5000])
            if len(fcontent) > 5000:
                lines.append("... (truncated)")
            lines.append("```")
            lines.append("")

    if directory:
        lines.append(f"## {_T('section_dir', lang)}")
        lines.append("")
        for item in directory:
            icon = f"[{_T('dir_label', lang)}]" if item.get("type") == "dir" else f"[{_T('file_label', lang)}]"
            lines.append(f"- {icon} `{item['name']}`")
        lines.append("")

    # 告诉使用者如何提升输出内容
    lines.append(f"## {_T('section_upgrade', lang)}")
    lines.append("")
    lines.append(_T(f"upgrade_state_{depth}", lang))
    lines.append("")
    repo_url = metadata.get("html_url") or f"https://github.com/{owner}/{repo}"
    if depth == "lite":
        lines.append(_T("upgrade_cmd_standard", lang, url=repo_url, out=output_dir))
        lines.append(_T("upgrade_cmd_full", lang, url=repo_url, out=output_dir))
    elif depth == "standard":
        lines.append(_T("upgrade_cmd_full", lang, url=repo_url, out=output_dir))
    lines.append(_T("upgrade_cache_note", lang))
    lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    logger.info(_T("saved_md", lang, path=md_path))


# ========== 主函数 ==========
def main() -> int:
    parser = argparse.ArgumentParser(
        description="GitHub Project Report Skill — 自动化信息收集器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python github_report.py https://github.com/owner/repo --depth lite
  python github_report.py https://github.com/owner/repo --depth standard
  python github_report.py https://github.com/owner/repo --depth full --token ghp_xxx
  python github_report.py https://github.com/owner/repo -v --max-readme-chapters 15
  python github_report.py https://github.com/owner/repo --format md
  python github_report.py https://github.com/owner/repo --format html --token ghp_xxx
  python github_report.py https://github.com/owner/repo --language en --format md
""",
    )
    parser.add_argument("url", help="GitHub 仓库地址")
    parser.add_argument("--output-dir", "-o", default=None, help="输出目录（默认: ./{repo}-report）")
    parser.add_argument("--token", "-t", default=None, help="GitHub Personal Access Token（用于私有仓库和避免 API 限流）")
    parser.add_argument("--verbose", "-v", action="store_true", help="显示详细调试信息")
    parser.add_argument("--quiet", "-q", action="store_true", help="仅显示错误信息")
    parser.add_argument("--no-cache", action="store_true", help="禁用本地缓存")
    parser.add_argument("--max-readme-chapters", type=int, default=20, help="README 保留的最大章节数（默认 20）")
    parser.add_argument("--format", "-f", choices=["html", "md", "json"], default="html", help="输出格式偏好（默认 html，记录到元数据中供后续撰写报告使用）")
    parser.add_argument("--language", "-l", choices=["zh", "en"], default="zh", help="输出语言（默认 zh，可选 zh/en）")
    parser.add_argument("--depth", "-d", choices=DEPTH_CHOICES, default="lite", help="采集深度：lite 仅元数据与 README（默认）；standard 无 Token 条件下最大范围；full 需 Token，含未关闭 Issue、已关闭 Issue 与 Release")
    args = parser.parse_args()

    logger = Logger(verbose=args.verbose, quiet=args.quiet, lang=args.language)
    use_cache = not args.no_cache
    lang = args.language
    depth = args.depth

    # Token 优先取命令行参数，其次环境变量；full 档缺少 Token 时降级，避免直接失败
    token = args.token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if depth == "full" and not token:
        logger.warn(_T("full_needs_token", lang))
        depth = "standard"
    total_steps = DEPTH_STEPS[depth]

    try:
        owner, repo = parse_github_url(args.url)
    except ValueError as e:
        logger.error(_T("parse_url_fail", lang, url=args.url))
        return 1

    logger.info(_T("collecting", lang, owner=owner, repo=repo))
    logger.info(f"    {_T('depth_label', lang)}: {_T(f'depth_{depth}', lang)}")

    # 1. 元数据
    logger.info(_T("step_meta", lang, idx=1, total=total_steps))
    metadata = fetch_repo_metadata(owner, repo, token, use_cache, logger)
    branch = metadata.get("default_branch", "main")
    logger.debug(f"      default_branch={branch}")

    # 2. README
    logger.info(_T("step_readme", lang, idx=2, total=total_steps))
    readme = find_readme(owner, repo, branch, token, use_cache, logger)
    if readme:
        chapters = len(re.findall(r"^##\s+.+$", readme[1], re.MULTILINE))
        logger.info(_T("found_readme", lang, filename=readme[0], chars=len(readme[1]), chapters=chapters))
    else:
        logger.warn(_T("no_readme", lang))

    key_files: dict[str, str] = {}
    docs_files: dict[str, str] = {}
    examples: dict[str, list[str]] = {}
    source_files: dict[str, str] = {}
    issues: dict[str, Any] | None = None
    closed_issues: dict[str, Any] | None = None
    releases: list[dict[str, Any]] | None = None
    directory: list[dict[str, Any]] = []

    if depth in ("standard", "full"):
        # 3. 关键文件（并发）
        logger.info(_T("step_keyfiles", lang, idx=3, total=total_steps))
        key_files = fetch_key_files(owner, repo, branch, token, use_cache, logger)
        if key_files:
            logger.info(_T("found_keyfiles", lang, count=len(key_files), files=", ".join(sorted(key_files.keys()))))
        else:
            logger.debug(_T("no_keyfiles", lang))

        # 4. docs/ 文档（并发）
        logger.info(_T("step_docs", lang, idx=4, total=total_steps))
        docs_files = fetch_docs_files(owner, repo, branch, token, use_cache, logger)
        if docs_files:
            logger.info(_T("found_docs", lang, count=len(docs_files), files=", ".join(sorted(docs_files.keys()))))
        else:
            logger.debug(_T("no_docs", lang))

        # 5. 目录结构
        logger.info(_T("step_dir", lang, idx=5, total=total_steps))
        directory = fetch_directory_structure(owner, repo, branch, token, use_cache, logger)
        logger.info(_T("found_dir", lang, count=len(directory)))

        # 6. 示例目录清单
        logger.info(_T("step_examples", lang, idx=6, total=total_steps))
        examples = fetch_example_listings(owner, repo, branch, token, use_cache, logger)
        if examples:
            logger.info(_T("found_examples", lang, dirs=", ".join(sorted(examples.keys()))))
        else:
            logger.debug(_T("no_examples", lang))

        # 7. 源码入口与核心模块
        logger.info(_T("step_source", lang, idx=7, total=total_steps))
        source_files = fetch_source_files(owner, repo, branch, key_files, directory, token, use_cache, logger)
        if source_files:
            logger.info(_T("found_source", lang, count=len(source_files), files=", ".join(sorted(source_files.keys()))))
        else:
            logger.debug(_T("no_source", lang))

    if depth == "full":
        # 8. 未关闭 Issue 摘要
        logger.info(_T("step_issues", lang, idx=8, total=total_steps))
        issues = fetch_issues(owner, repo, token, use_cache, logger)
        if issues:
            logger.info(_T("found_issues", lang,
                          count=issues.get("open_count", 0),
                          capped="+" if issues.get("capped") else "",
                          items=len(issues.get("items", []))))
        else:
            logger.warn(_T("no_issues", lang))

        # 9. 最近关闭 Issue 摘要
        logger.info(_T("step_closed_issues", lang, idx=9, total=total_steps))
        closed_issues = fetch_closed_issues(owner, repo, token, use_cache, logger)
        if closed_issues:
            logger.info(_T("found_closed_issues", lang, count=len(closed_issues.get("items", []))))
        else:
            logger.warn(_T("no_closed_issues", lang))

        # 10. 最近 Release
        logger.info(_T("step_releases", lang, idx=10, total=total_steps))
        releases = fetch_releases(owner, repo, token, use_cache, logger)
        if releases:
            logger.info(_T("found_releases", lang, count=len(releases)))
        else:
            logger.warn(_T("no_releases", lang))

    external_links = extract_external_links(readme, metadata)

    # 保存
    output_dir = Path(args.output_dir) if args.output_dir else Path(f"{repo}-report")
    save_collected_data(
        output_dir, owner, repo, metadata, readme,
        key_files, docs_files, examples, source_files,
        issues, closed_issues, releases, external_links, directory,
        depth, args.max_readme_chapters, args.format, lang, logger,
    )

    logger.info(_T("done", lang, dir=output_dir))
    if depth == "lite":
        logger.info(_T("depth_hint_lite", lang))
    elif depth == "standard":
        logger.info(_T("depth_hint_standard", lang))
    if args.format == "html":
        logger.info(_T("hint_html", lang))
    elif args.format == "md":
        logger.info(_T("hint_md", lang))
    else:
        logger.info(_T("hint_default", lang))
    return 0


if __name__ == "__main__":
    sys.exit(main())
