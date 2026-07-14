import csv
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from settings import DATA_DIR, REPORTS_DIR
from strategy_agent import load_json, score_title


RAW_PATH = DATA_DIR / "competitor_discovery_raw.csv"
ARTICLES_PATH = DATA_DIR / "competitor_articles.csv"
REPORT_PATH = REPORTS_DIR / "competitor_discovery_report.md"

ARTICLE_FIELDS = [
    "date",
    "account",
    "title",
    "source_url",
    "observed_strength",
    "observed_weakness",
    "notes",
    "source_keyword",
    "title_type",
    "title_score",
    "captured_at",
]


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def clean_url(url):
    url = (url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    safe_query = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() in {"token", "pass_ticket", "access_token"}:
            continue
        safe_query.append((key, value))
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(safe_query), parsed.fragment))


def normalize_account(value, fallback_query=""):
    value = (value or "").strip()
    fallback_query = (fallback_query or "").strip()
    for candidate in (value, fallback_query):
        if candidate.startswith('"') and '"' in candidate[1:]:
            return candidate.split('"', 2)[1].strip()
    if "公众号" in value:
        return value.split("公众号", 1)[0].strip().strip('"')
    return value


def article_key(account, title, source_url):
    account = (account or "").strip()
    title = (title or "").strip()
    if account and title:
        return f"title:{account}|{title}"
    return source_url or f"seed:{account}|{title}"


def classify_title(title, title_score):
    if title_score.get("model") == "story":
        return "审美反差故事型"
    if any(word in title for word in ["显老", "显黑", "廉价", "最怕", "别", "少穿", "避开"]):
        return "避雷改造型"
    if any(word in title for word in ["颜色", "配色", "气色", "显白"]):
        return "配色显气色型"
    if any(word in title for word in ["裙", "衬衫", "T恤", "裤", "鞋"]):
        return "单品方法型"
    if any(word in title for word in ["妈妈", "普通女人", "中年女人", "50+"]):
        return "身份认同型"
    return "泛穿搭型"


def strength_and_weakness(title_score):
    hits = title_score["hits"]
    strengths = []
    if hits.get("audience"):
        strengths.append("人群明确")
    if hits.get("item_scene"):
        strengths.append("单品/场景明确")
    if hits.get("pain"):
        strengths.append("痛点明确")
    if hits.get("number"):
        strengths.append("数字方法明确")
    if hits.get("result"):
        strengths.append("结果利益明确")
    if hits.get("story_hook"):
        strengths.append("反差钩子明确")

    weakness = "、".join(title_score.get("missing", [])) or "暂无明显结构缺口"
    return "、".join(strengths) or "标题结构较弱", weakness


def infer_account(row):
    if row.get("account_guess"):
        return row["account_guess"]
    query = row.get("query", "")
    if query.startswith('"') and '"' in query[1:]:
        return query.split('"', 2)[1]
    return query


def analyze():
    config = load_json(Path(__file__).resolve().parent / "config.json")
    raw_rows = [row for row in read_csv(RAW_PATH) if row.get("status") == "ok" and row.get("title")]
    existing = read_csv(ARTICLES_PATH)
    by_key = {}

    for row in existing:
        source_url = clean_url(row.get("source_url", ""))
        account = normalize_account(row.get("account", ""), row.get("source_keyword", ""))
        key = article_key(account, row.get("title", ""), source_url)
        title_score_value = row.get("title_score", "")
        title_type_value = row.get("title_type", "")
        if row.get("title") and (not title_score_value or not title_type_value):
            title_score = score_title(row["title"], config)
            title_score_value = title_score["total"]
            title_type_value = classify_title(row["title"], title_score)
        existing_row = {field: row.get(field, "") for field in ARTICLE_FIELDS}
        existing_row["account"] = account
        existing_row["source_url"] = source_url
        existing_row["title_score"] = title_score_value
        existing_row["title_type"] = title_type_value
        by_key[key] = existing_row

    for row in raw_rows:
        title = row["title"]
        title_score = score_title(title, config)
        title_type = classify_title(title, title_score)
        strength, weakness = strength_and_weakness(title_score)
        source_url = clean_url(row.get("url", ""))
        account = infer_account(row)
        key = article_key(account, title, source_url)
        by_key[key] = {
            "date": row.get("publish_time") or datetime.now().strftime("%Y-%m-%d"),
            "account": account,
            "title": title,
            "source_url": source_url,
            "observed_strength": strength,
            "observed_weakness": weakness,
            "notes": f"来源={row.get('source', '')}; query={row.get('query', '')}",
            "source_keyword": row.get("query", ""),
            "title_type": title_type,
            "title_score": title_score["total"],
            "captured_at": row.get("captured_at", ""),
        }

    rows = list(by_key.values())
    rows.sort(key=lambda r: (int(r.get("title_score") or 0), r.get("date", "")), reverse=True)
    write_csv(ARTICLES_PATH, rows, ARTICLE_FIELDS)
    write_report(rows, raw_rows)
    return rows


def write_report(rows, raw_rows):
    REPORTS_DIR.mkdir(exist_ok=True)
    type_counter = Counter(row.get("title_type", "") for row in rows if row.get("title_type"))
    top_rows = sorted(rows, key=lambda r: int(r.get("title_score") or 0), reverse=True)[:10]

    lines = [
        "# 竞品发现报告 V1",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"原始采集有效标题：{len(raw_rows)}",
        f"竞品文章库总量：{len(rows)}",
        "",
        "## 标题类型分布",
    ]
    for title_type, count in type_counter.most_common():
        lines.append(f"- {title_type}: {count}")

    lines.extend(["", "## 高分标题样本"])
    for idx, row in enumerate(top_rows, start=1):
        lines.append(f"{idx}. 《{row.get('title', '')}》")
        lines.append(f"   - 账号/来源：{row.get('account', '')}")
        lines.append(f"   - 类型：{row.get('title_type', '')}")
        lines.append(f"   - 标题分：{row.get('title_score', '')}/10")
        lines.append(f"   - 可学习点：{row.get('observed_strength', '')}")
        lines.append(f"   - 不足：{row.get('observed_weakness', '')}")

    lines.extend([
        "",
        "## 使用建议",
        "",
        "- 先学习标题结构，不追求竞品真实阅读量。",
        "- 优先复刻与你账号已验证高表现模型接近的标题。",
        "- 下一步可以把 DeepSeek 打开，用于总结竞品选题趋势，但不要让它替代真实后台数据。",
    ])
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main():
    rows = analyze()
    print(f"竞品分析完成：{len(rows)} 条")
    print(f"竞品文章库：{ARTICLES_PATH}")
    print(f"竞品报告：{REPORT_PATH}")


if __name__ == "__main__":
    main()
