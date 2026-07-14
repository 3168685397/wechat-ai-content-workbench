import csv
import hashlib
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "strategy_agent.db"
SCHEMA_PATH = ROOT / "schema.sql"
DATA_DIR = ROOT / "data"


def read_csv(path):
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def stable_article_id(*parts):
    raw = "|".join(str(part or "") for part in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def to_int(value):
    if value in (None, ""):
        return 0
    return int(str(value).replace(",", "").strip())


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    with SCHEMA_PATH.open("r", encoding="utf-8") as f:
        conn.executescript(f.read())

    for row in read_csv(DATA_DIR / "competitor_accounts.csv"):
        conn.execute(
            """
            INSERT INTO competitor_accounts (account_name, positioning, priority, status, notes)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(account_name) DO UPDATE SET
              positioning=excluded.positioning,
              priority=excluded.priority,
              status=excluded.status,
              notes=excluded.notes
            """,
            (row["account_name"], row["positioning"], row["priority"], row["status"], row["notes"]),
        )

    for row in read_csv(DATA_DIR / "search_keywords.csv"):
        conn.execute(
            """
            INSERT INTO search_keywords (keyword, category, priority, status)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(keyword) DO UPDATE SET
              category=excluded.category,
              priority=excluded.priority,
              status=excluded.status
            """,
            (row["keyword"], row["category"], row["priority"], row["status"]),
        )

    publish_rows = read_csv(DATA_DIR / "wechat_publish_records.csv")
    publish_id_by_key = {}
    for row in publish_rows:
        if row.get("status") not in {"已发表", ""}:
            continue
        date = (row.get("publish_time") or "")[:10]
        title = row.get("title", "")
        if date and title:
            publish_id_by_key[(date, title)] = row.get("appmsg_id") or stable_article_id(date, title)

    for row in read_csv(DATA_DIR / "my_articles.csv"):
        article_id = publish_id_by_key.get((row["date"], row["title"]), stable_article_id(row["date"], row["title"]))
        conn.execute(
            """
            INSERT INTO my_articles (article_id, title, publish_time, cover_type, article_type)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET
              title=excluded.title,
              publish_time=excluded.publish_time,
              cover_type=excluded.cover_type,
              article_type=excluded.article_type
            """,
            (article_id, row["title"], row["date"], row["cover_type"], row["article_type"]),
        )
        conn.execute(
            """
            INSERT INTO my_article_metrics (
              article_id, metric_date, views, likes, shares, collects, new_follows, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id, metric_date) DO UPDATE SET
              views=excluded.views,
              likes=excluded.likes,
              shares=excluded.shares,
              collects=excluded.collects,
              new_follows=excluded.new_follows,
              source=excluded.source
            """,
            (
                article_id,
                row["date"],
                int(row["views"] or 0),
                int(row["likes"] or 0),
                int(row["shares"] or 0),
                int(row["collects"] or 0),
                int(row["new_follows"] or 0),
                "seed_csv",
            ),
        )

    for row in publish_rows:
        title = row["title"]
        publish_time = row["publish_time"]
        if not title or row.get("status") not in {"已发表", ""}:
            continue
        article_id = row.get("appmsg_id") or stable_article_id(publish_time, title)
        metric_date = (publish_time or row.get("publish_time_text") or "")[:10]
        conn.execute(
            """
            INSERT INTO my_articles (article_id, title, publish_time, url, is_original)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article_id) DO UPDATE SET
              title=excluded.title,
              publish_time=excluded.publish_time,
              url=excluded.url,
              is_original=excluded.is_original
            """,
            (
                article_id,
                title,
                publish_time,
                row.get("public_url", ""),
                1 if str(row.get("is_original", "")).lower() == "true" else 0,
            ),
        )
        conn.execute(
            """
            INSERT INTO my_article_metrics (
              article_id, metric_date, views, likes, shares, collects, new_follows, comments, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(article_id, metric_date) DO UPDATE SET
              views=excluded.views,
              likes=excluded.likes,
              shares=excluded.shares,
              collects=excluded.collects,
              new_follows=excluded.new_follows,
              comments=excluded.comments,
              source=excluded.source
            """,
            (
                article_id,
                metric_date,
                to_int(row.get("views")),
                to_int(row.get("likes")),
                to_int(row.get("shares")),
                to_int(row.get("collects_or_haokan")),
                to_int(row.get("new_follows")),
                to_int(row.get("comments")),
                "wechat_publish_records",
            ),
        )

    for row in read_csv(DATA_DIR / "competitor_articles.csv"):
        pseudo_url = row["source_url"] or f"seed://{row['account']}/{stable_article_id(row['account'], row['title'])}"
        conn.execute(
            """
            INSERT INTO competitor_articles (
              account_name, title, publish_time, url, observed_strength, observed_weakness, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
              account_name=excluded.account_name,
              title=excluded.title,
              publish_time=excluded.publish_time,
              observed_strength=excluded.observed_strength,
              observed_weakness=excluded.observed_weakness,
              notes=excluded.notes
            """,
            (
                row["account"],
                row["title"],
                row["date"],
                pseudo_url,
                row["observed_strength"],
                row["observed_weakness"],
                row["notes"],
            ),
        )

    conn.commit()
    counts = {}
    for table in ["competitor_accounts", "search_keywords", "my_articles", "my_article_metrics", "competitor_articles"]:
        counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()
    print(f"数据库已初始化：{DB_PATH}")
    print(counts)


if __name__ == "__main__":
    main()
