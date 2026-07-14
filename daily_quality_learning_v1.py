import csv
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"

AUDIENCE_WORDS = ["50+", "50岁", "40岁", "中年", "妈妈", "女人", "80后", "普通女人", "熟龄"]
ITEM_WORDS = ["裙子", "半身裙", "连衣裙", "白衬衫", "衬衫", "T恤", "裤子", "阔腿裤", "鞋", "颜色", "绿色", "夏天", "配色"]
PAIN_WORDS = ["显老", "显胖", "显黑", "显矮", "廉价", "土", "装嫩", "沉闷", "配错", "别选", "少穿", "避开", "最怕", "不适合"]
RESULT_WORDS = ["显贵", "提气色", "清爽", "显瘦", "耐看", "高级", "有气质", "气质", "利落", "精神", "显白", "得体"]
STORY_WORDS = ["骗了我们", "不是靠", "不是长相", "真正", "根本不是", "普通人", "港剧", "气质不是"]


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def to_int(value):
    text = str(value or "").strip().replace(",", "")
    if not text:
        return 0
    try:
        return int(float(text))
    except ValueError:
        return 0


def safe_rate(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def median(values):
    values = sorted(values)
    if not values:
        return 0
    mid = len(values) // 2
    if len(values) % 2:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2


def hits(title, words):
    return [word for word in words if word in title]


def has_number(title):
    return bool(re.search(r"\d+\s*(个|种|套|条|点|处|组|款|分钟)?", title))


def title_score(title):
    detail = {
        "人群明确": 2 if hits(title, AUDIENCE_WORDS) else 0,
        "单品/场景明确": 2 if hits(title, ITEM_WORDS) else 0,
        "痛点明确": 2 if hits(title, PAIN_WORDS) else 0,
        "数字方法明确": 2 if has_number(title) else 0,
        "结果利益明确": 2 if hits(title, RESULT_WORDS) else 0,
    }
    total = sum(detail.values())
    missing = [name for name, score in detail.items() if score == 0]
    return {
        "total": total,
        "detail": detail,
        "missing": missing,
        "audience_hits": hits(title, AUDIENCE_WORDS),
        "item_hits": hits(title, ITEM_WORDS),
        "pain_hits": hits(title, PAIN_WORDS),
        "result_hits": hits(title, RESULT_WORDS),
        "story_hits": hits(title, STORY_WORDS),
        "has_number": has_number(title),
    }


def classify_title(title):
    if hits(title, STORY_WORDS):
        return "审美反差故事型"
    if any(word in title for word in ["别选", "少穿", "避开", "最怕", "配错", "显老", "显黑", "廉价"]):
        return "避雷改造型"
    if any(word in title for word in ["颜色", "绿色", "配色", "气色", "显白"]):
        return "配色显气色型"
    if hits(title, ITEM_WORDS):
        return "单品方法型"
    return "泛情绪型"


def quality_score(row):
    views = to_int(row.get("views") or row.get("effective_views"))
    likes = to_int(row.get("likes"))
    shares = to_int(row.get("shares"))
    collects = to_int(row.get("collects") or row.get("collects_or_haokan"))
    follows = to_int(row.get("new_follows"))
    # 阅读是入口，分享/收藏/关注代表更深层质量，适度加权。
    return views + shares * 80 + collects * 120 + likes * 20 + follows * 200


def merge_own_articles():
    rows = []
    rows.extend(read_csv(DATA_DIR / "my_articles.csv"))
    for row in read_csv(DATA_DIR / "wechat_publish_records.csv"):
        if row.get("status") and row.get("status") != "已发表":
            continue
        rows.append({
            "date": (row.get("publish_time") or row.get("publish_time_text") or "")[:10],
            "title": row.get("title", ""),
            "views": row.get("views", ""),
            "likes": row.get("likes", ""),
            "shares": row.get("shares", ""),
            "collects": row.get("collects_or_haokan", ""),
            "new_follows": row.get("new_follows", ""),
            "cover_type": "",
            "article_type": "",
            "notes": "来自发表记录",
        })

    by_title = {}
    for row in rows:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        current = by_title.get(title)
        if current is None or quality_score(row) >= quality_score(current):
            by_title[title] = row
    return list(by_title.values())


def analyze_articles(rows):
    analyzed = []
    for row in rows:
        title = row.get("title", "").strip()
        views = to_int(row.get("views"))
        shares = to_int(row.get("shares"))
        collects = to_int(row.get("collects"))
        likes = to_int(row.get("likes"))
        score = title_score(title)
        q_score = quality_score(row)
        analyzed.append({
            **row,
            "title": title,
            "views_int": views,
            "shares_int": shares,
            "collects_int": collects,
            "likes_int": likes,
            "share_rate": safe_rate(shares, views),
            "collect_rate": safe_rate(collects, views),
            "quality_score": q_score,
            "title_score": score,
            "title_type": classify_title(title),
        })
    return analyzed


def analyze_competitors():
    rows = []
    for row in read_csv(DATA_DIR / "competitor_articles.csv"):
        title = (row.get("title") or "").strip()
        if not title:
            continue
        score = title_score(title)
        rows.append({
            **row,
            "title": title,
            "title_score": score,
            "title_type": row.get("title_type") or classify_title(title),
        })
    return rows


def learn_rules(own, competitors):
    views = [row["views_int"] for row in own if row["views_int"] > 0]
    avg_views = sum(views) / len(views) if views else 0
    med_views = median(views)

    top = sorted(own, key=lambda row: row["quality_score"], reverse=True)[:8]
    weak = sorted(own, key=lambda row: (row["views_int"], row["title_score"]["total"]))[:8]

    top_type_counter = Counter(row["title_type"] for row in top)
    weak_missing_counter = Counter()
    top_words = defaultdict(Counter)
    weak_words = defaultdict(Counter)

    for row in top:
        score = row["title_score"]
        for key, values in [
            ("audience", score["audience_hits"]),
            ("item", score["item_hits"]),
            ("pain", score["pain_hits"]),
            ("result", score["result_hits"]),
        ]:
            top_words[key].update(values)

    for row in weak:
        weak_missing_counter.update(row["title_score"]["missing"])
        score = row["title_score"]
        for key, values in [
            ("audience", score["audience_hits"]),
            ("item", score["item_hits"]),
            ("pain", score["pain_hits"]),
            ("result", score["result_hits"]),
        ]:
            weak_words[key].update(values)

    competitor_type_counter = Counter(row["title_type"] for row in competitors)
    competitor_high = sorted(competitors, key=lambda row: row["title_score"]["total"], reverse=True)[:12]

    rules = {
        "title_must_have": [
            "标题必须优先出现明确人群，例如 50+女人、中年女人、普通女人。",
            "标题必须有具体单品或场景，例如 半身裙、衬衫、T恤、裤子、绿色、夏天。",
            "标题必须给出痛点，例如 显老、显黑、廉价、配错、少穿、别选。",
            "标题最好有数字方法，例如 3个问题、4种改法、4套搭配。",
            "标题必须承诺结果，例如 显贵、提气色、利落、得体、清爽。",
        ],
        "body_must_have": [
            "开头 80 字内说清人群、单品、痛点，不写空泛感慨。",
            "正文按“错在哪里-为什么错-换成什么”展开，每段都要能照着做。",
            "至少 3-4 个清晰小标题，适合手机快速扫读。",
            "结尾必须整理收藏清单，提高收藏/在看概率。",
            "避免只写审美判断，要落到颜色、版型、长度、鞋包、配饰这些具体细节。",
        ],
        "cover_rules": [
            "封面文字最多两行，优先突出人群和痛点。",
            "穿搭图优先真实、干净、年龄感接近 45-60 岁，不要过度网红脸。",
            "封面要能看清单品，不要只放氛围图。",
            "正文配图要承担教学作用：默认准备 7-8 张图，包含前后对比、4 张细节图、搭配公式和收藏清单。",
            "每张图只讲一个穿搭动作，例如裙长、花色、腰线、鞋子，不要一张图塞太多信息。",
            "AI 图里不要直接生成中文文字，中文标题、箭头和标签放到排版阶段人工添加。",
            "AI 生成图需要人工复核真实感，中文标题优先本地后期添加。",
        ],
        "avoid": [
            "不要用“逆龄”“像少女”“老年人”这类容易冒犯或夸张的表达。",
            "不要写只有情绪没有方法的标题。",
            "不要用没有版权确认的素材直接发公众号。",
            "不要让 AI 自动发布，发布前必须保留人工预览门禁。",
        ],
    }

    if weak_missing_counter:
        missing = weak_missing_counter.most_common(3)
        rules["current_weakness"] = [f"低表现文章最常缺：{name}（{count}次）" for name, count in missing]
    else:
        rules["current_weakness"] = ["当前样本不足，先继续积累发布后数据。"]

    if top_type_counter:
        rules["current_winning_patterns"] = [
            f"{name}：高表现样本中出现 {count} 次" for name, count in top_type_counter.most_common()
        ]
    else:
        rules["current_winning_patterns"] = ["暂无足够高表现样本。"]

    rules["preferred_words"] = {
        key: [word for word, _ in counter.most_common(8)]
        for key, counter in top_words.items()
    }

    rules["competitor_signals"] = [
        f"{name}：竞品标题库出现 {count} 次" for name, count in competitor_type_counter.most_common(6)
    ]

    experiments = []
    if top_type_counter:
        experiments.append(f"下一篇优先复刻：{top_type_counter.most_common(1)[0][0]}，但换一个单品。")
    if weak_missing_counter:
        experiments.append(f"标题实验重点补齐：{weak_missing_counter.most_common(1)[0][0]}。")
    if competitor_high:
        experiments.append(f"竞品可学习标题结构：{competitor_high[0]['title']}")
    experiments.append("发布后优先记录首日阅读、分享、收藏/在看；没有复盘数据就不更新判断权重。")

    return {
        "baseline": {
            "article_count": len(own),
            "avg_views": round(avg_views, 1),
            "median_views": round(med_views, 1),
            "top_quality_score": top[0]["quality_score"] if top else 0,
        },
        "top_articles": top,
        "weak_articles": weak,
        "rules": rules,
        "next_experiments": experiments,
    }


def compact_article(row):
    return {
        "date": row.get("date", ""),
        "title": row.get("title", ""),
        "views": row.get("views_int", 0),
        "shares": row.get("shares_int", 0),
        "collects": row.get("collects_int", 0),
        "title_score": row["title_score"]["total"],
        "title_type": row["title_type"],
        "quality_score": row["quality_score"],
        "missing": row["title_score"]["missing"],
    }


def build_prompt_profile(learning):
    rules = learning["rules"]
    lines = [
        "# AI 写作质量提示词档案",
        "",
        "后续写标题、提纲、正文、封面建议时，先读取本文件。",
        "",
        "## 目标读者",
        "",
        "40-60 岁普通女性，想穿得体、显贵、有气色，但不想装嫩。表达要体面、自然、具体。",
        "",
        "## 标题规则",
        "",
        *[f"- {item}" for item in rules["title_must_have"]],
        "",
        "## 正文规则",
        "",
        *[f"- {item}" for item in rules["body_must_have"]],
        "",
        "## 封面/配图规则",
        "",
        *[f"- {item}" for item in rules["cover_rules"]],
        "",
        "## 当前要避免",
        "",
        *[f"- {item}" for item in rules["avoid"]],
        "",
        "## 当前高胜率方向",
        "",
        *[f"- {item}" for item in rules["current_winning_patterns"]],
        "",
        "## 当前弱点",
        "",
        *[f"- {item}" for item in rules["current_weakness"]],
        "",
    ]
    return "\n".join(lines)


def build_markdown(learning, report_date):
    lines = [
        "# 每日文章质量学习报告 V1",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 结论",
        "",
        "系统已经根据自家文章数据、发表记录和竞品标题库更新了质量规则。它不会凭空“变聪明”，而是每天根据真实表现修正标题、正文、封面和下次实验方向。",
        "",
        "## 数据基线",
        "",
        f"- 自家文章样本：{learning['baseline']['article_count']} 篇",
        f"- 平均阅读：{learning['baseline']['avg_views']}",
        f"- 中位阅读：{learning['baseline']['median_views']}",
        "",
        "## 高表现样本",
        "",
        "| 标题 | 阅读 | 分享 | 收藏/在看 | 标题分 | 类型 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in learning["top_articles"][:6]:
        lines.append(
            f"| {row['title'].replace('|', ' ')} | {row['views_int']} | {row['shares_int']} | {row['collects_int']} | {row['title_score']['total']}/10 | {row['title_type']} |"
        )

    lines.extend([
        "",
        "## 低表现样本",
        "",
        "| 标题 | 阅读 | 标题分 | 缺口 |",
        "|---|---:|---:|---|",
    ])
    for row in learning["weak_articles"][:6]:
        missing = "、".join(row["title_score"]["missing"]) or "暂无"
        lines.append(f"| {row['title'].replace('|', ' ')} | {row['views_int']} | {row['title_score']['total']}/10 | {missing} |")

    lines.extend([
        "",
        "## 今日更新后的规则",
        "",
        "### 标题",
        "",
        *[f"- {item}" for item in learning["rules"]["title_must_have"]],
        "",
        "### 正文",
        "",
        *[f"- {item}" for item in learning["rules"]["body_must_have"]],
        "",
        "### 封面",
        "",
        *[f"- {item}" for item in learning["rules"]["cover_rules"]],
        "",
        "## 下一轮实验",
        "",
        *[f"- {item}" for item in learning["next_experiments"]],
        "",
    ])
    return "\n".join(lines)


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    own = analyze_articles(merge_own_articles())
    competitors = analyze_competitors()
    learned = learn_rules(own, competitors)

    report_date = datetime.now().strftime("%Y-%m-%d")
    memory = {
        "version": "daily_quality_learning_v1",
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "baseline": learned["baseline"],
        "rules": learned["rules"],
        "next_experiments": learned["next_experiments"],
        "top_articles": [compact_article(row) for row in learned["top_articles"][:8]],
        "weak_articles": [compact_article(row) for row in learned["weak_articles"][:8]],
        "source_files": [
            str(DATA_DIR / "my_articles.csv"),
            str(DATA_DIR / "wechat_publish_records.csv"),
            str(DATA_DIR / "competitor_articles.csv"),
        ],
    }

    memory_path = DATA_DIR / "quality_learning_memory.json"
    prompt_path = DATA_DIR / "ai_writing_quality_profile.md"
    report_path = REPORTS_DIR / f"{report_date}_daily_quality_learning_v1.md"

    write_json(memory_path, memory)
    prompt_path.write_text(build_prompt_profile(learned), encoding="utf-8")
    report_path.write_text(build_markdown(learned, report_date), encoding="utf-8")

    print(f"quality memory: {memory_path}")
    print(f"prompt profile: {prompt_path}")
    print(f"daily report: {report_path}")


if __name__ == "__main__":
    main()
