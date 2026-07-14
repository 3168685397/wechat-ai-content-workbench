import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"


def load_json(path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_markdown(path, text):
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")


def contains_any(text, words):
    return [w for w in words if w and w in text]


def has_number_method(text):
    return bool(re.search(r"(\d+|一|二|三|四|五|六|七|八|九|十|两)\s*(个|种|套|条|点|款|组|法|招|件)", text))


def score_title(title, config):
    kws = config["keywords"]
    audience_hits = contains_any(title, kws["audience"])
    item_hits = contains_any(title, kws["item_scene"])
    pain_hits = contains_any(title, kws["pain"])
    result_hits = contains_any(title, kws["result"])
    story_hits = contains_any(title, kws.get("story_hook", []))
    aesthetic_hits = contains_any(title, kws.get("aesthetic", []))
    character_hits = contains_any(title, kws.get("character_case", []))
    number_hit = has_number_method(title)
    cognition_hit = bool(story_hits or re.search(r"(不是|别再|原来|真正|最值得学|根本|从来不是)", title))
    story_result_hit = bool(result_hits or "值得学" in title or "气质" in title)

    method_scores = {
        "人群明确": 2 if audience_hits else 0,
        "单品/场景明确": 2 if item_hits else 0,
        "痛点明确": 2 if pain_hits else 0,
        "数字方法明确": 2 if number_hit else 0,
        "结果利益明确": 2 if result_hits else 0,
    }
    story_scores = {
        "反差钩子明确": 2 if story_hits else 0,
        "审美主题明确": 2 if aesthetic_hits else 0,
        "人物/文化符号明确": 2 if character_hits else 0,
        "认知刷新明确": 2 if cognition_hit else 0,
        "结果利益明确": 2 if story_result_hit else 0,
    }

    method_total = sum(method_scores.values())
    story_total = sum(story_scores.values())
    if story_total > method_total:
        scores = story_scores
        total = story_total
        model = "story"
    else:
        scores = method_scores
        total = method_total
        model = "method"

    threshold = config.get("title_score_threshold", 8)
    decision = "可写" if total >= threshold else ("需优化" if total >= 6 else "淘汰")
    missing = [k for k, v in scores.items() if v == 0]
    hits = {
        "audience": audience_hits,
        "item_scene": item_hits,
        "pain": pain_hits,
        "result": result_hits,
        "number": number_hit,
        "story_hook": story_hits,
        "aesthetic": aesthetic_hits,
        "character_case": character_hits,
    }
    return {"scores": scores, "total": total, "decision": decision, "missing": missing, "hits": hits, "model": model}


def title_model_label(title_score):
    labels = {
        "method": "单品方法型",
        "story": "审美反差故事型",
    }
    return labels.get(title_score.get("model"), "未分类")


def classify_title_type(title, title_score):
    if title_score.get("model") == "story":
        return "审美反差故事型"
    if any(word in title for word in ["显老", "显黑", "廉价", "最怕", "别", "少穿", "避开", "配错"]):
        return "避雷改造型"
    if any(word in title for word in ["颜色", "配色", "气色", "显白", "绿色"]):
        return "配色显气色型"
    if any(word in title for word in ["裙", "衬衫", "T恤", "裤", "鞋"]):
        return "单品方法型"
    if any(word in title for word in ["妈妈", "普通女人", "中年女人", "50+", "80后"]):
        return "身份认同型"
    return "泛穿搭型"


def to_int(value):
    if value is None or str(value).strip() == "":
        return 0
    return int(str(value).replace(",", "").replace("%", "").strip() or 0)


def to_float_percent(value):
    if value is None or str(value).strip() == "":
        return 0.0
    text = str(value).replace("%", "").strip()
    try:
        return float(text)
    except ValueError:
        return 0.0


def safe_rate(numerator, denominator):
    return numerator / denominator if denominator else 0


def md_escape(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def load_backend_summary():
    path = DATA_DIR / "latest_backend_capture_summary.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def parse_data_period(summary_text):
    period = re.search(r"数据区间：(.+)", summary_text)
    total = re.search(r"近30天阅读总人数：([\d,]+)", summary_text)
    return {
        "period": period.group(1).strip() if period else "未识别",
        "total_reads": to_int(total.group(1)) if total else 0,
    }


def aggregate_own_articles(my_rows, backend_rows):
    backend_by_title = {}
    for row in backend_rows:
        title = row.get("title", "").strip()
        if not title:
            continue
        read_people = to_int(row.get("read_people_30d"))
        current = backend_by_title.get(title, {})
        if read_people >= to_int(current.get("read_people_30d")):
            backend_by_title[title] = row

    grouped = {}
    for row in my_rows:
        title = row.get("title", "").strip()
        if not title:
            continue
        backend = backend_by_title.get(title, {})
        views = to_int(row.get("views"))
        backend_views = to_int(backend.get("read_people_30d"))
        effective_views = max(views, backend_views)
        normalized = {
            **row,
            "date": row.get("date") or backend.get("publish_date", ""),
            "title": title,
            "views_int": views,
            "backend_views_int": backend_views,
            "effective_views": effective_views,
            "backend_read_ratio": backend.get("read_ratio_30d", ""),
            "likes_int": to_int(row.get("likes")),
            "shares_int": to_int(row.get("shares")),
            "collects_int": to_int(row.get("collects")),
            "follows_int": to_int(row.get("new_follows")),
            "attempts": 1,
        }
        existing = grouped.get(title)
        if not existing or normalized["effective_views"] > existing["effective_views"]:
            if existing:
                normalized["attempts"] = existing["attempts"] + 1
            grouped[title] = normalized
        else:
            existing["attempts"] += 1

    for title, row in backend_by_title.items():
        if title in grouped:
            continue
        grouped[title] = {
            "date": row.get("publish_date", ""),
            "title": title,
            "views": row.get("read_people_30d", ""),
            "views_int": 0,
            "backend_views_int": to_int(row.get("read_people_30d")),
            "effective_views": to_int(row.get("read_people_30d")),
            "backend_read_ratio": row.get("read_ratio_30d", ""),
            "likes_int": 0,
            "shares_int": 0,
            "collects_int": 0,
            "follows_int": 0,
            "cover_type": "",
            "article_type": "后台阅读TOP",
            "notes": "来自公众号后台数据分析页",
            "attempts": 1,
        }

    return list(grouped.values())


def analyze_my_articles(rows, config):
    analyzed = []
    views = []
    for row in rows:
        title_score = score_title(row["title"], config)
        effective_views = to_int(row.get("effective_views"))
        views.append(effective_views)
        analyzed.append({
            **row,
            "effective_views": effective_views,
            "share_rate": safe_rate(row["shares_int"], effective_views),
            "collect_rate": safe_rate(row["collects_int"], effective_views),
            "title_score": title_score,
            "title_type": classify_title_type(row["title"], title_score),
        })

    avg_views = sum(views) / len(views) if views else 0
    top = sorted(analyzed, key=lambda x: x["effective_views"], reverse=True)[:5]
    weak = sorted(
        [r for r in analyzed if r["effective_views"] < avg_views or r["title_score"]["total"] < config.get("title_score_threshold", 8)],
        key=lambda x: (x["title_score"]["total"], x["effective_views"]),
    )[:5]
    return analyzed, avg_views, top, weak


def analyze_competitors(rows, config):
    analyzed = []
    term_counter = Counter()
    type_counter = Counter()
    account_counter = Counter()
    for row in rows:
        title = row.get("title", "")
        if not title:
            continue
        score = score_title(title, config)
        title_type = row.get("title_type") or classify_title_type(title, score)
        analyzed.append({**row, "title_score_detail": score, "title_type": title_type, "title_score_int": score["total"]})
        account_counter[row.get("account", "未知账号")] += 1
        type_counter[title_type] += 1
        for group in ["audience", "item_scene", "pain", "result"]:
            for hit in score["hits"].get(group, []):
                term_counter[hit] += 1
    top_titles = sorted(analyzed, key=lambda x: x["title_score_int"], reverse=True)[:8]
    return analyzed, top_titles, term_counter, account_counter, type_counter


def find_proven_models(my_top):
    models = Counter()
    for row in my_top:
        models[row["title_type"]] += 1
    if not models:
        return ["单品方法型"]
    return [name for name, _ in models.most_common()]


def diagnose_gaps(my_analyzed, competitor_analyzed, avg_views, config):
    gaps = []
    threshold = config.get("title_score_threshold", 8)
    low_title_count = sum(1 for r in my_analyzed if r["title_score"]["total"] < threshold)
    if low_title_count:
        gaps.append(f"你的历史文章中有 {low_title_count} 篇标题低于 {threshold} 分，说明标题命中率还不稳定。")

    high_view_low_collect = [
        r for r in my_analyzed
        if r["effective_views"] >= avg_views and r["collect_rate"] < config.get("low_collect_rate", 0.002)
    ]
    if high_view_low_collect:
        gaps.append("存在“阅读不低但收藏偏弱”的文章，说明标题能拉人进来，但正文的清单感、对比感和保存价值还要加强。")

    competitor_avg_score = (
        sum(r["title_score_int"] for r in competitor_analyzed) / len(competitor_analyzed)
        if competitor_analyzed else 0
    )
    my_avg_score = (
        sum(r["title_score"]["total"] for r in my_analyzed) / len(my_analyzed)
        if my_analyzed else 0
    )
    if competitor_avg_score > my_avg_score:
        gaps.append(f"竞品标题库平均分 {competitor_avg_score:.1f}，你的历史标题平均分 {my_avg_score:.1f}，需要把“人群+单品+痛点+数字+结果”变成固定动作。")

    if not gaps:
        gaps.append("当前没有明显结构性短板，下一步重点是扩大样本并持续复盘。")
    return gaps


def candidate_pool():
    return [
        {
            "topic": "50+女人穿半身裙显贵搭配",
            "title": "50+女人穿半身裙，最怕这3个显老细节，换成这4种更显贵",
            "pattern": "50+女人 + 半身裙 + 显老细节 + 4种改法 + 显贵",
            "reader_insight": "50+女性不是不敢穿裙子，而是怕花色、长度、鞋子一错就显拖沓或显老。",
            "why_executable": "可拆成裙长、花色、腰线、鞋子四个方法点，适合做清单型精品文。",
            "cover_main": "50+穿裙子",
            "cover_sub": "别踩这3个显老坑",
            "visual": "真人半身或全身裙装对比图，背景干净，裙长、鞋子和腰线要看得清。",
        },
        {
            "topic": "50+女人夏天穿绿色提气色",
            "title": "50+女人夏天穿绿色，别选这3种显黑款，换成这4种更提气色",
            "pattern": "50+女人 + 绿色 + 显黑款 + 4种替代 + 提气色",
            "reader_insight": "绿色有季节感，但中年女性最担心显黑、显土、显廉价。",
            "why_executable": "可做颜色避雷和替代色卡，封面也容易做出差异。",
            "cover_main": "绿色别乱穿",
            "cover_sub": "这4种更提气色",
            "visual": "清爽绿色单品色卡加真人穿搭图，避免荧光绿和暗沉背景。",
        },
        {
            "topic": "中年女人穿T恤避开廉价感",
            "title": "中年女人穿T恤，最怕这3种廉价感，换成这4套更清爽",
            "pattern": "中年女人 + T恤 + 廉价感 + 4套搭法 + 清爽",
            "reader_insight": "T恤是高频单品，但普通人最容易穿成家居感、松垮感。",
            "why_executable": "竞品已有强信号，可用版型、领口、面料、下装四个维度改造。",
            "cover_main": "T恤不廉价",
            "cover_sub": "4套清爽搭法",
            "visual": "白T、条纹T或纯色T搭配半身裙/直筒裤，画面要日常可信。",
        },
        {
            "topic": "50+女人穿衬衫更提气质",
            "title": "50+女人穿衬衫，别只会配裤子，换成这4种搭法更提气质",
            "pattern": "50+女人 + 衬衫 + 配法局限 + 4种搭法 + 提气质",
            "reader_insight": "你的白衬衫数据已经验证，衬衫是当前最强可复用单品。",
            "why_executable": "可延续爆文资产，但要换角度，避免重复同一篇。",
            "cover_main": "衬衫更提气质",
            "cover_sub": "别只会配裤子",
            "visual": "白衬衫、浅蓝衬衫或短袖衬衫，突出领口、袖口、下装搭配。",
        },
        {
            "topic": "穿着得体的女人少穿显老裤子",
            "title": "真正穿着得体的女人，夏天少穿这3种裤子，换成这4种更利落",
            "pattern": "穿着得体的女人 + 夏天裤子 + 少穿3种 + 4种替代 + 利落",
            "reader_insight": "“得体”比“年轻”更适合你的读者，容易获得心理认同。",
            "why_executable": "竞品裤子标题有信号，可做裤型避雷和替代清单。",
            "cover_main": "裤子穿得体",
            "cover_sub": "少穿这3种",
            "visual": "直筒裤、阔腿裤、九分裤对比，重点展示裤长和鞋子衔接。",
        },
        {
            "topic": "港剧气质穿搭故事型",
            "title": "港剧骗了我们30年，50+女人的气质不是靠长相，而是这4个细节",
            "pattern": "港剧文化符号 + 认知反差 + 50+女人 + 4个细节 + 气质",
            "reader_insight": "你的账号已验证“港剧/气质/长相反差”能带来高阅读和高分享。",
            "why_executable": "适合作为第二增长模型，但正文必须落回具体细节，避免空泛怀旧。",
            "cover_main": "气质不是长相",
            "cover_sub": "而是这4个细节",
            "visual": "复古港风感但不过度浓艳，重点是发型、耳饰、衬衫、姿态。",
        },
    ]


def candidate_strategy_score(candidate, config, my_top, competitor_analyzed, type_counter):
    title_score = score_title(candidate["title"], config)
    candidate_type = classify_title_type(candidate["title"], title_score)
    candidate_hits = title_score["hits"]

    top_titles = " ".join(row["title"] for row in my_top)
    own_overlap = 0
    for group in ["audience", "item_scene", "pain", "result"]:
        own_overlap += sum(1 for hit in candidate_hits.get(group, []) if hit in top_titles)
    own_data_score = min(40, 18 + own_overlap * 5)
    if candidate_type in find_proven_models(my_top):
        own_data_score = min(40, own_data_score + 10)
    if "白衬衫" in candidate["title"] or "衬衫" in candidate["title"]:
        own_data_score = min(40, own_data_score + 6)
    if "港剧" in candidate["title"]:
        own_data_score = min(40, own_data_score + 8)

    audience_score = 20 if candidate_hits["audience"] else 12
    if "装嫩" in candidate["title"]:
        audience_score -= 4

    competitor_score = min(20, type_counter.get(candidate_type, 0) * 4)
    competitor_titles = " ".join(row.get("title", "") for row in competitor_analyzed)
    for group in ["item_scene", "pain", "result"]:
        if any(hit in competitor_titles for hit in candidate_hits.get(group, [])):
            competitor_score = min(20, competitor_score + 3)

    hook_score = min(10, title_score["total"])
    executable_score = 10 if candidate_hits["item_scene"] and (candidate_hits["pain"] or title_score["model"] == "story") and candidate_hits["number"] else 7
    total = own_data_score + audience_score + competitor_score + hook_score + executable_score

    return {
        **candidate,
        "title_score": title_score,
        "title_type": candidate_type,
        "strategy_score": total,
        "score_parts": {
            "自家数据验证": own_data_score,
            "读者匹配": audience_score,
            "竞品信号": competitor_score,
            "标题钩子": hook_score,
            "可执行度": executable_score,
        },
    }


def recommend_topics(config, my_top, competitor_analyzed, type_counter):
    scored = [candidate_strategy_score(c, config, my_top, competitor_analyzed, type_counter) for c in candidate_pool()]
    scored.sort(key=lambda item: (item["strategy_score"], item["title_score"]["total"]), reverse=True)
    return scored


def build_outline(candidate):
    topic = candidate["topic"]
    if "半身裙" in topic:
        return [
            "开头：先安抚读者，50+女人不是不能穿裙子，而是容易输在细节。",
            "问题1：裙长卡在小腿最粗处，容易显矮显拖沓。",
            "问题2：花色太碎或太艳，容易显乱、显廉价。",
            "问题3：腰线模糊，上下比例被压低。",
            "问题4：鞋子太厚重或太幼态，破坏整体气质。",
            "改法：过膝不过踝、低饱和花色、上短下长、浅口鞋/低跟鞋。",
            "结尾：总结成4条收藏清单，引导读者保存。"
        ]
    if "绿色" in topic:
        return [
            "开头：绿色适合夏天，但不是所有绿色都显白。",
            "避雷1：荧光绿显黑；替代为豆绿色或灰绿色。",
            "避雷2：暗沉墨绿显老；替代为低饱和橄榄绿。",
            "避雷3：大面积亮绿显廉价；替代为小面积点缀。",
            "搭配公式：绿色上衣+白裤、绿色半裙+米色衬衫、绿色丝巾+基础款。",
            "结尾：强调不追流行，选对色调才显气色。"
        ]
    if "T恤" in topic:
        return [
            "开头：T恤人人都有，但中年女人穿得普通，通常不是身材问题。",
            "问题1：领口太松，显邋遢；改成小圆领/V领/合身领口。",
            "问题2：面料太软塌，显廉价；改成有骨感的棉或混纺。",
            "问题3：下装太随便，像家居服；改成半身裙、直筒裤或九分裤。",
            "问题4：没有配饰焦点；加手表、耳饰或丝巾。",
            "结尾：给出4套可照抄搭配。"
        ]
    if "港剧" in topic:
        return [
            "开头：用港剧审美做反差，不是长得像明星才有气质。",
            "细节1：头发干净有轮廓，比复杂造型更重要。",
            "细节2：衬衫、针织、半裙这些基础款要有质感。",
            "细节3：耳饰、手表、丝巾只保留一个重点。",
            "细节4：站姿和眼神要舒展，不刻意装嫩。",
            "结尾：把港剧审美落成普通人可做的4个动作。"
        ]
    return [
        "开头：点明目标读者和常见穿搭困扰。",
        "痛点1：讲一个最常见错误，并说明为什么显老或显廉价。",
        "痛点2：讲第二个错误，配一个普通人能理解的场景。",
        "痛点3：讲第三个错误，给出替代方向。",
        "方法1-4：每个方法都要有具体单品、颜色或搭配公式。",
        "结尾：整理成收藏清单，引导读者保存和关注。"
    ]


def build_review_fields():
    return [
        "发布时间",
        "标题",
        "标题类型",
        "首日阅读",
        "7日阅读",
        "点赞",
        "分享",
        "收藏/在看",
        "新增关注",
        "推荐流占比",
        "标题判断：人群/单品/痛点/数字/结果是否齐全",
        "正文判断：是否有清单、对比、可照做方法",
        "下次动作：复刻/改标题/改正文结构/暂停该方向",
    ]


def render_task_card(config, best, runner_up, data_period):
    title_score = best["title_score"]
    outline = build_outline(best)
    lines = [
        "# 本周内容任务卡 V2",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"适用账号：{config['account_name']}",
        f"数据区间：{data_period.get('period', '未识别')}",
        "",
        "## 主线提醒",
        "",
        "本任务卡的顺序是：先看后台数据，再看竞品标题，再确定本周写什么，最后才进入 AI 辅助写作。",
        "",
        "## 本周只做这一篇",
        "",
        f"- 主题：{best['topic']}",
        f"- 推荐标题：{best['title']}",
        f"- 标题类型：{best['title_type']}",
        f"- 标题评分：{title_score['total']}/10",
        f"- 策略总分：{best['strategy_score']}/100",
        f"- 标题公式：{best['pattern']}",
        f"- 读者洞察：{best['reader_insight']}",
        "",
        "## 为什么先写它",
        "",
        f"- 自家数据验证：{best['score_parts']['自家数据验证']}/40",
        f"- 读者匹配：{best['score_parts']['读者匹配']}/20",
        f"- 竞品信号：{best['score_parts']['竞品信号']}/20",
        f"- 标题钩子：{best['score_parts']['标题钩子']}/10",
        f"- 可执行度：{best['score_parts']['可执行度']}/10",
        f"- 执行理由：{best['why_executable']}",
        "",
        "## 备用标题",
        "",
    ]
    for idx, item in enumerate(runner_up[:4], start=1):
        lines.append(f"{idx}. {item['title']}（策略分 {item['strategy_score']}/100，标题分 {item['title_score']['total']}/10）")

    lines.extend([
        "",
        "## 正文结构",
        "",
    ])
    for idx, item in enumerate(outline, start=1):
        lines.append(f"{idx}. {item}")

    lines.extend([
        "",
        "## 封面建议",
        "",
        f"- 主文案：{best['cover_main']}",
        f"- 副文案：{best['cover_sub']}",
        f"- 画面：{best['visual']}",
        "- 风格：真实、干净、清爽，避免过度网红感、滤镜感和装嫩感。",
        "- 字数：封面文字最多两行，每行尽量不超过8个字。",
        "",
        "## 写作检查",
        "",
        "- 开头前 80 字必须出现目标人群、具体单品和痛点。",
        "- 正文至少有 4 个可照着做的方法，不写空泛审美判断。",
        "- 每个方法都要回答：错在哪里、为什么错、怎么换。",
        "- 结尾必须整理成收藏清单，增强收藏/在看。",
        "- 不使用“逆龄”“年轻20岁”这类夸张表达。",
        "",
        "## 发布后复盘字段",
        "",
    ])
    for field in build_review_fields():
        lines.append(f"- {field}")
    lines.extend([
        "",
        "## 复盘判断规则",
        "",
        "- 如果首日阅读明显高于账号均值：下周复刻同一标题结构，换一个单品。",
        "- 如果阅读高但收藏低：正文需要增加清单、对比图和具体搭配公式。",
        "- 如果阅读低但标题分高：优先检查封面和发布时间。",
        "- 如果阅读低且标题分低：该选题暂缓，不进入自动写作。",
        "",
    ])
    return "\n".join(lines)


def render_report(config, data_period, my_analyzed, avg_views, top, weak, competitor_top, type_counter, gaps, recommendations, task_card_path):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    best = recommendations[0]
    lines = [
        "# 周策略报告 V2",
        "",
        f"生成时间：{now}",
        f"账号：{config['account_name']}",
        f"定位：{config['niche']}",
        f"运营策略：{config.get('strategy', '周更精品线')}",
        f"后台数据区间：{data_period.get('period', '未识别')}",
        f"近30天阅读总人数：{data_period.get('total_reads', 0)}",
        "",
        "## 0. 主线",
        "",
        "本系统的主线不是自动写文，而是：后台真实数据 → 竞品公开标题库 → 周策略判断 → 本周内容任务卡 → 标题/正文/封面执行 → 发布后复盘。",
        "",
        "## 1. 本周结论",
        "",
        f"- 本周最推荐写：{best['title']}",
        f"- 推荐原因：策略总分 {best['strategy_score']}/100，标题分 {best['title_score']['total']}/10。",
        "- 当前最强自家信号仍然是“50+女人 + 具体单品 + 显老/显贵痛点 + 数字方法 + 结果利益”。",
        "- 第二增长模型是“审美反差故事型”，例如港剧、气质、长相反差，但必须落回具体穿搭细节。",
        "- 本周仍走周更精品线，不建议为了数量每天随便发。",
        "",
        "## 2. 数据入口状态",
        "",
        f"- 自家文章样本：{len(my_analyzed)} 篇",
        f"- 自家样本平均有效阅读：{avg_views:.0f}",
        f"- 竞品标题库：{sum(type_counter.values())} 条",
        f"- 本周任务卡：{task_card_path.name}",
        "",
        "## 3. 自家账号高表现样本",
        "",
        "| 标题 | 有效阅读 | 分享 | 收藏/在看 | 标题分 | 类型 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for row in top:
        lines.append(
            f"| {md_escape(row['title'])} | {row['effective_views']} | {row['shares_int']} | {row['collects_int']} | {row['title_score']['total']}/10 | {row['title_type']} |"
        )

    lines.extend([
        "",
        "## 4. 自家账号低表现/待修正样本",
        "",
        "| 标题 | 有效阅读 | 标题分 | 缺口 |",
        "|---|---:|---:|---|",
    ])
    for row in weak:
        missing = "、".join(row["title_score"]["missing"]) or "暂无明显缺口"
        lines.append(f"| {md_escape(row['title'])} | {row['effective_views']} | {row['title_score']['total']}/10 | {md_escape(missing)} |")

    lines.extend([
        "",
        "## 5. 竞品标题库信号",
        "",
        "### 标题类型分布",
        "",
    ])
    for title_type, count in type_counter.most_common():
        lines.append(f"- {title_type}: {count}")

    lines.extend([
        "",
        "### 可学习高分标题",
        "",
    ])
    for row in competitor_top[:6]:
        lines.append(f"- 《{row['title']}》")
        lines.append(f"  - 账号：{row.get('account', '未知账号')}")
        lines.append(f"  - 类型：{row.get('title_type', '')}")
        lines.append(f"  - 标题分：{row['title_score_int']}/10")
        if row.get("observed_strength"):
            lines.append(f"  - 可学习点：{row['observed_strength']}")

    lines.extend([
        "",
        "## 6. 当前不足",
        "",
    ])
    for gap in gaps:
        lines.append(f"- {gap}")

    lines.extend([
        "",
        "## 7. 本周候选选题评分",
        "",
        "| 排名 | 候选标题 | 策略分 | 标题分 | 自家数据 | 读者匹配 | 竞品信号 | 可执行度 |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ])
    for idx, item in enumerate(recommendations[:6], start=1):
        parts = item["score_parts"]
        lines.append(
            f"| {idx} | {md_escape(item['title'])} | {item['strategy_score']} | {item['title_score']['total']}/10 | {parts['自家数据验证']} | {parts['读者匹配']} | {parts['竞品信号']} | {parts['可执行度']} |"
        )

    lines.extend([
        "",
        "## 8. 本周执行任务卡摘要",
        "",
        f"- 主题：{best['topic']}",
        f"- 主标题：{best['title']}",
        f"- 封面主文案：{best['cover_main']}",
        f"- 封面副文案：{best['cover_sub']}",
        f"- 正文主结构：{best['pattern']}",
        f"- 完整任务卡见：{task_card_path}",
        "",
        "## 9. 下一步动作",
        "",
        "1. 把任务卡标题填入《标题评分表》。",
        "2. 按任务卡正文结构先写提纲，不要直接生成全文。",
        "3. 提纲确认后，再接 AI 写正文初稿。",
        "4. 发布后补齐复盘字段，让下一周策略报告继续学习。",
        "",
    ])
    return "\n".join(lines)


def update_memory(memory_path, report_date, best, gaps):
    memory = load_json(memory_path) if memory_path.exists() else {"version": 2}
    memory["version"] = 2
    memory.setdefault("last_reports", [])
    record = {
        "date": report_date,
        "version": "V2",
        "recommended_topic": best["topic"],
        "recommended_title": best["title"],
        "strategy_score": best["strategy_score"],
        "title_score": best["title_score"]["total"],
        "gaps": gaps,
    }
    memory["last_reports"] = [
        item for item in memory["last_reports"]
        if not (item.get("date") == report_date and item.get("version") == "V2")
    ]
    memory["last_reports"].append(record)
    memory["last_reports"] = memory["last_reports"][-12:]
    save_json(memory_path, memory)


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    config = load_json(ROOT / "config.json")
    backend_summary = load_backend_summary()
    data_period = parse_data_period(backend_summary)

    my_rows = read_csv(DATA_DIR / "my_articles.csv")
    backend_rows = read_csv(DATA_DIR / "wechat_backend_articles.csv")
    competitor_rows = read_csv(DATA_DIR / "competitor_articles.csv")

    own_articles = aggregate_own_articles(my_rows, backend_rows)
    my_analyzed, avg_views, top, weak = analyze_my_articles(own_articles, config)
    competitor_analyzed, competitor_top, _, _, type_counter = analyze_competitors(competitor_rows, config)
    gaps = diagnose_gaps(my_analyzed, competitor_analyzed, avg_views, config)
    recommendations = recommend_topics(config, top, competitor_analyzed, type_counter)

    report_date = datetime.now().strftime("%Y-%m-%d")
    task_card_path = REPORTS_DIR / f"{report_date}_content_task_card_v2.md"
    report_path = REPORTS_DIR / f"{report_date}_weekly_strategy_v2.md"

    task_card = render_task_card(config, recommendations[0], recommendations[1:], data_period)
    write_markdown(task_card_path, task_card)

    report = render_report(
        config,
        data_period,
        my_analyzed,
        avg_views,
        top,
        weak,
        competitor_top,
        type_counter,
        gaps,
        recommendations,
        task_card_path,
    )
    write_markdown(report_path, report)
    update_memory(DATA_DIR / "learning_memory.json", report_date, recommendations[0], gaps)

    print(f"周策略报告 V2 已生成：{report_path}")
    print(f"本周内容任务卡 V2 已生成：{task_card_path}")


if __name__ == "__main__":
    main()
