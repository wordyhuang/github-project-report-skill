# GitHub Project Report Generation Tool

A command-line tool that breaks down GitHub repositories into structured, readable reports.

## Purpose

Use this tool to generate reports when users provide a GitHub link and request an introduction, analysis, breakdown, report, or tutorial.

## Features

- Automatically fetches README and key files from the GitHub repository
- Extracts directory structure and source code files
- Retrieves Issues and Releases information
- Extracts external links and documentation
- Supports caching mechanisms to accelerate repeated queries
- Supports custom GitHub Tokens to increase API rate limits

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python github_report.py <github_url> [--depth <shallow|medium|deep>] [--token <github_token>] [--lang <zh|en>] [--format <markdown|text|json>] [--output <dir>]
```

### Argument Description

- `github_url`: GitHub repository URL
- `--depth`: Collection depth (shallow/medium/deep), default is shallow
- `--token`: GitHub Personal Access Token (optional, used to increase API rate limits)
- `--lang`: Output language (zh/en), default is zh
- `--format`: Output format (markdown/text/json), default is markdown
- `--output`: Output directory, default is ./output

## Output Structure

The report contains the following seven sections:

1. **What the Project Is** - Project introduction and basic description
2. **Problems Solved by the Project** - Problems and pain points addressed
3. **Project's Solution Approach** - Overall solution strategy
4. **Specific Methods to Solve These Problems** - Concrete implementation methods and features
5. **How Users Should Use It** - User guide and examples
6. **User Feedback and Reputation** - Bugs, installation issues, and fixes reported in Issues and Releases
7. **Other Necessary Notes** - Precautions and other supplementary information

The report will quote the repository's original text paragraph by paragraph and cite the source.

## Writing Guidelines

- Eliminate AI-generated tone, maintain natural language style
- Sentences should be concise and powerful, avoid verbose expressions
- Retain key terminology and concepts
- Use active voice

## Dependencies

- Python 3.8+
- requests
- See requirements.txt for other dependencies

## License

Depends on the license of the original repository.