import argparse
import csv
import html
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

from settings import DATA_DIR


RAW_PATH = DATA_DIR / "competitor_discovery_raw.csv"
QUERY_PLAN_PATH = DATA_DIR / "competitor_query_plan.csv"

RAW_FIELDS = [
    "captured_at",
    "query",
    "query_type",
    "source",
    "rank",
    "account_guess",
    "title",
    "url",
    "publish_time",
    "snippet",
    "status",
    "error",
]

QUERY_FIELDS = ["query", "query_type", "priority", "source_hint"]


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


def strip_tags(value):
    value = re.sub(r"<script.*?</script>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<style.*?</style>", " ", value, flags=re.S | re.I)
    value = re.sub(r"<.*?>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def clean_url(url):
    url = html.unescape(url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    parsed = urlparse(url)
    safe_query = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() in {"token", "pass_ticket"}:
            continue
        safe_query.append((key, value))
    url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(safe_query), parsed.fragment))
    return url


def build_queries(max_accounts=10, max_keywords=20):
    accounts = [r for r in read_csv(DATA_DIR / "competitor_accounts.csv") if r.get("status") != "停用"]
    keywords = [r for r in read_csv(DATA_DIR / "search_keywords.csv") if r.get("status") == "启用"]
    rows = []

    for row in accounts[:max_accounts]:
        account = row["account_name"]
        rows.append({
            "query": f'"{account}" 公众号 穿搭',
            "query_type": "account",
            "priority": row.get("priority", ""),
            "source_hint": account,
        })

    for row in keywords[:max_keywords]:
        keyword = row["keyword"]
        rows.append({
            "query": f"{keyword} 微信公众号",
            "query_type": "keyword",
            "priority": row.get("priority", ""),
            "source_hint": keyword,
        })
    return rows


def fetch_url(url, timeout=15):
    req = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def search_sogou_weixin(query, max_results=5):
    url = "https://weixin.sogou.com/weixin?type=2&query=" + quote(query)
    page = fetch_url(url)
    results = []
    blocks = re.findall(r'<div class="txt-box">(.*?)</div>\s*</li>', page, flags=re.S)
    if not blocks:
        blocks = re.findall(r"<li.*?>(.*?)</li>", page, flags=re.S)
    for block in blocks:
        link_match = re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, flags=re.S)
        if not link_match:
            continue
        raw_url, raw_title = link_match.groups()
        title = strip_tags(raw_title)
        if not title:
            continue
        account_match = re.search(r'<a[^>]*account_name[^>]*>(.*?)</a>', block, flags=re.S)
        if not account_match:
            account_match = re.search(r'<span[^>]*class="s-p"[^>]*>(.*?)</span>', block, flags=re.S)
        time_match = re.search(r'timeConvert\((\d+)\)', block)
        publish_time = ""
        if time_match:
            publish_time = datetime.fromtimestamp(int(time_match.group(1))).strftime("%Y-%m-%d")
        results.append({
            "account_guess": strip_tags(account_match.group(1)) if account_match else "",
            "title": title,
            "url": clean_url(raw_url),
            "publish_time": publish_time,
            "snippet": strip_tags(block)[:300],
        })
        if len(results) >= max_results:
            break
    return results


def search_bing(query, max_results=5):
    url = "https://www.bing.com/search?q=" + quote("site:mp.weixin.qq.com/s " + query)
    page = fetch_url(url)
    results = []
    blocks = re.findall(r'<li class="b_algo".*?</li>', page, flags=re.S)
    for block in blocks:
        link_match = re.search(r'<h2>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?</h2>', block, flags=re.S)
        if not link_match:
            continue
        raw_url, raw_title = link_match.groups()
        parsed = urlparse(html.unescape(raw_url))
        if "mp.weixin.qq.com" not in parsed.netloc:
            continue
        snippet_match = re.search(r'<p>(.*?)</p>', block, flags=re.S)
        results.append({
            "account_guess": "",
            "title": strip_tags(raw_title),
            "url": clean_url(raw_url),
            "publish_time": "",
            "snippet": strip_tags(snippet_match.group(1))[:300] if snippet_match else "",
        })
        if len(results) >= max_results:
            break
    return results


def collect(max_queries, max_results, sleep_seconds):
    queries = build_queries()
    write_csv(QUERY_PLAN_PATH, queries, QUERY_FIELDS)
    rows = []
    captured_at = datetime.now().isoformat(timespec="seconds")

    for query_row in queries[:max_queries]:
        query = query_row["query"]
        query_type = query_row["query_type"]
        source_rows = []
        errors = []
        for source, fn in [("sogou_weixin", search_sogou_weixin), ("bing", search_bing)]:
            try:
                source_rows = fn(query, max_results=max_results)
                if source_rows:
                    for idx, item in enumerate(source_rows, start=1):
                        rows.append({
                            "captured_at": captured_at,
                            "query": query,
                            "query_type": query_type,
                            "source": source,
                            "rank": idx,
                            "account_guess": item.get("account_guess", ""),
                            "title": item.get("title", ""),
                            "url": item.get("url", ""),
                            "publish_time": item.get("publish_time", ""),
                            "snippet": item.get("snippet", ""),
                            "status": "ok",
                            "error": "",
                        })
                    break
            except Exception as exc:
                errors.append(f"{source}: {exc}")
        if not source_rows:
            rows.append({
                "captured_at": captured_at,
                "query": query,
                "query_type": query_type,
                "source": "sogou_weixin,bing",
                "rank": "",
                "account_guess": "",
                "title": "",
                "url": "",
                "publish_time": "",
                "snippet": "",
                "status": "failed",
                "error": " | ".join(errors)[:500],
            })
        if sleep_seconds:
            time.sleep(sleep_seconds)

    write_csv(RAW_PATH, rows, RAW_FIELDS)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-queries", type=int, default=8)
    parser.add_argument("--max-results", type=int, default=5)
    parser.add_argument("--sleep", type=float, default=1.0)
    args = parser.parse_args()

    rows = collect(args.max_queries, args.max_results, args.sleep)
    ok = sum(1 for row in rows if row.get("status") == "ok")
    failed = sum(1 for row in rows if row.get("status") == "failed")
    print(f"竞品发现采集完成：ok={ok} failed={failed}")
    print(f"原始结果：{RAW_PATH}")
    print(f"查询计划：{QUERY_PLAN_PATH}")


if __name__ == "__main__":
    main()
