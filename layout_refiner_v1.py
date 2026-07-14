import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LOCAL_FORMAT_SCRIPT = ROOT / "scripts" / "format_article.py"
CODEX_FORMAT_SCRIPT = Path.home() / ".codex" / "skills" / "aws-wechat-article-formatting" / "scripts" / "format.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def read_json(path, fallback):
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_csv(path):
    import csv

    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_pain_points(value):
    points = []
    for raw in (value or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = [part.strip() for part in re.split(r"[｜|]", line)]
        if len(parts) >= 3:
            points.append((parts[0], parts[1], parts[2]))
        else:
            points.append((line, "会让整体比例和气质变弱。", "换成更清楚、更利落的搭配。"))
    return points


def load_outline(record):
    date_text = record.get("date") or datetime.now().strftime("%Y-%m-%d")
    path = DATA_DIR / f"content_outlines_daily_{date_text.replace('-', '')}.csv"
    rows = read_csv(path)
    if not rows:
        raise FileNotFoundError(f"No outline rows found: {path}")
    title = (record.get("title") or "").strip()
    for row in rows:
        if row.get("selected_title", "").strip() == title:
            return path, row
    return path, rows[0]


def image_placeholder(caption):
    return f"![正文配图：{caption}](placeholder)"


def build_refined_article(outline):
    title = outline.get("selected_title", "").strip() or "50+穿搭精修稿"
    points = parse_pain_points(outline.get("pain_points", ""))
    checklist = [line.strip() for line in (outline.get("collection_checklist") or "").splitlines() if line.strip()]
    while len(points) < 4:
        points.append(("细节不够利落", "读者看完不容易照着改。", "用一个明确动作替换模糊建议。"))

    section_titles = [
        "裙长：别刚好卡在小腿最粗处",
        "花色：越想显贵，越要少一点杂乱",
        "腰线：不是一定要瘦，而是比例要清楚",
        "鞋子：鞋型一重，裙子也跟着拖沓",
    ]
    captions = [
        "裙长对比，左边卡小腿最粗处，右边露出脚踝或鞋面更利落",
        "花色对比，左边碎花过密过艳，右边低饱和或小面积图案更干净",
        "腰线细节，上衣塞一点或加细腰带，让上下比例更清楚",
        "鞋子细节，厚重鞋和简洁低跟鞋对比，看出成熟女人的体面感",
    ]

    lines = [
        f"# {title}",
        "",
        "> 很多姐妹不是不适合半身裙，而是容易输在几个小细节上：裙长、花色、腰线和鞋子。改对这些地方，不用买很贵，也能看起来更干净、更体面。",
        "",
        "## 先看结论：半身裙想显贵，记住这4句话",
        "",
        "- 裙长不要卡在小腿最粗的位置，要么露出脚踝，要么露出鞋面。",
        "- 花色越复杂，越容易显乱；低饱和、纯色、小面积图案更耐看。",
        "- 腰线不一定要勒出来，但上下比例一定要看得清。",
        "- 鞋子别太厚重，也别太幼态，简洁低跟、浅口、细带凉鞋更稳。",
        "",
        image_placeholder("先看整体前后对比，左边显拖沓，右边更利落显贵"),
        "",
        "下面这 4 个地方，是普通人穿半身裙最容易踩的坑。你不用一次全改，先挑自己最常遇到的那个问题改，就会明显不一样。",
        "",
    ]

    for index, (problem, reason, fix) in enumerate(points[:4], start=1):
        title_text = section_titles[index - 1]
        caption = captions[index - 1]
        lines.extend([
            f"## 0{index} {title_text}",
            "",
            f"**容易出错的地方：**{problem}。",
            "",
            f"它的问题不是“身材不好”，而是{reason.rstrip('。')}。尤其是 50+ 以后，穿搭最怕没有精神、没有分寸，一点点拖沓都会被放大。",
            "",
            f"**更适合的改法：**{fix.rstrip('。')}。",
            "",
            "你可以这样判断：站在镜子前，不先看流行不流行，先看整个人是不是更舒展、更利落。如果答案是肯定的，这个细节就选对了。",
            "",
            image_placeholder(caption),
            "",
        ])

    lines.extend([
        "## 4套可以直接照着穿的半身裙公式",
        "",
        "### 公式一：浅色衬衫 + 过膝半身裙 + 低跟鞋",
        "",
        "适合见朋友、出门办事，也适合想显得稳重一点的时候。重点是衬衫不要扣得太满，袖口露一点手腕，会更有呼吸感。",
        "",
        "### 公式二：针织短袖 + 高腰半身裙 + 浅口鞋",
        "",
        "适合日常出门，温柔但不软塌。针织不要太贴身，裙子要有一点垂感，整个人会更舒服。",
        "",
        "### 公式三：干净T恤 + 低饱和半身裙 + 简洁凉鞋",
        "",
        "适合夏天，清爽不费力。T 恤要有一点骨感，不能像家居服，颜色也尽量别太亮。",
        "",
        "### 公式四：小外套 + 纯色半身裙 + 小量配饰",
        "",
        "适合空调房、聚会或需要正式一点的场合。配饰只留一个重点，比如耳饰、手表或小丝巾，别全部堆上身。",
        "",
        image_placeholder("4套搭配公式，衬衫、针织、T恤、小外套分别搭半身裙"),
        "",
        "## 出门前30秒检查清单",
        "",
    ])

    for item in checklist:
        lines.append(f"- {item}")
    if not checklist:
        lines.extend([
            "- 裙长先看比例，不只看流行。",
            "- 颜色先看气色，不只看显眼。",
            "- 腰线和鞋子决定最后的精致感。",
            "- 每一套都要让普通人能照着穿。",
        ])

    lines.extend([
        "",
        image_placeholder("收藏清单底图，裙长、颜色、腰线、鞋子四个检查点"),
        "",
        "---",
        "",
        "衣服不用很多，但每一件都要选得明白。到了 50+，穿衣最重要的不是跟别人比，而是每天出门时，自己觉得舒服、体面，心里有底。",
    ])
    return "\n".join(lines)


def build_layout_notes(record, refined_md, refined_html, outline_path):
    def display_path(path):
        path = Path(path)
        try:
            return path.relative_to(ROOT).as_posix()
        except ValueError:
            return path.as_posix()

    return "\n".join([
        "# 精修排版说明 V1",
        "",
        "本次优化目标：让文章从“正文初稿”变成“可进入公众号草稿箱继续排版的成稿”。",
        "",
        "## 做了什么",
        "",
        "- 开头从提示语改成读者能共鸣的短开场。",
        "- 增加“先看结论”，让读者先得到价值，提升停留和收藏可能性。",
        "- 每个痛点统一为：容易出错的地方、为什么显拖沓、更适合的改法、图片位置。",
        "- 图片从氛围图改成教学图：整体对比、4个细节、4套公式、收藏清单。",
        "- 使用自定义排版主题 senior-fashion：16px 正文字号、更高行距、低饱和绿色+酒红点缀。",
        "",
        "## 人工排版时要补的视觉标注",
        "",
        "- 前后对比图：左侧标“显拖沓”，右侧标“更利落”。",
        "- 裙长图：标出“小腿最粗处”和“露脚踝/鞋面”。",
        "- 花色图：标出“碎、艳、乱”和“低饱和、更干净”。",
        "- 腰线图：用箭头标“上衣塞一点”“腰线更清楚”。",
        "- 鞋子图：标出“厚重压比例”和“简洁更体面”。",
        "",
        "## 输出文件",
        "",
        f"- 精修 Markdown：`{display_path(refined_md)}`",
        f"- 微信 HTML：`{display_path(refined_html)}`",
        f"- 排版预览 HTML：`{display_path(record.get('files', {}).get('article_layout_preview', ''))}`",
        f"- 来源提纲：`{display_path(outline_path)}`",
        f"- 文章ID：{record.get('article_id', '')}",
    ])


def build_preview_html(refined_html, preview_html):
    html = refined_html.read_text(encoding="utf-8")
    pattern = re.compile(
        r'<p style="text-align:center; margin:1\.5em 0;">'
        r'<img src="placeholder" alt="([^"]+)" style="[^"]*" /></p>'
        r'<p style="([^"]+)">([^<]+)</p>'
    )

    def repl(match):
        alt = match.group(1)
        caption = match.group(3)
        clean = alt.replace("正文配图：", "")
        return (
            '<section style="margin:24px 0; padding:16px; border:1px solid #DCE8E0; '
            'background:#FAFBF8; border-radius:6px;">'
            '<p style="margin:0 0 8px 0; font-size:13px; color:#8E4A5B; '
            'font-weight:bold; line-height:1.6;">配图位置</p>'
            f'<p style="margin:0; font-size:16px; color:#2F3A35; line-height:1.8; font-weight:bold;">{clean}</p>'
            f'<p style="margin:8px 0 0 0; font-size:13px; color:#8A8A8A; line-height:1.7;">后续用真实教学图替换：{caption}</p>'
            '</section>'
        )

    preview = pattern.sub(repl, html)
    preview_html.write_text(preview, encoding="utf-8")


def update_yaml(path, refined_md, refined_html, preview_html, notes):
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    remove_keys = {
        "default_format_preset",
        "refined_article_source",
        "refined_article_html",
        "article_layout_preview",
        "layout_notes",
        "layout_stage",
        "stage",
        "next_action",
        "content_source",
    }
    kept = []
    for line in lines:
        key = line.split(":", 1)[0].strip()
        if key not in remove_keys:
            kept.append(line)
    kept.extend([
        'stage: "精修排版稿+教学配图方案"',
        'next_action: "人工确认标题、封面、正文精修稿和8张教学型配图，再进入公众号草稿箱"',
        'content_source: "article_refined.md"',
        "default_format_preset: [senior-fashion]",
        f'refined_article_source: "{refined_md.as_posix()}"',
        f'refined_article_html: "{refined_html.as_posix()}"',
        f'article_layout_preview: "{preview_html.as_posix()}"',
        f'layout_notes: "{notes.as_posix()}"',
        'layout_stage: "精修排版稿已生成，待人工配图确认"',
    ])
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")


def run_formatter(refined_md, refined_html):
    format_script = LOCAL_FORMAT_SCRIPT if LOCAL_FORMAT_SCRIPT.exists() else CODEX_FORMAT_SCRIPT
    if not format_script.exists():
        raise FileNotFoundError(f"format_article.py not found: {format_script}")
    completed = subprocess.run(
        [sys.executable, str(format_script), str(refined_md), "--theme", "senior-fashion", "--font-size", "16px", "-o", str(refined_html)],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"format.py failed\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}")
    return completed.stdout


def main():
    record_path = DATA_DIR / "latest_daily_article.json"
    record = read_json(record_path, {})
    if not record:
        raise FileNotFoundError(f"No latest daily article record found: {record_path}")

    draft_dir = Path(record["draft_dir"])
    outline_path, outline = load_outline(record)
    refined_md = draft_dir / "article_refined.md"
    refined_html = draft_dir / "article_refined.html"
    preview_html = draft_dir / "article_layout_preview.html"
    notes = draft_dir / "layout_design_notes.md"

    refined_md.write_text(build_refined_article(outline), encoding="utf-8")
    formatter_output = run_formatter(refined_md, refined_html)
    build_preview_html(refined_html, preview_html)

    files = record.setdefault("files", {})
    files["article_refined"] = str(refined_md)
    files["article_refined_html"] = str(refined_html)
    files["article_layout_preview"] = str(preview_html)
    files["layout_design_notes"] = str(notes)
    notes.write_text(build_layout_notes(record, refined_md, refined_html, outline_path), encoding="utf-8")
    record["stage"] = "精修排版稿+教学配图方案"
    record["layout_stage"] = "refined_layout_ready"
    record["format_theme"] = "senior-fashion"
    record["next_action"] = "人工确认标题、封面、正文精修稿和8张教学型配图，再进入公众号草稿箱"
    record["layout_updated_at"] = os.getenv("WORKBENCH_FIXED_TIME") or datetime.now().isoformat(timespec="seconds")

    yaml_path = Path(files.get("article_yaml", draft_dir / "article.yaml"))
    update_yaml(yaml_path, refined_md, refined_html, preview_html, notes)
    write_json(record_path, record)

    print(json.dumps({
        "status": "layout_refined",
        "article_id": record.get("article_id"),
        "stage": record.get("stage"),
        "theme": record.get("format_theme"),
        "files": {
            "article_refined": str(refined_md),
            "article_refined_html": str(refined_html),
            "article_layout_preview": str(preview_html),
            "layout_design_notes": str(notes),
        },
        "formatter_output": formatter_output.strip(),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
