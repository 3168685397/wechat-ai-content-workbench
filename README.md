# WeChat AI Content Workbench

[![CI](https://github.com/3168685397/wechat-ai-content-workbench/actions/workflows/ci.yml/badge.svg)](https://github.com/3168685397/wechat-ai-content-workbench/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-2F6B57.svg)](https://www.python.org/)

一个面向微信公众号运营的 AI 内容工作台：把“今天写什么、标题怎么起、文章怎么写、图怎么配、发布后怎么复盘”整理成一套可执行、可复用、可展示的工作流。

它不是自动群发工具，而是一个 **内容策略 + 数据复盘 + AI 生产 + 人工质检** 的运营系统。

## 作品预览

![workflow](docs/assets/workflow.svg)

![demo preview](docs/assets/demo-preview.svg)

## 项目亮点

- **数据驱动**：读取自有文章表现、竞品标题库和关键词池，生成周策略报告。
- **标题实验**：按人群、单品、痛点、数字方法、结果利益 5 个维度评分。
- **内容生产**：从任务卡生成标题、提纲、正文初稿、质量检查清单和封面建议。
- **教学型配图**：为穿搭文章生成 1 张封面 + 7 张正文教学图的提示词和放置方案。
- **微信精修排版**：把普通 Markdown 初稿升级成适合公众号阅读的 HTML。
- **人工质检门禁**：默认不自动发布、不自动群发，草稿箱前保留人工确认。

## Demo

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python demo.py
```

Demo 会生成：

- `examples/drafts/A006-demo/article_refined.md`
- `examples/drafts/A006-demo/article_refined.html`
- `examples/drafts/A006-demo/article_layout_preview.html`
- `docs/assets/workflow.svg`
- `docs/assets/demo-preview.svg`
- `docs/assets/quality-loop.svg`

## 核心流程

```mermaid
flowchart LR
  A["自有文章数据"] --> C["质量学习"]
  B["竞品标题库"] --> C
  C --> D["周策略报告"]
  D --> E["内容任务卡"]
  E --> F["标题实验"]
  E --> G["提纲生成"]
  G --> H["正文初稿"]
  H --> I["教学型配图方案"]
  H --> J["精修排版稿"]
  I --> K["人工质检"]
  J --> K
  K --> L["公众号草稿箱"]
  L --> M["发布后复盘"]
  M --> C
```

## 目录结构

```text
.
├── strategy_agent.py                 # 周策略报告
├── content_production_v1.py           # 标题实验 + 提纲生成
├── daily_quality_learning_v1.py       # 每日质量学习
├── daily_article_pipeline_v1.py       # 每日创作总控
├── layout_refiner_v1.py               # 精修排版
├── demo.py                            # 一键演示
├── scripts/
│   ├── format_article.py              # Markdown 转微信 HTML
│   ├── generate_portfolio_assets.py   # 生成项目展示图
│   ├── check_public_safety.py         # 公开仓库安全扫描
│   ├── generate_dashscope_images.py   # DashScope 生图，可选
│   └── wechat_api_draft_upload.py     # 微信草稿箱写入，draft-only
├── data/                              # 示例数据
├── examples/                          # 示例成稿与配图提示词
├── docs/                              # SOP、案例研究、简历写法
└── .aws-article/presets/formatting/   # 自定义微信排版主题
```

## 文档导航

- [Case Study](docs/CASE_STUDY.md)：项目背景、拆解方法、最终成果。
- [Architecture](docs/ARCHITECTURE.md)：系统模块和数据流设计。
- [Demo Guide](docs/DEMO_GUIDE.md)：如何演示这个项目。
- [SOP](docs/SOP.md)：公众号内容生产工作流。
- [Resume Bullets](docs/RESUME_BULLETS.md)：简历和面试表达。
- [Security & Compliance](docs/SECURITY_AND_COMPLIANCE.md)：安全边界。
- [Roadmap](docs/ROADMAP.md)：后续优化方向。

## 安全边界

本项目默认遵守三条边界：

1. 不上传 `.env`、真实后台数据、access token、media id。
2. 不绕过平台登录、验证码或权限限制。
3. 不自动发布、不自动群发，发布前必须人工质检。

`.env.example` 中所有付费模型开关默认关闭。

## 适合写进简历的能力

- AI 工作流搭建
- 内容策略与账号运营
- 数据分析与指标复盘
- 自动化脚本开发
- 项目管理与 SOP 沉淀
- 商业化内容生产流程设计
