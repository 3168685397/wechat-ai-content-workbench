# Architecture

## 系统目标

把微信公众号内容生产变成一个闭环系统：

```text
数据 -> 判断 -> 生产 -> 质检 -> 发布 -> 复盘 -> 新判断
```

## 模块划分

| 层级 | 文件 | 作用 |
|---|---|---|
| 数据层 | `data/*.csv` | 示例文章数据、竞品标题、关键词池 |
| 学习层 | `daily_quality_learning_v1.py` | 根据表现更新质量规则 |
| 策略层 | `strategy_agent.py` | 生成周策略报告和任务卡 |
| 生产层 | `content_production_v1.py` | 标题实验、评分、提纲 |
| 总控层 | `daily_article_pipeline_v1.py` | 每日文章草稿包生成 |
| 视觉层 | `visual_teaching_plan.md` | 教学型配图方案 |
| 排版层 | `layout_refiner_v1.py` | 微信 HTML 精修排版 |
| 发布层 | `scripts/wechat_api_draft_upload.py` | draft-only 草稿箱写入 |
| 展示层 | `demo.py`, `docs/assets` | 作品集演示 |

## 数据流

![quality loop](assets/quality-loop.svg)

## 质量门禁

项目把自动化边界控制在“草稿生产”和“排版预览”阶段：

- 自动：分析、生成、排版、输出质检清单。
- 人工：标题确认、封面确认、正文检查、配图版权、最终发布。

这样可以提高效率，但保留内容安全和平台合规。

## 可扩展点

- 替换模型供应商：通过 `.env` 切换 DeepSeek、DashScope 等。
- 替换内容领域：修改 `config.json` 的人群词、单品词、痛点词。
- 替换排版主题：新增 `.aws-article/presets/formatting/*.yaml`。
- 接入前端：把脚本封装为 API 或 Web 工作台。
