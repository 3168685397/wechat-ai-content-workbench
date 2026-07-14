import argparse
import csv
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from settings import env_flag, load_env


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
DRAFTS_DIR = ROOT / "drafts"
RUN_LOG = DATA_DIR / "daily_article_runs.json"

VISUAL_IMAGE_COUNT_TARGET = 8
VISUAL_NEGATIVE_PROMPT = (
    "overly young influencer, heavy beauty filter, plastic skin, exaggerated wrinkles, "
    "helpless elderly stereotype, luxury fashion editorial, chaotic background, unreadable text, "
    "Chinese text rendered inside the image, logo, watermark, cartoon style, distorted hands, distorted shoes"
)

DAILY_TOPIC_BANK = [
    {
        "topic": "中年女人穿T恤避开廉价感",
        "selected_title": "中年女人穿T恤，最怕这3种廉价感，换成这4套更清爽",
        "opening": "T恤人人都有，但中年女人穿T恤，最怕的不是普通，而是看起来太随便。很多时候不是身材问题，而是领口、面料、下装和配饰没有选对。",
        "pain_points": "领口太松垮｜容易像家居服，显得没精神｜换成合身圆领、V领或小方领\n面料太软塌｜容易贴身暴露身形，也显廉价｜换成有骨感的棉或混纺面料\n下装太随便｜整体会变普通，缺少完成感｜搭配半身裙、直筒裤或九分裤\n没有配饰焦点｜基础款容易显寡淡｜加耳饰、手表、丝巾其中一个",
        "collection_checklist": "领口先看是否精神\n面料要有一点骨感\n下装决定T恤是家居感还是出门感\n配饰只留一个重点",
        "cover_main": "T恤不廉价",
        "cover_sub": "4套清爽搭法",
    },
    {
        "topic": "50+女人夏天穿绿色提气色",
        "selected_title": "50+女人夏天穿绿色，别选这3种显黑款，换成这4种更提气色",
        "opening": "绿色很适合夏天，但不是所有绿色都显白。对50+女人来说，颜色选错了，很容易显黑、显土、显得用力过猛。",
        "pain_points": "荧光绿太亮｜容易显黑，也显得用力过猛｜换成豆绿色、灰绿色、浅草绿\n墨绿色大面积穿｜夏天容易沉闷、显老气｜把深绿放在下装或配饰里\n绿色叠复杂花色｜视觉太乱，不够干净｜绿色只保留一个重点，其它单品用米白、浅灰\n面料太软塌｜颜色再好也容易显廉价｜选择有垂感或微挺括的面料",
        "collection_checklist": "绿色先选低饱和\n深绿少大面积穿在脸旁\n全身只留一个绿色重点\n用米白、浅灰、浅卡其压住颜色",
        "cover_main": "绿色别乱穿",
        "cover_sub": "这4种更提气色",
    },
    {
        "topic": "50+女人穿衬衫更提气质",
        "selected_title": "50+女人穿衬衫，别只会配裤子，换成这4种搭法更提气质",
        "opening": "衬衫是成熟女人很容易穿出气质的单品，但如果永远只配一条普通裤子，就很难穿出变化。衬衫真正好看，关键在下装、袖口、领口和颜色。",
        "pain_points": "只配紧身裤｜容易显局促，也暴露腿型｜换成直筒裤、九分裤或半身裙\n领口扣太满｜显得拘谨、没呼吸感｜解开一到两颗扣子，露出一点颈部线条\n袖口没有处理｜容易像工作服｜卷到手腕上方，露出手腕线条\n颜色太沉｜容易压气色｜换成白色、浅蓝、米色或低饱和条纹",
        "collection_checklist": "领口要有呼吸感\n袖口露出手腕更利落\n下装别只会配紧身裤\n浅色衬衫更容易提气色",
        "cover_main": "衬衫更提气质",
        "cover_sub": "别只会配裤子",
    },
    {
        "topic": "真正穿着得体的女人少穿显老裤子",
        "selected_title": "真正穿着得体的女人，夏天少穿这3种裤子，换成这4种更利落",
        "opening": "裤子是夏天最常穿的单品，但越是基础，越容易暴露问题。真正穿着得体的女人，不一定买很贵的裤子，而是知道哪些裤型容易显老、显拖沓。",
        "pain_points": "裤腿太长堆在脚面｜显矮，也不够利落｜换成九分直筒裤或露出鞋面的长度\n面料太软贴腿｜容易暴露腿型｜换成有垂感但不贴身的面料\n颜色太暗沉｜夏天显闷，也压气色｜换成米白、浅卡其、浅灰\n裤腰太低｜比例被压低｜换成中高腰并把上衣处理利落",
        "collection_checklist": "裤脚不要堆在鞋面\n面料有垂感但别贴腿\n浅色裤子更适合夏天\n中高腰更容易穿出比例",
        "cover_main": "裤子穿得体",
        "cover_sub": "少穿这3种",
    },
    {
        "topic": "港剧气质穿搭故事型",
        "selected_title": "港剧骗了我们30年，50+女人的气质不是靠长相，而是这4个细节",
        "opening": "很多人看港剧时，总觉得那些女人美得很有气质。后来才发现，真正让人耐看的不是长相，而是发型、衣服质感、配饰和姿态这些细节。",
        "pain_points": "发型太乱或太贴头皮｜容易显疲惫｜保持干净蓬松，有自然轮廓\n衣服面料太软塌｜再贵也没有精神｜选择有质感、有线条的基础款\n配饰太多太亮｜容易显乱｜只保留耳饰、手表、丝巾中的一个重点\n姿态太紧绷｜会显得不自然｜肩颈打开，站坐都舒展一点",
        "collection_checklist": "气质先看干净感\n衣服质感比花色更重要\n配饰少而准\n姿态舒展比刻意装扮更耐看",
        "cover_main": "气质不是长相",
        "cover_sub": "而是这4个细节",
    },
]


def run_step(command):
    completed = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Step failed: python {' '.join(command)}\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
        )
    return completed.stdout.strip()


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def read_json(path, fallback):
    if not path.exists():
        return fallback
    return json.loads(path.read_text(encoding="utf-8"))


def next_article_id():
    max_id = 0
    for path in DRAFTS_DIR.glob("A*-*"):
        match = re.match(r"A(\d+)", path.name)
        if match:
            max_id = max(max_id, int(match.group(1)))
    return f"A{max_id + 1:03d}"


def slugify(text, max_len=36):
    text = re.sub(r"\s+", "-", text.strip().lower())
    text = re.sub(r"[\\/:*?\"<>|，。、“”‘’（）()：；！!？?]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return (text[:max_len] or "daily-article").strip("-")


def latest_file(pattern):
    files = sorted(REPORTS_DIR.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        raise FileNotFoundError(f"No files matched reports/{pattern}")
    return files[0]


def selected_outline(output_tag):
    path = DATA_DIR / f"content_outlines_{output_tag}.csv"
    if not path.exists():
        path = DATA_DIR / f"content_outlines{output_tag}.csv"
    rows = read_csv(path)
    if not rows:
        raise FileNotFoundError(f"No outline rows found: {path}")
    return path, rows[0]


def selected_titles(output_tag):
    path = DATA_DIR / f"title_experiments_{output_tag}.csv"
    if not path.exists():
        path = DATA_DIR / f"title_experiments{output_tag}.csv"
    return path, read_csv(path)


def infer_item(text):
    for item in ["半身裙", "裙子", "T恤", "绿色", "衬衫", "裤子", "港剧"]:
        if item in text:
            return item
    return ""


def recent_items(runs, limit=7):
    titles = [item.get("title", "") for item in runs.get("runs", [])[-limit:]]
    for row in read_csv(DATA_DIR / "my_articles.csv")[:limit]:
        titles.append(row.get("title", ""))
    items = {infer_item(title) for title in titles}
    return {item for item in items if item}


def apply_daily_rotation(outline, runs):
    used_items = recent_items(runs)
    current_item = infer_item(outline.get("selected_title", "") + outline.get("topic", ""))
    if current_item and current_item not in used_items:
        return outline, ""

    for candidate in DAILY_TOPIC_BANK:
        candidate_item = infer_item(candidate["selected_title"] + candidate["topic"])
        if candidate_item and candidate_item not in used_items:
            rotated = {**outline, **candidate}
            return rotated, f"已避开近期重复选题：{current_item or '未知'}，轮换为：{candidate_item}"

    index = len(runs.get("runs", [])) % len(DAILY_TOPIC_BANK)
    rotated = {**outline, **DAILY_TOPIC_BANK[index]}
    return rotated, "近期选题都已覆盖，按固定题库轮换。"


def split_lines(value):
    return [line.strip() for line in (value or "").splitlines() if line.strip()]


def parse_pain_points(value):
    points = []
    for line in split_lines(value):
        parts = re.split(r"[｜|]", line)
        if len(parts) >= 3:
            points.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
        elif line:
            points.append((line.strip(), "容易让整体穿搭失去利落感。", "换成更干净、具体、能照着做的搭法。"))
    return points


def prompt_filename(index, role):
    role = re.sub(r"[^a-z0-9_-]+", "-", role.lower()).strip("-")
    return f"{index:02d}-{role or 'visual'}.md"


def build_prompt_doc(role, aspect, teaching_goal, prompt, placement):
    return "\n".join([
        "---",
        f"role: {role}",
        f"aspect: \"{aspect}\"",
        f"teaching_goal: \"{teaching_goal}\"",
        f"placement: \"{placement}\"",
        "---",
        "",
        "Prompt:",
        prompt.strip(),
        "",
        "Negative prompt:",
        VISUAL_NEGATIVE_PROMPT,
        "",
        "Note:",
        "Do not generate Chinese words inside the image. Leave clean blank areas for manual Chinese labels during layout.",
    ])


def visual_base_scene():
    return (
        "realistic commercial lifestyle photography, Chinese/Asian woman age 50-58, "
        "natural mature beauty, realistic skin texture, neat dark hair, calm confident expression, "
        "upright posture, practical elegant summer outfit, clear full-body clothing visibility, "
        "warm natural daylight, clean real street or simple home entrance background, dignified and trustworthy mood"
    )


def visual_teaching_prompts(outline):
    title = outline.get("selected_title", "")
    cover_main = outline.get("cover_main", "穿搭重点")
    cover_sub = outline.get("cover_sub", "看懂细节")
    points = parse_pain_points(outline.get("pain_points", ""))
    while len(points) < 4:
        points.append(("细节不够清楚", "读者看完不知道该改哪里。", "用一张局部对比图讲清一个动作。"))

    base = visual_base_scene()
    prompts = [
        {
            "role": "cover",
            "aspect": "4:3",
            "teaching_goal": "封面负责点击：人群、单品和结果一眼清楚",
            "placement": "公众号封面，不嵌入正文",
            "prompt": (
                f"{base}. A tasteful 50+ woman wearing a clean blouse and a flattering midi skirt, "
                "the skirt length is over the knee and not at the widest calf, shoes are simple low-heel or clean sandals, "
                "low-saturation colors, outfit looks practical and expensive without luxury. "
                "Composition leaves a large clean blank area on the left for later headline overlay. "
                f"Article title direction: {title}. Cover copy will be added later: {cover_main}, {cover_sub}. No text in image."
            ),
        },
        {
            "role": "before-after-overview",
            "aspect": "16:9",
            "teaching_goal": "先让读者看懂：错法和改法差在哪里",
            "placement": "正文开头后第一张图",
            "prompt": (
                f"{base}. A clear side-by-side full-body comparison of the same mature woman in two skirt outfits. "
                "Left side shows common wrong styling: skirt hem stops at the widest calf, busy or overly bright pattern, unclear waistline, heavy shoes. "
                "Right side shows improved styling: skirt length over knee but not ankle-covering, low-saturation color, visible waistline, simple low-heel shoes, cleaner proportion. "
                "Both sides use the same background and camera angle for easy comparison, enough blank space for manual Chinese labels, no text in image."
            ),
        },
    ]

    detail_roles = [
        ("detail-skirt-length", "用全身对比讲清裙长"),
        ("detail-color-pattern", "用局部和全身结合讲清花色/颜色"),
        ("detail-waistline", "用腰部特写讲清比例"),
        ("detail-shoes", "用鞋子和裙摆特写讲清鞋型"),
    ]
    for index, (problem, reason, fix) in enumerate(points[:4]):
        role, placement_goal = detail_roles[index]
        prompts.append({
            "role": role,
            "aspect": "4:3",
            "teaching_goal": f"{problem}：{fix}",
            "placement": f"正文第 {index + 1} 个痛点段落后",
            "prompt": (
                f"{base}. Teaching image for mature women's skirt styling. "
                f"Show the problem clearly: {problem}. Why it looks wrong: {reason}. "
                f"Show the better styling clearly: {fix}. "
                "Use two clean examples or one close-up plus one full-body view, make the relevant clothing detail large and easy to see. "
                f"The picture must teach this one action: {placement_goal}. "
                "No text in image, leave room for later arrows and Chinese annotation."
            ),
        })

    prompts.extend([
        {
            "role": "outfit-formula-board",
            "aspect": "16:9",
            "teaching_goal": "给读者 4 套可以照着穿的搭配公式",
            "placement": "四个痛点讲完后",
            "prompt": (
                "A clean 2x2 outfit formula board, realistic product-style fashion photography, four practical outfits for Chinese/Asian women age 50-58. "
                "Each outfit uses a midi skirt with a different easy top: simple blouse, light knit top, crisp shirt, neat T-shirt. "
                "Low-saturation colors, clear shoes and accessories, no luxury logo, not influencer style. "
                "Flat-lay or mannequin-style arrangement is acceptable, each outfit separated clearly, no text in image."
            ),
        },
        {
            "role": "collection-checklist-card",
            "aspect": "4:3",
            "teaching_goal": "结尾收藏清单的视觉底图",
            "placement": "结尾收藏清单前",
            "prompt": (
                "A clean practical checklist background photo for mature women's fashion article. "
                "Neutral tabletop with a folded blouse, midi skirt fabric, low-heel shoes, small earrings, and a soft measuring tape arranged neatly. "
                "Warm daylight, realistic texture, plenty of blank space for adding Chinese checklist text later, no generated text, no logo, no watermark."
            ),
        },
    ])
    return prompts[:VISUAL_IMAGE_COUNT_TARGET]


def build_visual_teaching_pack(outline, draft_dir, article_text=""):
    prompt_dir = draft_dir / "imgs" / "prompts_teaching_v1"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    prompts = visual_teaching_prompts(outline)

    prompt_files = []
    plan_rows = [
        "# 教学型配图方案 V1",
        "",
        "这套图的目标不是装饰，而是让读者看完能照着改。每张图只讲一个动作，避免一张图塞太多信息。",
        "",
        f"- 目标图片数：{len(prompts)} 张",
        "- 生成策略：先生成无文字图片，再在排版阶段人工加中文标题、箭头和标签。",
        "- 风格底线：真实、清楚、体面、接近 50+ 普通女性，不做网红滤镜和夸张杂志感。",
        "",
        "| 序号 | 角色 | 图片比例 | 放置位置 | 教学目标 | 提示词文件 |",
        "|---:|---|---|---|---|---|",
    ]

    for index, spec in enumerate(prompts):
        filename = prompt_filename(index, spec["role"])
        path = prompt_dir / filename
        path.write_text(
            build_prompt_doc(
                spec["role"],
                spec["aspect"],
                spec["teaching_goal"],
                spec["prompt"],
                spec["placement"],
            ),
            encoding="utf-8",
        )
        prompt_files.append(path)
        plan_rows.append(
            f"| {index} | {spec['role']} | {spec['aspect']} | {spec['placement']} | {spec['teaching_goal']} | {path.as_posix()} |"
        )

    plan_rows.extend([
        "",
        "## 人工质检标准",
        "",
        "- [ ] 是否能一眼看懂这张图在讲哪个穿搭问题。",
        "- [ ] 单品是否足够清楚：裙长、花色、腰线、鞋子不能被遮挡。",
        "- [ ] 模特年龄感是否自然接近 50+，不年轻化、不塑料磨皮。",
        "- [ ] 是否避免把中文直接交给生图模型生成。",
        "- [ ] 是否能和正文段落一一对应，而不是只当氛围图。",
    ])
    if article_text:
        plan_rows.extend([
            "",
            "## 排版提醒",
            "",
            "正文排版时，先放前后对比图，再按每个痛点放对应细节图，最后放搭配公式图和收藏清单图。",
        ])

    plan_path = draft_dir / "visual_teaching_plan.md"
    plan_path.write_text("\n".join(plan_rows), encoding="utf-8")
    return {
        "plan": plan_path,
        "prompt_dir": prompt_dir,
        "prompt_files": prompt_files,
        "image_count_target": len(prompt_files),
        "status": "prompts_ready",
    }


def update_yaml_visual_fields(yaml_path, visual_pack):
    if not yaml_path.exists():
        return
    remove_keys = {
        "visual_pack_status",
        "visual_image_count_target",
        "visual_teaching_plan",
        "visual_prompt_dir",
        "visual_next_action",
    }
    lines = []
    for line in yaml_path.read_text(encoding="utf-8").splitlines():
        key = line.split(":", 1)[0].strip()
        if key not in remove_keys:
            lines.append(line)
    lines.extend([
        f'visual_pack_status: "{visual_pack["status"]}"',
        f'visual_image_count_target: {visual_pack["image_count_target"]}',
        f'visual_teaching_plan: "{visual_pack["plan"].as_posix()}"',
        f'visual_prompt_dir: "{visual_pack["prompt_dir"].as_posix()}"',
        'visual_next_action: "人工确认每张图是否清楚表达一个穿搭知识点，再生成图片或上传素材"',
    ])
    yaml_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_outline_for_date(date_text, title=""):
    tag = date_text.replace("-", "")
    path = DATA_DIR / f"content_outlines_daily_{tag}.csv"
    rows = read_csv(path)
    if not rows:
        raise FileNotFoundError(f"No outline rows found: {path}")
    if title:
        for row in rows:
            if row.get("selected_title", "").strip() == title.strip():
                return path, row
    return path, rows[0]


def refresh_latest_visuals():
    record_path = DATA_DIR / "latest_daily_article.json"
    record = read_json(record_path, {})
    if not record:
        raise FileNotFoundError(f"No latest daily article record found: {record_path}")

    draft_dir = Path(record["draft_dir"])
    article_path = Path(record.get("files", {}).get("article", draft_dir / "article.md"))
    article_text = article_path.read_text(encoding="utf-8") if article_path.exists() else ""
    outline_path, outline = load_outline_for_date(record.get("date", datetime.now().strftime("%Y-%m-%d")), record.get("title", ""))
    visual_pack = build_visual_teaching_pack(outline, draft_dir, article_text)

    files = record.setdefault("files", {})
    files["visual_teaching_plan"] = str(visual_pack["plan"])
    files["image_prompt_dir"] = str(visual_pack["prompt_dir"])

    quality_path = Path(files.get("quality_checklist", draft_dir / "quality_checklist.md"))
    cover_path = Path(files.get("cover_suggestions", draft_dir / "cover_suggestions.md"))
    summary_path = Path(files.get("summary", draft_dir / "daily_package_summary.md"))
    if quality_path.exists():
        quality_path.write_text(build_quality_checklist(outline), encoding="utf-8")
    if cover_path.exists():
        cover_path.write_text(build_cover_suggestions(outline), encoding="utf-8")
    if summary_path.exists():
        summary = summary_path.read_text(encoding="utf-8")
        marker = "## 教学型配图升级"
        if marker not in summary:
            summary = "\n".join([
                summary.rstrip(),
                "",
                marker,
                "",
                f"- 目标图片数：{visual_pack['image_count_target']} 张。",
                f"- 配图方案：{visual_pack['plan']}",
                f"- 生图提示词目录：{visual_pack['prompt_dir']}",
                "- 当前状态：只生成配图方案和提示词，不自动发布、不自动群发。",
                "",
            ])
            summary_path.write_text(summary, encoding="utf-8")

    record["visual_pack_status"] = visual_pack["status"]
    record["visual_image_count_target"] = visual_pack["image_count_target"]
    record["visual_prompt_count"] = len(visual_pack["prompt_files"])
    record["visual_outline_source"] = str(outline_path)
    record["stage"] = "正文初稿+教学配图方案"
    record["next_action"] = "人工质检标题、摘要、封面、正文和8张教学型配图"

    update_yaml_visual_fields(Path(files.get("article_yaml", draft_dir / "article.yaml")), visual_pack)
    write_json(record_path, record)

    runs = read_json(RUN_LOG, {"runs": []})
    for item in runs.get("runs", []):
        if item.get("article_id") == record.get("article_id"):
            item.update({
                "stage": record["stage"],
                "visual_pack_status": visual_pack["status"],
                "visual_image_count_target": visual_pack["image_count_target"],
                "files": {**item.get("files", {}), **files},
            })
    write_json(RUN_LOG, runs)
    return record


def local_article_draft(outline):
    title = outline["selected_title"]
    opening = outline.get("opening", "")
    pain_points = parse_pain_points(outline.get("pain_points", ""))
    checklist = split_lines(outline.get("collection_checklist", ""))

    lines = [
        f"# {title}",
        "",
        opening or "很多女人不是不会穿，而是容易输在细节。越到成熟年龄，穿衣越要讲究分寸：不要太用力，也不要太随便。",
        "",
        "真正显贵的穿搭，往往不是一眼看上去多贵，而是比例、颜色、版型和细节都让人舒服。下面这几个地方，普通人最容易踩坑，也最值得先改。",
        "",
    ]

    for index, (problem, reason, fix) in enumerate(pain_points, start=1):
        lines.extend([
            f"## {index}. {problem}",
            "",
            f"这个问题很常见。{reason}",
            "",
            f"更稳的做法是：{fix}",
            "",
            "写到这里要提醒一句，成熟女人穿衣不是为了装年轻，而是让自己看起来干净、舒展、有精神。只要这个细节换对，整套衣服的感觉就会轻很多。",
            "",
        ])

    lines.extend([
        "## 最后给你一份收藏清单",
        "",
    ])
    for item in checklist:
        lines.append(f"- {item}")
    if not checklist:
        lines.extend([
            "- 先看比例，再看流行。",
            "- 先保证干净利落，再考虑亮点。",
            "- 每一套都要能照着穿，不追求空泛的精致感。",
        ])

    lines.extend([
        "",
        "衣服不用很多，但每一件都要选得明白。到了 50+，穿衣最重要的不是跟别人比，而是让自己每天出门时，都觉得舒服、体面、心里有底。",
    ])
    return "\n".join(lines)


def deepseek_article_draft(outline, quality_profile, values):
    api_key = values.get("DEEPSEEK_API_KEY", "").strip()
    base_url = values.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = values.get("DEEPSEEK_MODEL", "deepseek-chat").strip() or "deepseek-chat"
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is missing")

    prompt = f"""
你是微信公众号穿搭作者，目标读者是 40-60 岁普通女性。
请根据质量规则和提纲写一篇公众号正文初稿。

质量规则：
{quality_profile}

提纲：
标题：{outline.get('selected_title', '')}
主题：{outline.get('topic', '')}
开头：{outline.get('opening', '')}
痛点与改法：
{outline.get('pain_points', '')}
收藏清单：
{outline.get('collection_checklist', '')}

要求：
1. 语言自然、有共鸣，不要有明显 AI 腔。
2. 每一节都按“错在哪里-为什么错-换成什么”展开。
3. 不要使用“逆龄”“像少女”“老年人”等冒犯或夸张表达。
4. 结尾整理收藏清单。
5. 不要自动发布，不要写营销话术。
""".strip()

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "你擅长写自然、具体、适合微信公众号的中文穿搭文章。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }
    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"DeepSeek HTTP {error.code}: {body}") from error
    return data["choices"][0]["message"]["content"].strip()


def build_quality_checklist(outline):
    return "\n".join([
        "# 质量检查清单",
        "",
        "- [ ] 标题包含人群、单品/场景、痛点、数字方法、结果利益。",
        "- [ ] 开头 80 字内讲清目标读者和问题。",
        "- [ ] 正文每节都有“错在哪里-为什么错-换成什么”。",
        "- [ ] 结尾有收藏清单。",
        "- [ ] 没有“逆龄”“像少女”“老年人”等冒犯或夸张表达。",
        "- [ ] 封面文字不超过两行。",
        "- [ ] 配图不是装饰图，而是教学图：每张图都讲清一个穿搭动作。",
        "- [ ] 正文默认至少 7-8 张图：封面、前后对比、4 张细节教学、搭配公式、收藏清单。",
        "- [ ] 单品细节必须看清：裙长、花色、腰线、鞋子不能被遮挡。",
        "- [ ] AI 图中不直接生成中文文字，中文标签、箭头和标题后期排版时再加。",
        "- [ ] 发布前必须人工预览，不自动群发。",
        "",
        f"对应标题：{outline.get('selected_title', '')}",
    ])


def build_title_review(title_rows):
    lines = [
        "# 标题复核结果",
        "",
        "| 排名 | 是否选中 | 标题 | 分数 | 判断 | 缺口 |",
        "|---:|---|---|---:|---|---|",
    ]
    for row in title_rows[:10]:
        lines.append(
            f"| {row.get('rank', '')} | {row.get('selected', '')} | {row.get('title', '').replace('|', ' ')} | {row.get('title_score', '')} | {row.get('decision', '')} | {row.get('missing', '')} |"
        )
    return "\n".join(lines)


def build_cover_suggestions(outline):
    return "\n".join([
        "# 封面建议",
        "",
        f"- 主文案：{outline.get('cover_main', '')}",
        f"- 副文案：{outline.get('cover_sub', '')}",
        "- 画面：真实穿搭图优先，年龄感接近 45-60 岁，干净自然，不要网红感。",
        "- 构图：人物或单品放右侧，左侧留标题区。",
        "- 正文配图：不要只放好看的模特图，要包含前后对比、局部细节、搭配公式和收藏清单。",
        "- 文字处理：AI 生图不直接写中文，封面标题和正文标注后期人工加，避免乱码和假字。",
        "- 规则：封面仅作为候选建议，发布前必须人工确认。",
    ])


def build_article_yaml(article_id, title, draft_dir, visual_pack=None):
    lines = [
        f'title: "{title}"',
        'author: "春江绿了水暖"',
        'digest: "根据每日质量学习生成的公众号草稿，发布前需要人工复核标题、摘要、封面、正文和配图。"',
        'content_source: "article.md"',
        "publish_completed: false",
        'stage: "每日自动创作：正文初稿"',
        'next_action: "人工质检标题、摘要、封面、正文和教学型配图"',
        f'article_id: "{article_id}"',
        f'draft_dir: "{draft_dir.as_posix()}"',
        f'created_at: "{datetime.now().isoformat(timespec="seconds")}"',
        'auto_publish: false',
    ]
    if visual_pack:
        lines.extend([
            f'visual_pack_status: "{visual_pack["status"]}"',
            f'visual_image_count_target: {visual_pack["image_count_target"]}',
            f'visual_teaching_plan: "{visual_pack["plan"].as_posix()}"',
            f'visual_prompt_dir: "{visual_pack["prompt_dir"].as_posix()}"',
            'visual_next_action: "人工确认每张图是否清楚表达一个穿搭知识点，再生成图片或上传素材"',
        ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="每日公众号文章创作总控 V1")
    parser.add_argument("--force", action="store_true", help="同一天已生成时仍重新生成一篇")
    parser.add_argument("--skip-upstream", action="store_true", help="跳过学习/策略/标题提纲生成，只使用现有 CSV")
    parser.add_argument("--visuals-only-latest", action="store_true", help="只给最新一篇草稿刷新教学型配图方案")
    args = parser.parse_args()

    if args.visuals_only_latest:
        record = refresh_latest_visuals()
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return

    today = datetime.now().strftime("%Y-%m-%d")
    tag = f"daily_{today.replace('-', '')}"
    runs = read_json(RUN_LOG, {"runs": []})
    existing = next((item for item in runs["runs"] if item.get("date") == today and item.get("status") == "draft_created"), None)
    if existing and not args.force:
        print(json.dumps({"status": "skipped_existing", **existing}, ensure_ascii=False, indent=2))
        return

    outputs = {}
    if not args.skip_upstream:
        outputs["quality_learning"] = run_step(["daily_quality_learning_v1.py"])
        outputs["strategy"] = run_step(["strategy_agent.py"])
        outputs["content_production"] = run_step(["content_production_v1.py", "--output-tag", tag])

    outline_path, outline = selected_outline(f"_{tag}")
    title_path, title_rows = selected_titles(f"_{tag}")
    outline, rotation_note = apply_daily_rotation(outline, runs)
    quality_profile_path = DATA_DIR / "ai_writing_quality_profile.md"
    quality_profile = quality_profile_path.read_text(encoding="utf-8") if quality_profile_path.exists() else ""

    article_id = next_article_id()
    title = outline.get("selected_title", "").strip() or "每日公众号文章草稿"
    draft_dir = DRAFTS_DIR / f"{article_id}-{today.replace('-', '')}-{slugify(title)}"
    draft_dir.mkdir(parents=True, exist_ok=True)
    (draft_dir / "imgs").mkdir(exist_ok=True)

    values = load_env()
    used_model = "local_template"
    try:
        if env_flag(values, "ENABLE_AUTO_WRITING") and values.get("DEEPSEEK_API_KEY", "").strip():
            article = deepseek_article_draft(outline, quality_profile, values)
            used_model = values.get("DEEPSEEK_MODEL", "deepseek-chat")
        else:
            article = local_article_draft(outline)
    except Exception as error:
        article = local_article_draft(outline)
        used_model = f"local_template_after_ai_error: {error}"

    visual_pack = build_visual_teaching_pack(outline, draft_dir, article)

    files = {
        "article": draft_dir / "article.md",
        "quality_checklist": draft_dir / "quality_checklist.md",
        "title_review": draft_dir / "title_review.md",
        "cover_suggestions": draft_dir / "cover_suggestions.md",
        "visual_teaching_plan": visual_pack["plan"],
        "image_prompt_dir": visual_pack["prompt_dir"],
        "article_yaml": draft_dir / "article.yaml",
        "summary": draft_dir / "daily_package_summary.md",
    }

    files["article"].write_text(article, encoding="utf-8")
    files["quality_checklist"].write_text(build_quality_checklist(outline), encoding="utf-8")
    files["title_review"].write_text(build_title_review(title_rows), encoding="utf-8")
    files["cover_suggestions"].write_text(build_cover_suggestions(outline), encoding="utf-8")
    files["article_yaml"].write_text(build_article_yaml(article_id, title, draft_dir, visual_pack), encoding="utf-8")
    files["summary"].write_text(
        "\n".join([
            "# 每日自动创作草稿包",
            "",
            f"- 日期：{today}",
            f"- 文章ID：{article_id}",
            f"- 标题：{title}",
            f"- 生成方式：{used_model}",
            f"- 来源提纲：{outline_path}",
            f"- 来源标题实验：{title_path}",
            f"- 教学型配图：{visual_pack['image_count_target']} 张图的方案和提示词已生成。",
            "- 状态：正文初稿+教学配图方案，待人工质检；不自动发布。",
        ]),
        encoding="utf-8",
    )

    record = {
        "date": today,
        "article_id": article_id,
        "topic": outline.get("topic", ""),
        "title": title,
        "draft_dir": str(draft_dir),
        "status": "draft_created",
        "stage": "正文初稿+教学配图方案",
        "used_model": used_model,
        "rotation_note": rotation_note,
        "visual_pack_status": visual_pack["status"],
        "visual_image_count_target": visual_pack["image_count_target"],
        "visual_prompt_count": len(visual_pack["prompt_files"]),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "files": {name: str(path) for name, path in files.items()},
    }
    runs["runs"] = [item for item in runs["runs"] if not (item.get("date") == today and item.get("article_id") == article_id)]
    runs["runs"].append(record)
    runs["runs"] = runs["runs"][-60:]
    write_json(RUN_LOG, runs)
    write_json(DATA_DIR / "latest_daily_article.json", record)

    print(json.dumps(record, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
