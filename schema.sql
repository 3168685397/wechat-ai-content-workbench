-- 公众号内容策略 Agent 数据库结构 V1

CREATE TABLE IF NOT EXISTS my_articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  article_id TEXT UNIQUE,
  title TEXT NOT NULL,
  publish_time TEXT,
  url TEXT,
  cover_path TEXT,
  cover_type TEXT,
  article_type TEXT,
  is_original INTEGER DEFAULT 0,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS my_article_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  article_id TEXT NOT NULL,
  metric_date TEXT NOT NULL,
  views INTEGER DEFAULT 0,
  likes INTEGER DEFAULT 0,
  shares INTEGER DEFAULT 0,
  collects INTEGER DEFAULT 0,
  new_follows INTEGER DEFAULT 0,
  comments INTEGER DEFAULT 0,
  source TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(article_id, metric_date)
);

CREATE TABLE IF NOT EXISTS competitor_accounts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_name TEXT NOT NULL UNIQUE,
  positioning TEXT,
  priority TEXT DEFAULT '中',
  status TEXT DEFAULT '启用',
  notes TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS competitor_articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_name TEXT,
  title TEXT NOT NULL,
  publish_time TEXT,
  url TEXT UNIQUE,
  source_keyword TEXT,
  cover_path TEXT,
  title_type TEXT,
  topic_direction TEXT,
  observed_strength TEXT,
  observed_weakness TEXT,
  notes TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS search_keywords (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  keyword TEXT NOT NULL UNIQUE,
  category TEXT,
  priority TEXT DEFAULT '中',
  status TEXT DEFAULT '启用',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS title_scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_type TEXT NOT NULL, -- my / competitor / candidate
  source_id INTEGER,
  title TEXT NOT NULL,
  audience_score INTEGER DEFAULT 0,
  item_scene_score INTEGER DEFAULT 0,
  pain_score INTEGER DEFAULT 0,
  method_score INTEGER DEFAULT 0,
  result_score INTEGER DEFAULT 0,
  total_score INTEGER DEFAULT 0,
  missing_items TEXT,
  decision TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS strategy_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  report_type TEXT NOT NULL, -- daily / weekly / weekly_review
  report_date TEXT NOT NULL,
  title TEXT,
  report_path TEXT,
  top_recommendation TEXT,
  status TEXT DEFAULT 'generated',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS learning_memory (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  memory_type TEXT NOT NULL, -- finding / avoid / opportunity / rule
  content TEXT NOT NULL,
  confidence REAL DEFAULT 0.5,
  evidence TEXT,
  last_seen TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

