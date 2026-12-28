import sqlite3
from datetime import datetime
import secrets

DB = "enblabet.db"

def conn():
    c = sqlite3.connect(DB, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def now():
    return datetime.now().isoformat()

def init_db():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        tg_id INTEGER PRIMARY KEY,
        username TEXT,
        first_name TEXT,
        phone TEXT,
        user_id TEXT UNIQUE,
        balance REAL DEFAULT 0,
        total_deposits REAL DEFAULT 0,
        total_withdrawals REAL DEFAULT 0,
        status TEXT DEFAULT 'active',
        blocked INTEGER DEFAULT 0,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS agents(
        tg_id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        name TEXT,
        role TEXT DEFAULT 'admin',
        points REAL DEFAULT 0,
        total_purchased REAL DEFAULT 0,
        total_deposits_approved REAL DEFAULT 0,
        status TEXT DEFAULT 'active',
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS deposits(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ref TEXT UNIQUE,
        user_tg_id INTEGER,
        agent_tg_id INTEGER,
        agent_username TEXT,
        amount REAL,
        method TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT,
        processed_at TEXT
    );

    CREATE TABLE IF NOT EXISTS purchases(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ref TEXT UNIQUE,
        agent_tg_id INTEGER,
        amount REAL,
        status TEXT DEFAULT 'pending',
        created_at TEXT,
        processed_at TEXT
    );

    CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_tg_id INTEGER,
        message TEXT,
        reply TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT,
        replied_at TEXT
    );

    CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY,
        value TEXT
    );
    """)

    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('min_deposit','50')")
    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('max_deposit','15000')")
    c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('min_purchase','25000')")

    agents = [
        (8697347468, 'awetfsehaye1', 'awetfsehaye1', 'owner'),
        (8841940780, 'Enblabet', 'Enblabet', 'admin'),
        (6830760645, 'Awetfsehaye', 'Awetfsehaye', 'admin'),
    ]
    for a in agents:
        c.execute(
            "INSERT OR IGNORE INTO agents(tg_id, username, name, role, status, created_at) VALUES(?,?,?,?,?,?)",
            (a[0], a[1], a[2], a[3], 'active', now())
        )
    c.commit()
    c.close()

def gen_ref():
    return "TX" + secrets.token_hex(4).upper()

def get_user(tg_id):
    c = conn()
    r = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
    c.close()
    return r

def create_user(tg_id, username, first_name):
    c = conn()
    r = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
    if r:
        c.close()
        return r
    user_id = "EN" + str(tg_id)[-6:]
    c.execute(
        "INSERT INTO users(tg_id, username, first_name, user_id, created_at) VALUES(?,?,?,?,?)",
        (tg_id, username or "", first_name or "", user_id, now())
    )
    c.commit()
    r = c.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
    c.close()
    return r

def add_balance(tg_id, amount):
    c = conn()
    c.execute("UPDATE users SET balance = balance + ? WHERE tg_id=?", (amount, tg_id))
    c.commit()
    c.close()

def deduct_balance(tg_id, amount):
    c = conn()
    c.execute("UPDATE users SET balance = balance - ? WHERE tg_id=?", (amount, tg_id))
    c.commit()
    c.close()

def get_agent(tg_id):
    c = conn()
    r = c.execute("SELECT * FROM agents WHERE tg_id=?", (tg_id,)).fetchone()
    c.close()
    return r

def get_all_agents():
    c = conn()
    r = c.execute("SELECT * FROM agents ORDER BY role, tg_id").fetchall()
    c.close()
    return r

def add_points(agent_tg_id, amount):
    c = conn()
    c.execute("UPDATE agents SET points = points + ? WHERE tg_id=?", (amount, agent_tg_id))
    c.commit()
    c.close()

def deduct_points(agent_tg_id, amount):
    c = conn()
    c.execute("UPDATE agents SET points = points - ? WHERE tg_id=?", (amount, agent_tg_id))
    c.commit()
    c.close()

def add_deposit(user_tg_id, agent_tg_id, agent_username, amount, method="Telebirr"):
    c = conn()
    ref = gen_ref()
    c.execute(
        "INSERT INTO deposits(ref, user_tg_id, agent_tg_id, agent_username, amount, method, status, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (ref, user_tg_id, agent_tg_id, agent_username, amount, method, 'pending', now())
    )
    did = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.commit()
    c.close()
    return did, ref

def get_deposit(did):
    c = conn()
    r = c.execute("SELECT * FROM deposits WHERE id=?", (did,)).fetchone()
    c.close()
    return r

def get_pending_deposits():
    c = conn()
    r = c.execute("SELECT * FROM deposits WHERE status='pending' ORDER BY id DESC").fetchall()
    c.close()
    return r

def approve_deposit(did, agent_tg_id):
    c = conn()
    d = c.execute("SELECT * FROM deposits WHERE id=?", (did,)).fetchone()
    if not d or d["status"] != "pending":
        c.close()
        return None
    c.execute("UPDATE deposits SET status='approved', processed_at=? WHERE id=?", (now(), did))
    c.execute("UPDATE users SET balance = balance + ? WHERE tg_id=?", (d["amount"], d["user_tg_id"]))
    c.execute("UPDATE users SET total_deposits = total_deposits + ? WHERE tg_id=?", (d["amount"], d["user_tg_id"]))
    c.execute("UPDATE agents SET points = points - ? WHERE tg_id=?", (d["amount"], agent_tg_id))
    c.execute("UPDATE agents SET total_deposits_approved = total_deposits_approved + ? WHERE tg_id=?", (d["amount"], agent_tg_id))
    c.commit()
    c.close()
    return dict(d)

def reject_deposit(did):
    c = conn()
    d = c.execute("SELECT * FROM deposits WHERE id=?", (did,)).fetchone()
    if not d or d["status"] != "pending":
        c.close()
        return None
    c.execute("UPDATE deposits SET status='rejected', processed_at=? WHERE id=?", (now(), did))
    c.commit()
    c.close()
    return dict(d)

def get_user_deposits(tg_id, limit=50):
    c = conn()
    r = c.execute("SELECT * FROM deposits WHERE user_tg_id=? ORDER BY id DESC LIMIT ?", (tg_id, limit)).fetchall()
    c.close()
    return r

def add_purchase(agent_tg_id, amount):
    c = conn()
    ref = gen_ref()
    c.execute(
        "INSERT INTO purchases(ref, agent_tg_id, amount, status, created_at) VALUES(?,?,?,?,?)",
        (ref, agent_tg_id, amount, 'pending', now())
    )
    pid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.commit()
    c.close()
    return pid, ref

def get_pending_purchases():
    c = conn()
    r = c.execute("SELECT * FROM purchases WHERE status='pending' ORDER BY id DESC").fetchall()
    c.close()
    return r

def approve_purchase(pid, owner_tg_id):
    c = conn()
    p = c.execute("SELECT * FROM purchases WHERE id=?", (pid,)).fetchone()
    if not p or p["status"] != "pending":
        c.close()
        return None
    c.execute("UPDATE purchases SET status='approved', processed_at=? WHERE id=?", (now(), pid))
    c.execute("UPDATE agents SET points = points + ? WHERE tg_id=?", (p["amount"], p["agent_tg_id"]))
    c.execute("UPDATE agents SET total_purchased = total_purchased + ? WHERE tg_id=?", (p["amount"], p["agent_tg_id"]))
    c.commit()
    c.close()
    return dict(p)

def reject_purchase(pid):
    c = conn()
    p = c.execute("SELECT * FROM purchases WHERE id=?", (pid,)).fetchone()
    if not p or p["status"] != "pending":
        c.close()
        return None
    c.execute("UPDATE purchases SET status='rejected', processed_at=? WHERE id=?", (now(), pid))
    c.commit()
    c.close()
    return dict(p)

def add_message(user_tg_id, message):
    c = conn()
    c.execute("INSERT INTO messages(user_tg_id, message, created_at) VALUES(?,?,?)",
              (user_tg_id, message, now()))
    mid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    c.commit()
    c.close()
    return mid

def get_open_messages():
    c = conn()
    r = c.execute("SELECT * FROM messages WHERE status='open' ORDER BY id DESC").fetchall()
    c.close()
    return r

def reply_message(mid, reply_text):
    c = conn()
    c.execute("UPDATE messages SET reply=?, status='closed', replied_at=? WHERE id=?", (reply_text, now(), mid))
    c.commit()
    c.close()

def get_setting(key, default=""):
    c = conn()
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    c.close()
    return r["value"] if r else default

def set_setting(key, value):
    c = conn()
    c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)))
    c.commit()
    c.close()

def get_stats():
    c = conn()
    total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    balance = c.execute("SELECT COALESCE(SUM(balance),0) FROM users").fetchone()[0]
    deposits = c.execute("SELECT COALESCE(SUM(amount),0) FROM deposits WHERE status='approved'").fetchone()[0]
    pending = c.execute("SELECT COUNT(*) FROM deposits WHERE status='pending'").fetchone()[0]
    points = c.execute("SELECT COALESCE(SUM(points),0) FROM agents").fetchone()[0]
    c.close()
    return {"total": total, "balance": balance, "deposits": deposits, "pending": pending, "points": points}
