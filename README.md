# WeChat AI Content Workbench

面向微信公众号运营的 AI 内容工作台：从账号定位、竞品标题分析、选题策略、标题实验、正文初稿、教学型配图方案，到公众号精修排版稿。

这个项目的目标不是“自动发文”，而是把公众号内容生产变成一套可复盘、可迭代、可交接的工作流程。

## 项目亮点

- 数据驱动：读取自有文章表现、竞品标题库和关键词池，生成周策略报告。
- 标题实验：自动生成候选标题，按人群、单品、痛点、数字方法、结果利益评分。
- 内容生产：从任务卡生成提纲、正文初稿、质量检查清单和封面建议。
- 教学型配图：为穿搭文章生成 1 张封面 + 7 张正文教学图的提示词和放置方案。
- 精修排版：把普通 Markdown 初稿升级为适合微信阅读的 `article_refined.html`。
- 安全边界：默认不自动发布、不自动群发，写入草稿箱前保留人工确认。

## 适用场景

当前示例账号方向为：

- 50+ 女性穿搭
- 中年女性气质穿搭
- 熟龄女性显贵、显瘦、提气色内容

也可以改造成其他垂直内容账号，例如美妆、家居、健康科普、本地生活、知识付费等。

## 工作流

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
├── scripts/
│   ├── format_article.py              # Markdown 转微信 HTML
│   ├── generate_dashscope_images.py   # DashScope 生图
│   └── wechat_api_draft_upload.py     # 微信草稿箱写入，draft-only
├── data/                              # 示例数据
├── examples/                          # 示例成稿与配图提示词
├── docs/                              # SOP、项目展示、简历写法
└── .aws-article/presets/formatting/   # 自定义微信排版主题
```

## 快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

检查脚本语法：

```powershell
npm run check
```

生成示例精修排版稿：

```powershell
python layout_refiner_v1.py
```

查看示例输出：

- `examples/drafts/A006-demo/article_refined.md`
- `examples/drafts/A006-demo/article_layout_preview.html`
- `examples/drafts/A006-demo/visual_teaching_plan.md`

## API 配置

复制 `.env.example` 为 `.env`，再按需填写：

- `DEEPSEEK_API_KEY`：正文生成或深度分析。
- `DASHSCOPE_API_KEY`：视觉理解或生图。
- `WECHAT_APPID` / `WECHAT_APPSECRET`：仅用于写入微信公众号草稿箱。

默认开关均为 `false`，不会自动调用付费模型。

## 安全边界

本项目默认遵守三条边界：

1. 不上传 `.env`、真实后台数据、access token、media id。
2. 不绕过平台登录、验证码或权限限制。
3. 不自动发布、不自动群发，发布前必须人工质检。

详细说明见 [安全与合规](docs/SECURITY_AND_COMPLIANCE.md)。

## 项目成果展示

这个项目可作为以下能力证明：

- AI 工作流搭建
- 内容策略与账号运营
- 数据分析与指标复盘
- 自动化脚本开发
- 项目管理与 SOP 沉淀
- 商业化内容生产流程设计

简历写法见 [简历描述](docs/RESUME_BULLETS.md)。
