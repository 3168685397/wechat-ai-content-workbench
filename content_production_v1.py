import argparse
import csv
import re
from datetime import datetime
from html import escape as xml_escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from strategy_agent import (
    DATA_DIR,
    REPORTS_DIR,
    ROOT,
    classify_title_type,
    load_json,
    md_escape,
    score_title,
)


TITLE_FIELDS = [
    "run_time",
    "source_task_card",
    "rank",
    "selected",
    "title",
    "title_type",
    "audience_score",
    "item_scene_score",
    "pain_score",
    "number_score",
    "result_score",
    "title_score",
    "decision",
    "missing",
    "strength",
    "suggested_fix",
    "safe_for_audience",
]

OUTLINE_FIELDS = [
    "run_time",
    "source_task_card",
    "selected_title",
    "topic",
    "opening",
    "pain_points",
    "solution_points",
    "collection_checklist",
    "cover_main",
    "cover_sub",
    "draft_prompt",
]


def read_text(path):
    return path.read_text(encoding="utf-8")


def write_csv(path, rows, fields):
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def excel_col(index):
    name = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def cell_xml(value, row_index, col_index):
    cell_ref = f"{excel_col(col_index)}{row_index}"
    if value is None:
        value = ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{cell_ref}"><v>{value}</v></c>'
    text = xml_escape(str(value))
    return (
        f'<c r="{cell_ref}" t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is>'
        f"</c>"
    )


def worksheet_xml(headers, rows):
    matrix = [headers]
    for row in rows:
        matrix.append([row.get(field, "") for field in headers])

    row_xml = []
    for row_index, values in enumerate(matrix, start=1):
        cells = "".join(cell_xml(value, row_index, col_index) for col_index, value in enumerate(values))
        row_xml.append(f'<row r="{row_index}">{cells}</row>')

    widths = [18, 18, 10, 10, 42, 14, 12, 14, 28, 36, 40, 14]
    column_xml = "".join(
        f'<col min="{index}" max="{index}" width="{width}" customWidth="1"/>'
        for index, width in enumerate(widths, start=1)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<cols>{column_xml}</cols>"
        f"<sheetData>{''.join(row_xml)}</sheetData>"
        "</worksheet>"
    )


def write_xlsx(path, sheets):
    path.parent.mkdir(exist_ok=True)
    with ZipFile(path, "w", ZIP_DEFLATED) as xlsx:
        xlsx.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for index, _ in enumerate(sheets, start=1)
            )
            + "</Types>",
        )
        xlsx.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        xlsx.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            "<sheets>"
            + "".join(
                f'<sheet name="{xml_escape(sheet_name[:31])}" sheetId="{index}" r:id="rId{index}"/>'
                for index, (sheet_name, _, _) in enumerate(sheets, start=1)
            )
            + "</sheets></workbook>",
        )
        xlsx.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{index}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{index}.xml"/>'
                for index, _ in enumerate(sheets, start=1)
            )
            + f'<Relationship Id="rId{len(sheets) + 1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
            "</Relationships>",
        )
        xlsx.writestr(
            "xl/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="1"><font><sz val="11"/><name val="Microsoft YaHei"/></font></fonts>'
            '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
            "</styleSheet>",
        )
        for index, (_, headers, rows) in enumerate(sheets, start=1):
            xlsx.writestr(f"xl/worksheets/sheet{index}.xml", worksheet_xml(headers, rows))


def latest_task_card():
    cards = sorted(REPORTS_DIR.glob("*_content_task_card_v2.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not cards:
        raise FileNotFoundError("没有找到 *_content_task_card_v2.md，请先运行 python strategy_agent.py")
    return cards[0]


def first_match(text, pattern, default=""):
    match = re.search(pattern, text, flags=re.M)
    return match.group(1).strip() if match else default


def parse_task_card(path):
    text = read_text(path)
    return {
        "path": path,
        "topic": first_match(text, r"^- 主题：(.+)$"),
        "recommended_title": first_match(text, r"^- 推荐标题：(.+)$"),
        "title_type": first_match(text, r"^- 标题类型：(.+)$"),
        "formula": first_match(text, r"^- 标题公式：(.+)$"),
        "reader_insight": first_match(text, r"^- 读者洞察：(.+)$"),
        "execution_reason": first_match(text, r"^- 执行理由：(.+)$"),
        "cover_main": first_match(text, r"^- 主文案：(.+)$"),
        "cover_sub": first_match(text, r"^- 副文案：(.+)$"),
        "raw": text,
    }


def extract_first(title, words, fallback):
    words = sorted([w for w in words if w], key=len, reverse=True)
    for word in words:
        if word in title:
            return word
    return fallback


def extract_components(task, config):
    title = task["recommended_title"]
    keywords = config["keywords"]
    audience = extract_first(title, keywords["audience"], "50+女人")
    item = extract_first(title, keywords["item_scene"], "半身裙")
    pain = extract_first(title, keywords["pain"], "显老")
    result = extract_first(title, keywords["result"], "显贵")
    if item == "裙":
        item = "半身裙"
    return {
        "audience": audience,
        "item": item,
        "pain": pain,
        "result": result,
    }


def dedupe_titles(titles):
    seen = set()
    result = []
    for title in titles:
        clean = re.sub(r"\s+", "", title)
        if clean in seen:
            continue
        seen.add(clean)
        result.append(title.strip())
    return result


def generate_title_candidates(task, config):
    c = extract_components(task, config)
    audience = c["audience"]
    item = c["item"]
    pain = c["pain"]
    result = c["result"]

    titles = [
        task["recommended_title"],
        f"{audience}穿{item}，最怕这3个{pain}细节，换成这4种更{result}",
        f"{audience}穿{item}别只看花色，记住这4个细节更{result}",
        f"{audience}穿{item}，少碰这3种{pain}款，换成这4种更{result}",
        f"真正穿着得体的女人，穿{item}不只看花色，关键是这4个细节",
        f"{audience}夏天穿{item}，这3个地方选错，再贵也{pain}",
        f"{audience}穿{item}想{result}，别犯这3个错，照着4套穿更利落",
        f"{audience}穿{item}，不是越花越好看，记住这4点更提气色",
        f"{audience}穿{item}总{pain}？问题不在身材，而在这4个细节",
        f"{audience}普通身材穿{item}，避开这3个坑，气质会干净很多",
        f"{audience}穿{item}，裙长、花色、鞋子别选错，这4种更{result}",
        f"{audience}穿{item}想有气质，少穿这3种款式，换成这4种更耐看",
    ]
    return dedupe_titles(titles)[:10]


def audience_risk(title):
    risky_words = ["逆龄", "年轻20岁", "老年人", "老太太", "装嫩神器", "显嫩到像少女"]
    hits = [word for word in risky_words if word in title]
    if hits:
        return False, "含不适合成熟读者的夸张或冒犯表达：" + "、".join(hits)
    return True, "表达体面、具体，没有明显冒犯或夸张承诺"


def strength_text(score):
    parts = []
    hits = score["hits"]
    if hits["audience"]:
        parts.append("人群明确")
    if hits["item_scene"]:
        parts.append("单品/场景明确")
    if hits["pain"]:
        parts.append("痛点明确")
    if hits["number"]:
        parts.append("有数字方法")
    if hits["result"]:
        parts.append("结果利益明确")
    if hits["story_hook"]:
        parts.append("有反差钩子")
    return "、".join(parts) or "结构信号较弱"


def suggested_fix(score, title, components):
    if not score["missing"]:
        return "可进入提纲阶段，重点保证正文有清单和可照做方法"
    fixes = []
    missing = set(score["missing"])
    if "人群明确" in missing:
        fixes.append(f"加上{components['audience']}")
    if "单品/场景明确" in missing:
        fixes.append(f"加上{components['item']}")
    if "痛点明确" in missing:
        fixes.append(f"加上{components['pain']}或廉价感")
    if "数字方法明确" in missing:
        fixes.append("加上3个问题或4种改法")
    if "结果利益明确" in missing:
        fixes.append(f"加上更{components['result']}、提气色或更利落")
    if "反差钩子明确" in missing:
        fixes.append("如果走故事型，加上不是/真正/根本这类认知反差")
    if not fixes:
        fixes.append("补齐标题里的具体对象、问题和结果")
    return "；".join(fixes)


def score_candidates(titles, task, config):
    components = extract_components(task, config)
    rows = []
    for title in titles:
        score = score_title(title, config)
        safe, safe_note = audience_risk(title)
        title_type = classify_title_type(title, score)
        rows.append({
            "title": title,
            "title_type": title_type,
            "title_score": score["total"],
            "decision": "入选" if score["total"] >= config.get("title_score_threshold", 8) and safe else score["decision"],
            "missing": "、".join(score["missing"]) or "无",
            "strength": strength_text(score),
            "suggested_fix": suggested_fix(score, title, components),
            "safe_for_audience": safe_note,
            "score_detail": score,
            "safe": safe,
        })

    rows.sort(
        key=lambda r: (
            r["safe"],
            r["title_score"],
            "半身裙" in r["title"],
            "50+" in r["title"],
            -len(r["title"]),
        ),
        reverse=True,
    )
    for idx, row in enumerate(rows, start=1):
        row["rank"] = idx
        row["selected"] = "是" if idx == 1 else "否"
    return rows


def outline_for_title(title, task):
    item = "半身裙"
    if "T恤" in title:
        item = "T恤"
    elif "绿色" in title:
        item = "绿色"
    elif "衬衫" in title:
        item = "衬衫"
    elif "裤" in title:
        item = "裤子"

    if item == "半身裙":
        pain_points = [
            ("裙长卡在小腿最粗处", "容易显矮、显拖沓，整个人不够利落", "选过膝不过踝的长度，露出脚踝或鞋面"),
            ("花色太碎或太艳", "容易显乱、显廉价，也会压住气色", "优先低饱和花色、纯色或小面积图案"),
            ("腰线不清楚", "上下比例被压低，显得没精神", "上衣塞一点、加腰带，或选择高腰半身裙"),
            ("鞋子太厚重或太幼态", "会破坏成熟女人的体面感", "换浅口鞋、低跟鞋、简洁凉鞋"),
        ]
    elif item == "绿色":
        pain_points = [
            ("荧光绿太亮", "容易显黑，也显得用力过猛", "换豆绿色、灰绿色、浅草绿"),
            ("墨绿色大面积穿", "夏天容易显沉闷、显老气", "把深绿放在下装或配饰上"),
            ("绿色和复杂花色叠加", "视觉太乱，不够干净", "绿色只保留一个重点，其他单品用米白、浅灰"),
            ("面料太软塌", "颜色再好也容易显廉价", "选有垂感或微挺括的面料"),
        ]
    elif item == "T恤":
        pain_points = [
            ("领口太松", "容易像家居服，显得没精神", "选合身圆领、V领或小方领"),
            ("面料太软塌", "容易贴身暴露身形，也显廉价", "选有骨感的棉或混纺"),
            ("下装太随便", "整体会变普通", "配半身裙、直筒裤或九分裤"),
            ("没有配饰焦点", "基础款容易显寡淡", "加耳饰、手表、丝巾其中一个"),
        ]
    else:
        pain_points = [
            ("版型太松或太紧", "容易显臃肿，也不够得体", "选合身、有线条但不贴身的款式"),
            ("颜色太暗沉", "容易压气色", "换低饱和浅色或干净中性色"),
            ("搭配缺少重点", "看起来普通，没有完成感", "用鞋包、腰线或配饰做一个焦点"),
            ("细节太多", "容易显乱、显廉价", "减少装饰，保留一个亮点"),
        ]

    opening = (
        f"开头先点明：{task['reader_insight']} 不批评读者身材，先说“很多人不是不会穿，而是细节选错了”。"
    )
    solutions = [f"{idx}. {problem}：{reason}。改法：{fix}。" for idx, (problem, reason, fix) in enumerate(pain_points, start=1)]
    checklist = [
        "裙长/版型先看比例，不只看流行",
        "颜色选择低饱和，先保证提气色",
        "腰线、鞋子、配饰决定最后的精致感",
        "每套搭配都要让普通人能照着穿",
    ]
    draft_prompt = (
        "请根据这个提纲写公众号初稿。要求：不要直接写成广告；不要使用逆龄、年轻20岁等夸张表达；"
        "每个痛点都按“错在哪里-为什么错-怎么换”展开；结尾整理收藏清单；目标读者是40-60岁普通女性。"
    )
    return {
        "opening": opening,
        "pain_points": pain_points,
        "solution_points": solutions,
        "collection_checklist": checklist,
        "draft_prompt": draft_prompt,
    }


def render_title_report(task, scored_rows):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    best = scored_rows[0]
    lines = [
        "# 标题实验器 V1",
        "",
        f"生成时间：{now}",
        f"来源任务卡：{task['path'].name}",
        "",
        "## 主线提醒",
        "",
        "这一步只做标题实验，不写正文。目标是让 AI 不再拿一个标题去赌，而是先生成、评分、筛选，再进入提纲。",
        "",
        "## 任务卡输入",
        "",
        f"- 主题：{task['topic']}",
        f"- 原推荐标题：{task['recommended_title']}",
        f"- 标题公式：{task['formula']}",
        f"- 读者洞察：{task['reader_insight']}",
        "",
        "## 最推荐标题",
        "",
        f"- 标题：{best['title']}",
        f"- 标题类型：{best['title_type']}",
        f"- 标题评分：{best['title_score']}/10",
        f"- 可用判断：{best['decision']}",
        f"- 优点：{best['strength']}",
        f"- 缺口：{best['missing']}",
        "",
        "## 10 个候选标题评分",
        "",
        "| 排名 | 标题 | 类型 | 分数 | 判断 | 缺口 | 修改建议 |",
        "|---:|---|---|---:|---|---|---|",
    ]
    for row in scored_rows:
        lines.append(
            f"| {row['rank']} | {md_escape(row['title'])} | {row['title_type']} | {row['title_score']}/10 | {row['decision']} | {md_escape(row['missing'])} | {md_escape(row['suggested_fix'])} |"
        )
    lines.extend([
        "",
        "## 使用规则",
        "",
        "- 8 分以上才进入提纲。",
        "- 如果多个标题都是 10 分，优先选择更具体、更体面、更少夸张的那个。",
        "- 标题确定后，才允许进入提纲生成；仍然不要直接写全文。",
        "",
    ])
    return "\n".join(lines)


def render_outline_report(task, best_title, outline):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 提纲生成器 V1",
        "",
        f"生成时间：{now}",
        f"来源任务卡：{task['path'].name}",
        "",
        "## 选定标题",
        "",
        best_title,
        "",
        "## 写作定位",
        "",
        f"- 目标读者：40-60岁普通女性，想穿得体、显贵、有气色，但不想装嫩。",
        f"- 读者洞察：{task['reader_insight']}",
        "- 内容目标：提高收藏/在看，不追求空泛情绪表达。",
        "",
        "## 开头",
        "",
        outline["opening"],
        "",
        "## 痛点与改法",
        "",
    ]
    for idx, (problem, reason, fix) in enumerate(outline["pain_points"], start=1):
        lines.extend([
            f"### {idx}. {problem}",
            "",
            f"- 为什么会出问题：{reason}",
            f"- 具体改法：{fix}",
            "- 写作要求：要给普通人能理解的生活场景，不要只写审美判断。",
            "",
        ])
    lines.extend([
        "## 收藏清单",
        "",
    ])
    for item in outline["collection_checklist"]:
        lines.append(f"- {item}")
    lines.extend([
        "",
        "## 封面建议",
        "",
        f"- 主文案：{task['cover_main']}",
        f"- 副文案：{task['cover_sub']}",
        "- 画面：真人穿搭图优先，能看清单品、比例、鞋子和腰线。",
        "- 风格：真实、干净、体面，不要过度网红滤镜。",
        "",
        "## 给 AI 写正文的提示词",
        "",
        "```text",
        outline["draft_prompt"],
        "```",
        "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="标题实验器 + 提纲生成器 V1")
    parser.add_argument("--task-card", default="", help="指定 content_task_card_v2.md 路径；不填则使用最新任务卡")
    parser.add_argument("--output-tag", default="", help="测试时填写标记，例如 test，避免覆盖正式导出文件")
    args = parser.parse_args()

    task_path = Path(args.task_card).resolve() if args.task_card else latest_task_card()
    config = load_json(ROOT / "config.json")
    task = parse_task_card(task_path)
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    report_date = datetime.now().strftime("%Y-%m-%d")
    output_tag = re.sub(r"[^A-Za-z0-9_\-\u4e00-\u9fff]", "_", args.output_tag.strip())
    if output_tag and not output_tag.startswith("_"):
        output_tag = f"_{output_tag}"

    titles = generate_title_candidates(task, config)
    scored_rows = score_candidates(titles, task, config)
    best = scored_rows[0]
    outline = outline_for_title(best["title"], task)

    title_csv_rows = []
    for row in scored_rows:
        detail_scores = row["score_detail"]["scores"]
        detail_hits = row["score_detail"]["hits"]
        title_csv_rows.append({
            "run_time": run_time,
            "source_task_card": task_path.name,
            "rank": row["rank"],
            "selected": row["selected"],
            "title": row["title"],
            "title_type": row["title_type"],
            "audience_score": detail_scores.get("人群明确", 2 if detail_hits["audience"] else 0),
            "item_scene_score": detail_scores.get("单品/场景明确", 2 if detail_hits["item_scene"] else 0),
            "pain_score": detail_scores.get("痛点明确", 2 if detail_hits["pain"] else 0),
            "number_score": detail_scores.get("数字方法明确", 2 if detail_hits["number"] else 0),
            "result_score": detail_scores.get("结果利益明确", 2 if detail_hits["result"] else 0),
            "title_score": row["title_score"],
            "decision": row["decision"],
            "missing": row["missing"],
            "strength": row["strength"],
            "suggested_fix": row["suggested_fix"],
            "safe_for_audience": row["safe_for_audience"],
        })
    title_csv_path = DATA_DIR / f"title_experiments{output_tag}.csv"
    write_csv(title_csv_path, title_csv_rows, TITLE_FIELDS)

    outline_csv_rows = [{
        "run_time": run_time,
        "source_task_card": task_path.name,
        "selected_title": best["title"],
        "topic": task["topic"],
        "opening": outline["opening"],
        "pain_points": "\n".join([f"{p}｜{r}｜{f}" for p, r, f in outline["pain_points"]]),
        "solution_points": "\n".join(outline["solution_points"]),
        "collection_checklist": "\n".join(outline["collection_checklist"]),
        "cover_main": task["cover_main"],
        "cover_sub": task["cover_sub"],
        "draft_prompt": outline["draft_prompt"],
    }]
    outline_csv_path = DATA_DIR / f"content_outlines{output_tag}.csv"
    write_csv(outline_csv_path, outline_csv_rows, OUTLINE_FIELDS)

    xlsx_path = REPORTS_DIR / f"{report_date}_content_production_v1{output_tag}.xlsx"
    write_xlsx(
        xlsx_path,
        [
            ("标题实验", TITLE_FIELDS, title_csv_rows),
            ("提纲", OUTLINE_FIELDS, outline_csv_rows),
        ],
    )

    title_report_path = REPORTS_DIR / f"{report_date}_title_experiment_v1{output_tag}.md"
    outline_report_path = REPORTS_DIR / f"{report_date}_outline_v1{output_tag}.md"
    title_report_path.write_text(render_title_report(task, scored_rows), encoding="utf-8")
    outline_report_path.write_text(render_outline_report(task, best["title"], outline), encoding="utf-8")

    print(f"标题实验报告已生成：{title_report_path}")
    print(f"提纲报告已生成：{outline_report_path}")
    print(f"标题实验 CSV 已生成：{title_csv_path}")
    print(f"提纲 CSV 已生成：{outline_csv_path}")
    print(f"Excel 工作簿已生成：{xlsx_path}")


if __name__ == "__main__":
    main()
