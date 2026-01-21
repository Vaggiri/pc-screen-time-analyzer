import sqlite3
from datetime import datetime

import threading

import threading

conn = sqlite3.connect("usage.db", check_same_thread=False)
cursor = conn.cursor()
db_lock = threading.RLock()

cursor.execute("""
CREATE TABLE IF NOT EXISTS usage (
    app_name TEXT,
    start_time TEXT,
    duration INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS categories (
    app_name TEXT PRIMARY KEY,
    category TEXT
)
""")
conn.commit()


def log_usage(app_name, duration):
    with db_lock:
        cursor.execute(
            "INSERT INTO usage VALUES (?, ?, ?)",
            (app_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), duration)
        )
        conn.commit()

        # Auto-categorize if not exists
        cursor.execute("SELECT category FROM categories WHERE app_name = ?", (app_name,))
        if not cursor.fetchone():
            new_cat = auto_classify_app(app_name)
            set_category(app_name, new_cat)


def auto_classify_app(app_name):
    """
    Heuristic to determine if an app is Productive, Unproductive, or Neutral.
    """
    app_lower = app_name.lower()
    
    productive_keywords = [
        "visual studio", "code", "pycharm", "intellij", "vim", "git", "powershell", "cmd", "terminal",
        "word", "excel", "powerpoint", "outlook", "teams", "slack", "zoom", "meet", "notion", "obsidian",
        "docs", "sheets", "slides", "jira", "trello", "linear", "python", "java", "cpp", "c++", "node",
        "postgres", "mysql", "mongo", "docker", "kubernetes", "aws", "azure", "gcp"
    ]
    
    unproductive_keywords = [
        "game", "steam", "epic games", "discord", "netflix", "youtube", "twitch", "prime video", "hulu",
        "facebook", "instagram", "twitter", "reddit", "pinterest", "tiktok", "spotify", "music", "vlc",
        "media player", "whatsapp", "telegram", "messenger"
    ]
    
    for kw in productive_keywords:
        if kw in app_lower:
            return "Productive"
            
    for kw in unproductive_keywords:
        if kw in app_lower:
            return "Unproductive"
            
    return "Neutral"


def set_category(app_name, category):
    # This might likely be called from within log_usage OR UI, so handling lock recursively or carefully is needed.
    # But threading.Lock is NOT RLock.
    # However, log_usage holds the lock when calling set_category.
    # If we use simple Lock, it will deadlock if log_usage calls this.
    # FIX: Use key functions (internal) or threading.RLock.
    # Let's use RLock (Reentrant Lock) instead of Lock.
    
    # Wait, simple Lock fix for now is changing line 4 to RLock?
    # No, I should change the replacement to use RLock.
    with db_lock:
        cursor.execute(
            "INSERT OR REPLACE INTO categories (app_name, category) VALUES (?, ?)",
            (app_name, category)
        )
        conn.commit()


def get_category(app_name):
    with db_lock:
        cursor.execute("SELECT category FROM categories WHERE app_name = ?", (app_name,))
        row = cursor.fetchone()
        return row[0] if row else "Neutral"


from datetime import datetime, timedelta

# ... (existing imports/setup)

def get_usage_summary(days=None):
    query = "SELECT app_name, SUM(duration) FROM usage"
    params = []
    
    if days:
        if days == 1:
            query += " WHERE start_time LIKE ?"
            params.append(f"{datetime.now().strftime('%Y-%m-%d')}%")
        else:
            limit_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
            query += " WHERE start_time >= ?"
            params.append(limit_date)
            
    query += " GROUP BY app_name ORDER BY SUM(duration) DESC"
    
    with db_lock:
        cursor.execute(query, tuple(params))
        return cursor.fetchall()


def get_all_apps():
    with db_lock:
        cursor.execute("SELECT DISTINCT app_name FROM usage ORDER BY app_name")
        return [row[0] for row in cursor.fetchall()]


def get_productivity_score(days=None):
    """
    Returns a score from 0 to 100 based on duration spent in 'Productive' apps
    vs 'Unproductive' apps.
    """
    usage_data = get_usage_summary(days)
    if not usage_data:
        return 0

    stats = {"Productive": 0, "Unproductive": 0, "Neutral": 0}
    
    # We need to fetch categories for these apps
    for app_name, duration in usage_data:
        cat = get_category(app_name)
        if cat in stats:
            stats[cat] += duration
            
    total_relevant = stats["Productive"] + stats["Unproductive"]
    if total_relevant == 0:
        return 0
        
    score = (stats["Productive"] / total_relevant) * 100
    return int(score)


def get_category_distribution(days=None):
    # This is trickier with a single query join if we want dynamic filtering
    # Easier to just aggregate python-side or reuse get_usage_summary logic
    # Let's use get_usage_summary logic for consistency
    
    usage_data = get_usage_summary(days)
    stats = {"Productive": 0, "Unproductive": 0, "Neutral": 0}
    
    # We need to fetch categories for these apps
    # Note: get_category also uses the lock.
    # If using RLock, this is fine.
    for app_name, duration in usage_data:
        cat = get_category(app_name)
        if cat in stats:
            stats[cat] += duration
            
    return [(k, v) for k, v in stats.items() if v > 0] 



def get_timeline_data():
    """
    Get all usage logs for the current day, ordered by start time.
    Returns: [(app_name, start_time, duration), ...]
    """
    today = datetime.now().strftime("%Y-%m-%d")
    with db_lock:
        cursor.execute("""
            SELECT app_name, start_time, duration
            FROM usage
            WHERE start_time LIKE ?
            ORDER BY start_time ASC
        """, (f"{today}%",))
        return cursor.fetchall()

