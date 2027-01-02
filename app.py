"""NEXA 2050 - educational demo bank. No real money."""
import csv, hashlib, io, json, os, random, re, secrets, sqlite3, threading, time, urllib.request
import qrcode, qrcode.image.svg
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, Response, g, jsonify, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2), MAX_CONTENT_LENGTH=64 * 1024)
DB = os.environ.get("DB_PATH", "nexa4.db")
PG = os.environ.get("DATABASE_URL")  # optional permanent PostgreSQL (Neon)
if PG:
    import psycopg
    from psycopg.rows import dict_row
THEMES = ("heritage", "luxury", "infinity", "elite", "diamond", "platinum")
CACHE = {}
IST = timezone(timedelta(hours=5, minutes=30))
LIMIT = 10**14  # paise: technical cap of 1 lakh crore demo rupees per transaction
MAX_BALANCE = 5 * 10**15
# demo cashback on bill payments and recharges, per card
CASHBACK = {"heritage": 1, "luxury": 2, "infinity": 3, "elite": 4, "diamond": 5, "platinum": 2.5}
HITS = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id {ID}, username TEXT UNIQUE, name TEXT, pw TEXT, pin TEXT, recovery TEXT,
 acct TEXT UNIQUE, card TEXT, balance BIGINT DEFAULT 0 CHECK(balance>=0), frozen INTEGER DEFAULT 0,
 blocked INTEGER DEFAULT 0, theme TEXT DEFAULT 'heritage', created TEXT, seen BIGINT DEFAULT 0);
CREATE TABLE IF NOT EXISTS tx(id {ID}, user_id INTEGER, kind TEXT, amount BIGINT,
 category TEXT, note TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS goals(id {ID}, user_id INTEGER, title TEXT, target BIGINT, saved BIGINT DEFAULT 0);
CREATE TABLE IF NOT EXISTS tickets(id {ID}, user_id INTEGER, message TEXT, reply TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS knowledge(id {ID}, question TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS logs(id {ID}, actor TEXT, action TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS requests(id {ID}, user_id INTEGER, service TEXT, details TEXT, status TEXT DEFAULT 'pending', created TEXT);
CREATE TABLE IF NOT EXISTS admins(id {ID}, name TEXT, userid TEXT UNIQUE, password TEXT, perms TEXT DEFAULT 'all',
 active INTEGER DEFAULT 1, stamp TEXT, created TEXT, last_login TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS credential_events(id {ID}, account_type TEXT, account_id INTEGER, account_label TEXT,
 event TEXT, actor TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS security_events(id {ID}, user_id INTEGER, event TEXT, detail TEXT, created TEXT)
"""

def now():
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")

def connect():
    if PG:
        return psycopg.connect(PG, row_factory=dict_row)
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c

def db():
    if "db" not in g:
        g.db = connect()
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.db.close()

def init():
    c = connect()
    for stmt in SCHEMA.replace("{ID}", "SERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY").split(";"):
        c.execute(stmt)
    c.commit()
    for t, col in (("users", "email TEXT DEFAULT ''"), ("users", "code TEXT"), ("users", "admin_freeze INTEGER DEFAULT 0"),
                   ("tx", "bal BIGINT"), ("tx", "status TEXT DEFAULT 'success'"), ("tickets", "contact TEXT DEFAULT ''")):
        try:
            c.execute("ALTER TABLE %s ADD COLUMN %s" % (t, col))
            c.commit()
        except Exception:  # column already there
            c.rollback()
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_code ON users(code)")
    c.commit()
    c.close()

init()

def q(sql, *a):
    return db().execute(sql.replace("?", "%s") if PG else sql, a)

def setting(k, default=""):
    r = q("SELECT v FROM settings WHERE k=?", k).fetchone()
    return r["v"] if r else default

def log(actor, action):
    q("INSERT INTO logs(actor,action,created) VALUES(?,?,?)", actor, action, now())

def credential_event(account_type, account_id, label, event, by):
    q("INSERT INTO credential_events(account_type,account_id,account_label,event,actor,created) VALUES(?,?,?,?,?,?)",
      account_type, account_id, label, event, by, now())

def security_event(user_id, event, detail=""):
    q("INSERT INTO security_events(user_id,event,detail,created) VALUES(?,?,?,?)", user_id, event, detail[:180], now())

def put(k, v):
    q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, v)

def actor():
    """Who is acting in the admin or owner panel, for the logs."""
    if session.get("owner"):
        return "owner"
    return "admin:" + session["auid"] if session.get("auid") else "admin"

class Bad(Exception):
    def __init__(self, msg, code=400):
        self.msg, self.code = msg, code

@app.errorhandler(Bad)
def bad(e):
    return jsonify(error=e.msg), e.code

def limit(bucket, n, seconds):
    key, t = (bucket, request.remote_addr), time.time()
    HITS[key] = [x for x in HITS.get(key, []) if t - x < seconds]
    if len(HITS[key]) >= n:
        raise Bad("Too many attempts. Please try again in a few minutes.", 429)
    HITS[key].append(t)

def body():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}

def text(d, key, lo=1, hi=80):
    v = str(d.get(key, "")).strip()
    if not lo <= len(v) <= hi:
        raise Bad(f"{key.capitalize()} must be {lo} to {hi} characters.")
    return v

def money(d, key="amount"):
    try:
        v = round(float(d.get(key)) * 100)
    except (TypeError, ValueError, OverflowError):
        raise Bad("Enter a valid amount.")
    if not 0 < v <= LIMIT:
        raise Bad("Enter an amount above 0 (up to 1 lakh crore)")
    return v

@app.before_request
def guard():
    # custom header blocks cross-site form posts (CSRF)
    if request.method == "POST" and request.headers.get("X-Nexa") != "1":
        raise Bad("Invalid request", 403)

@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    if request.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r

def user_only(f):
    @wraps(f)
    def w(*a, **k):
        u = q("SELECT * FROM users WHERE id=?", session.get("uid")).fetchone()
        if not u or u["blocked"] or setting("login_off") == "1":
            raise Bad("Please log in first.", 401)
        if setting("maintenance") == "1":
            raise Bad("The site is under maintenance. Please try again later.", 503)
        g.user = u
        return f(*a, **k)
    return w

def admin_only(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"):
            raise Bad("Admin access is required.", 403)
        if not session.get("owner"):
            if setting("admin_off") == "1":
                raise Bad("The owner has switched off the admin panel.", 403)
            if session.get("aid"):  # added by the owner: still there, still on, same password?
                r = q("SELECT active,stamp FROM admins WHERE id=?", session["aid"]).fetchone()
                ok = bool(r and r["active"] and r["stamp"] == session.get("astamp"))
            else:
                ok = setting("main_admin_off") != "1"
            if not ok:
                session.clear()
                raise Bad("The owner changed your admin access. Please log in again.", 403)
        return f(*a, **k)
    return w

def owner_only(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("owner"):
            raise Bad("Owner access is required.", 403)
        return f(*a, **k)
    return w

def record(uid, kind, amount, category, note, status="success"):
    q("INSERT INTO tx(user_id,kind,amount,category,note,created,status,bal) "
      "VALUES(?,?,?,?,?,?,?,(SELECT balance FROM users WHERE id=?))",
      uid, kind, amount, category, note, now(), status, uid)

def credit(uid, amount):
    if q("UPDATE users SET balance=balance+? WHERE id=? AND balance<=?", amount, uid, MAX_BALANCE - amount).rowcount != 1:
        raise Bad("Demo balance limit reached")

def check_pin(u, pin):
    limit("pin%s" % u["id"], 5, 300)
    if not check_password_hash(u["pin"], str(pin)):
        raise Bad("Wrong 4-digit PIN.")
    HITS.pop(("pin%s" % u["id"], request.remote_addr), None)

def send_mail(subject, body_text):
    key, to = os.environ.get("RESEND_API_KEY"), os.environ.get("OWNER_EMAIL")
    if not (key and to):
        return
    def run():
        req = urllib.request.Request("https://api.resend.com/emails", json.dumps(
            {"from": "NEXA 2050 <onboarding@resend.dev>", "to": [to], "subject": subject, "text": body_text}).encode(),
            {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "nexa/1.0"})
        try:
            urllib.request.urlopen(req, timeout=15).close()
        except Exception as e:
            app.logger.warning("mail error: %s", e)
    threading.Thread(target=run, daemon=True).start()

def fail(u, amount, category, msg):
    record(u["id"], "debit", amount, category, msg, "failed")
    db().commit()
    raise Bad(msg)

def debit(u, amount, category="Payment"):
    if u["admin_freeze"]:
        fail(u, amount, category, "Account frozen by the bank. Contact support.")
    if u["frozen"]:
        fail(u, amount, category, "Your card is frozen. Unfreeze it first.")
    # single conditional update: balance can never go negative
    if q("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", amount, u["id"], amount).rowcount != 1:
        fail(u, amount, category, "Not enough balance")

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/state")
def state():
    out = {"ai": bool(ai_key()), "cashback": CASHBACK, "maintenance": setting("maintenance") == "1", "announcement": setting("announcement"),
           "signup_off": setting("signup_off") == "1", "admin": bool(session.get("admin")), "user": None}
    u = q("SELECT * FROM users WHERE id=?", session.get("uid")).fetchone()
    if u and not u["blocked"] and not out["maintenance"] and setting("login_off") != "1":
        uid = u["id"]
        q("UPDATE users SET seen=? WHERE id=?", int(time.time()), uid)
        db().commit()
        rows = lambda s: [dict(r) for r in q(s, uid).fetchall()]
        out.update(
            user={k: u[k] for k in ("username", "name", "email", "code", "card", "balance", "frozen", "admin_freeze", "theme", "created")},
            requests=rows("SELECT * FROM requests WHERE user_id=? ORDER BY id DESC LIMIT 50"),
            tx=rows("SELECT * FROM tx WHERE user_id=? ORDER BY id DESC LIMIT 100"),
            goals=rows("SELECT * FROM goals WHERE user_id=? ORDER BY id"),
            tickets=rows("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 20"))
    return jsonify(out)

@app.post("/api/signup")
def signup():
    limit("signup", 5, 600)
    if setting("maintenance") == "1" or setting("signup_off") == "1":
        raise Bad("New sign-ups are closed right now.", 503)
    d = body()
    username = text(d, "username", 3, 20).lower()
    if not re.fullmatch(r"[a-z0-9_]+", username):
        raise Bad("Username can use only letters, numbers and _.")
    name, pw, pin = text(d, "name", 2, 40), str(d.get("password", "")), str(d.get("pin", ""))
    if not 8 <= len(pw) <= 100:
        raise Bad("Password must be at least 8 characters.")
    if not re.fullmatch(r"[0-9]{4}", pin):
        raise Bad("PIN must be 4 digits.")
    email, tcode = str(d.get("email", "")).strip().lower(), str(d.get("code", ""))
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email) or len(email) > 80:
        raise Bad("Enter a valid email address")
    if not re.fullmatch(r"[0-9]{4}", tcode):
        raise Bad("Transfer code must be 4 digits")
    if q("SELECT 1 FROM users WHERE code=?", tcode).fetchone():
        raise Bad("This transfer code is taken. Choose another.")
    theme = d.get("theme") if d.get("theme") in THEMES else "heritage"
    if username in ("admin", "owner") or q("SELECT 1 FROM users WHERE username=?", username).fetchone():
        raise Bad("This username is already taken.")
    while True:
        acct = "NX" + str(secrets.randbelow(10**8)).zfill(8)
        if not q("SELECT 1 FROM users WHERE acct=?", acct).fetchone():
            break
    card = "0000" + str(secrets.randbelow(10**12)).zfill(12)  # 0000 prefix: never a real card
    code = secrets.token_hex(5).upper()
    uid = q("INSERT INTO users(username,name,pw,pin,recovery,acct,card,balance,theme,created) "
            "VALUES(?,?,?,?,?,?,?,?,?,?) RETURNING id", username, name, generate_password_hash(pw),
            generate_password_hash(pin), generate_password_hash(code), acct, card, 2_500_000, theme,
            now()).fetchall()[0]["id"]
    q("UPDATE users SET email=?, code=? WHERE id=?", email, tcode, uid)
    record(uid, "credit", 2_500_000, "Bonus", "Welcome demo balance")
    log(username, "signup")
    credential_event("customer", uid, username, "password created", username)
    security_event(uid, "account created", "Customer signup")
    db().commit()
    session.clear(); session.permanent = True; session["uid"] = uid
    send_mail("NEXA: new demo signup", username)
    return jsonify(ok=True, recovery=code)

@app.post("/api/forgot")
def forgot():
    limit("forgot", 5, 600)
    d = body()
    u = q("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip().lower()).fetchone()
    new = str(d.get("password", ""))
    if not u or not check_password_hash(u["recovery"], str(d.get("code", "")).strip().upper()):
        raise Bad("Wrong username or recovery code.")
    if not 8 <= len(new) <= 100:
        raise Bad("New password must be at least 8 characters.")
    q("UPDATE users SET pw=? WHERE id=?", generate_password_hash(new), u["id"])
    log(u["username"], "password reset"); credential_event("customer", u["id"], u["username"], "password reset", "recovery flow"); security_event(u["id"], "password reset", "Recovery flow"); db().commit()
    return jsonify(ok=True)

@app.post("/api/login")
def login():
    limit("login", 8, 300)
    if setting("login_off") == "1":
        raise Bad("Customer login is closed right now.", 503)
    d = body()
    u = q("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip().lower()).fetchone()
    if not u or not check_password_hash(u["pw"], str(d.get("password", ""))):
        if u: security_event(u["id"], "failed login", "Incorrect password")
        db().commit()
        raise Bad("Wrong username or password.", 401)
    if u["blocked"]:
        raise Bad("This account is blocked.", 403)
    session.clear(); session.permanent = True; session["uid"] = u["id"]
    log(u["username"], "login"); security_event(u["id"], "login", request.remote_addr or ""); db().commit()
    return jsonify(ok=True)

@app.post("/api/logout")
def logout():
    if session.get("admin"):
        log(actor(), "logout")
    u = q("SELECT username FROM users WHERE id=?", session.get("uid")).fetchone()
    if u:
        log(u["username"], "logout")
        q("UPDATE users SET seen=0 WHERE id=?", session.get("uid"))
    db().commit()
    session.clear()
    return jsonify(ok=True)

@app.post("/api/money/<action>")
@user_only
def move(action):
    d, u = body(), g.user
    amount = money(d)
    cashback = 0
    if action == "deposit":
        credit(u["id"], amount)
        record(u["id"], "credit", amount, "Deposit", "Demo deposit")
    elif action == "withdraw":
        debit(u, amount, "Cash")
        record(u["id"], "debit", amount, "Cash", "Demo withdrawal")
    elif action == "transfer":
        r = q("SELECT * FROM users WHERE code=? AND blocked=0", str(d.get("to", "")).strip()).fetchone()
        if not r or r["id"] == u["id"]:
            raise Bad("No receiver with this code")
        name = str(d.get("name", "")).strip().lower()
        if name and name not in r["name"].lower():
            raise Bad("Name does not match this code. It belongs to " + r["name"])
        check_pin(u, d.get("pin", ""))
        debit(u, amount, "Transfer")
        credit(r["id"], amount)
        record(u["id"], "debit", amount, "Transfer", "To %s (%s)" % (r["name"], r["code"]))
        record(r["id"], "credit", amount, "Transfer", "From %s (%s)" % (u["name"], u["code"]))
    elif action == "bill":
        kind = text(d, "bill", 2, 40)
        debit(u, amount, "Bills")
        record(u["id"], "debit", amount, "Bills", kind + " (demo)")
        cashback = int(amount * CASHBACK[u["theme"]] / 100)
        if cashback:
            credit(u["id"], cashback)
            record(u["id"], "credit", cashback, "Cashback", u["theme"].title() + " card cashback")
    else:
        raise Bad("Unknown action", 404)
    db().commit()
    return jsonify(ok=True, cashback=cashback)

@app.get("/api/lookup")
@user_only
def lookup():
    limit("lookup", 60, 300)
    term = request.args.get("q", "").strip().lower()
    if len(term) < 2:
        return jsonify([])
    if term.isdigit():
        rows = q("SELECT name,code FROM users WHERE code=? AND id<>? AND blocked=0", term, g.user["id"])
    else:
        rows = q("SELECT name,code FROM users WHERE LOWER(name) LIKE ? AND id<>? AND blocked=0 LIMIT 5",
                 "%" + term.replace("%", "").replace("_", "") + "%", g.user["id"])
    return jsonify([dict(x) for x in rows.fetchall() if x["code"]])

@app.post("/api/request")
@user_only
def service_request():
    limit("request", 20, 600)
    d = body()
    q("INSERT INTO requests(user_id,service,details,created) VALUES(?,?,?,?)",
      g.user["id"], text(d, "service", 2, 60), text(d, "details", 2, 300), now())
    db().commit()
    return jsonify(ok=True)

@app.post("/api/feedback")
@user_only
def feedback():
    limit("feedback", 5, 600)
    d = body()
    stars = str(d.get("stars")) if str(d.get("stars")) in "12345" else "5"
    q("INSERT INTO tickets(user_id,message,created) VALUES(?,?,?)",
      g.user["id"], "[Feedback %s/5] %s" % (stars, str(d.get("message", ""))[:400]), now())
    db().commit()
    return jsonify(ok=True)

@app.post("/api/support")
def public_support():
    limit("support", 4, 600)
    d = body()
    contact = "%s <%s>" % (text(d, "name", 2, 40), text(d, "email", 5, 80))
    msg = "[%s] %s" % (str(d.get("category", "General"))[:30], text(d, "message", 5, 500))
    u = q("SELECT id FROM users WHERE id=?", session.get("uid")).fetchone()
    q("INSERT INTO tickets(user_id,message,contact,created) VALUES(?,?,?,?)", u["id"] if u else 0, msg, contact, now())
    db().commit()
    send_mail("NEXA support request", contact + "\n\n" + msg)
    return jsonify(ok=True)

@app.post("/api/translate")
def translate():
    limit("translate", 30, 600)
    d, key = body(), ai_key()
    lang, items = str(d.get("lang", "")), d.get("strings")
    if not key or not re.fullmatch(r"[A-Za-z ]{3,20}", lang) or not isinstance(items, list):
        return jsonify(strings=None)
    items = [str(x)[:200] for x in items[:80]]
    cache_key = "tr:%s:%s" % (lang, hashlib.sha1(json.dumps(items).encode()).hexdigest())
    saved = setting(cache_key)
    if saved:
        return jsonify(strings=json.loads(saved))
    try:
        out = llm("Translate each string of the JSON array (banking website UI) into %s. Keep numbers, "
                  "currency symbols and brand names. Reply with only a JSON array of the same length." % lang,
                  [(True, json.dumps(items, ensure_ascii=False))], 8000, 40)
        out = json.loads(out[out.index("["):out.rindex("]") + 1])
        assert len(out) == len(items)
    except Exception as e:
        app.logger.warning("translate error: %s", e)
        return jsonify(strings=None)
    q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", cache_key, json.dumps(out))
    db().commit()
    return jsonify(strings=out)

@app.post("/api/goal")
@user_only
def goal():
    d, u = body(), g.user
    if d.get("id"):
        gl = q("SELECT * FROM goals WHERE id=? AND user_id=?", str(d["id"]), u["id"]).fetchone()
        if not gl:
            raise Bad("Goal not found.", 404)
        if d.get("delete"):
            # delete first so a double click cannot refund twice
            gone = q("DELETE FROM goals WHERE id=? RETURNING saved", gl["id"]).fetchall()
            if gone and gone[0]["saved"]:
                q("UPDATE users SET balance=balance+? WHERE id=?", gone[0]["saved"], u["id"])
                record(u["id"], "credit", gone[0]["saved"], "Savings", "Goal closed: " + gl["title"])
        else:
            amount = money(d)
            debit(u, amount, "Savings")
            q("UPDATE goals SET saved=saved+? WHERE id=?", amount, gl["id"])
            record(u["id"], "debit", amount, "Savings", "Saved for " + gl["title"])
    else:
        if q("SELECT COUNT(*) AS n FROM goals WHERE user_id=?", u["id"]).fetchone()["n"] >= 6:
            raise Bad("Maximum 6 goals")
        q("INSERT INTO goals(user_id,title,target) VALUES(?,?,?)", u["id"], text(d, "title", 1, 30), money(d))
    db().commit()
    return jsonify(ok=True)

@app.post("/api/card")
@user_only
def card():
    d = body()
    if "frozen" in d:
        q("UPDATE users SET frozen=? WHERE id=?", int(bool(d["frozen"])), g.user["id"])
    if d.get("theme") in THEMES:
        q("UPDATE users SET theme=? WHERE id=?", d["theme"], g.user["id"])
    db().commit()
    return jsonify(ok=True)

@app.post("/api/password")
@user_only
def password():
    limit("password", 5, 300)
    d = body()
    new = str(d.get("new", ""))
    if not check_password_hash(g.user["pw"], str(d.get("old", ""))):
        raise Bad("Current password is wrong.")
    if not 8 <= len(new) <= 100:
        raise Bad("New password must be at least 8 characters.")
    q("UPDATE users SET pw=? WHERE id=?", generate_password_hash(new), g.user["id"])
    credential_event("customer", g.user["id"], g.user["username"], "password changed", g.user["username"])
    security_event(g.user["id"], "password changed")
    db().commit()
    return jsonify(ok=True)

@app.get("/api/statement.csv")
@user_only
def statement():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date (IST)", "Type", "Category", "Note", "Amount", "DEMO ONLY"])
    for r in q("SELECT * FROM tx WHERE user_id=? ORDER BY id DESC", g.user["id"]).fetchall():
        note = r["note"]
        if note.startswith(("=", "+", "-", "@")):
            note = "'" + note
        w.writerow([r["created"], r["kind"], r["category"], note, f"{r['amount']/100:.2f}"])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=nexa-statement.csv"})

@app.post("/api/ticket")
@user_only
def ticket():
    limit("ticket", 5, 600)
    q("INSERT INTO tickets(user_id,message,created) VALUES(?,?,?)",
      g.user["id"], msg := text(body(), "message", 5, 500), now())
    db().commit()
    send_mail("NEXA support: " + g.user["username"], msg)
    return jsonify(ok=True)

def words_of(t):
    return set(re.findall(r"\w+", t.lower()))

LANG_NAMES = {"english":"English","angrezi":"English","इंग्लिश":"English","hindi":"Hindi","हिंदी":"Hindi","हिन्दी":"Hindi","hinglish":"Hinglish",
    "punjabi":"Punjabi","bengali":"Bengali","bangla":"Bengali","marathi":"Marathi","gujarati":"Gujarati","tamil":"Tamil","telugu":"Telugu",
    "kannada":"Kannada","malayalam":"Malayalam","odia":"Odia","urdu":"Urdu","assamese":"Assamese","spanish":"Spanish","french":"French",
    "arabic":"Arabic","german":"German","italian":"Italian","portuguese":"Portuguese","russian":"Russian","chinese":"Chinese",
    "japanese":"Japanese","korean":"Korean"}

def asked_language(msg, loose=False):
    """Language the customer wants the chat switched to, or None. "How do you say X in Hindi" is not a switch.
    loose: without an AI key any "in hindi" can only mean "answer me in Hindi"."""
    low = " ".join(msg.lower().split()).strip(" .!?।")
    for word, name in LANG_NAMES.items():
        if word not in low:
            continue
        w = re.escape(word)
        patterns = (
            r"^(?:in )?%s(?: please| pls| only)?$",
            r"^(?:(?:please|pls|ok|okay|hey|now) )*(?:(?:can|could|will|would|do) you )?(?:please )?"
            r"(?:speak|talk|reply|answer|chat|respond|continue)(?: to me| with me)?(?: only)?(?: in| using)? %s"
            r"(?: please| pls| only| now| from now on| language)*$",
            r"^(?:please )?(?:switch|change)(?: the| your| chat)?(?: language)?(?: back)?(?: to| into) %s(?: please)?$",
            r"%s (?:me|mein|mai|main|में|मे) (?:hi )?(?:baat|bolo|bol|jawab|reply|batao|bataiye|samjhao|samjhaiye|बात|बोलो|जवाब|बताओ|बताइए|समझाओ)"
            r"(?: karo| kar| kare| karna| do| de| dijiye| kijiye| करो| करें| दो| दीजिए)?(?: please| na| naa)?$")
        if any(re.search(p % w, low) for p in patterns) or (loose and re.search(r"\bin " + w + r"\b", low)):
            return name
    return None

# small talk, matched against the whole message so it never hijacks a real question: (pattern, English, Hinglish, Hindi)
SMALL_TALK = [
    (r"(?:hi+|hello+|hey+|hlo|helo|yo|namaste|नमस्ते)(?: (?:there|nexa|ai|bro|sir))?",
     ("Hey! How can I help you today?", "Hello! Good to see you. What can I do for you?", "Hi there! What's on your mind?"),
     "Hey! Aaj main aapki kya madad karu?", "नमस्ते! आज मैं आपकी क्या मदद करूँ?"),
    (r"(?:how are (?:you|u)(?: doing)?|how r (?:you|u)|how ru|hru|how(?:'s| is|s) it going|kaise ho|kese ho|कैसे हो)(?: (?:today|bro|nexa))?",
     ("I'm doing great, thanks for asking! How about you?", "All good here, thank you! How are you doing today?"),
     "Main badhiya hu, thank you! Aap kaise ho?", "मैं बढ़िया हूँ, धन्यवाद! आप कैसे हैं?"),
    (r"(?:what(?:'s| is|s) up|wassup|sup)(?: (?:bro|nexa))?",
     "Not much, just here and ready to help. What's up with you?",
     "Bas yahi hu, madad ke liye taiyaar. Aap sunao?", "बस यहीं हूँ, मदद के लिए तैयार। आप सुनाइए?"),
    (r"(?:(?:i am|i'm|im) )?(?:also )?(?:fine|good|great|ok|okay|doing (?:well|good|fine))(?: (?:thanks|thank you))?",
     "Glad to hear that! What can I help you with?", "Ye sunkar accha laga! Kya madad karu?", "यह सुनकर अच्छा लगा! क्या मदद करूँ?"),
    (r"good morning|gm", "Good morning! Hope you have a lovely day. How can I help?",
     "Good morning! Aapka din accha ho. Kya madad karu?", "सुप्रभात! आपका दिन अच्छा हो। क्या मदद करूँ?"),
    (r"good (?:afternoon|evening)", "Hello! Hope your day is going well. How can I help?",
     "Hello! Aapka din accha chal raha ho. Kya madad karu?", "नमस्ते! क्या मदद करूँ?"),
    (r"good night|gn", "Good night! Sleep well.", "Good night! Aaram se sona.", "शुभ रात्रि!"),
    (r"(?:(?:ok|okay) )?(?:bye|bye bye|goodbye|good bye|see you|see ya)(?: (?:nexa|bro))?",
     "Bye! Take care, and come back any time.", "Bye! Apna khayal rakhna.", "अलविदा! अपना ध्यान रखिए।"),
    (r"(?:thanks|thank you|thankyou|thx|ty|dhanyavad|shukriya|धन्यवाद)(?: (?:so much|a lot|nexa|bro))?",
     "You're welcome! Anything else I can help with?", "Aapka swagat hai! Aur kuch?", "आपका स्वागत है! और कुछ?"),
    (r"cool|nice|awesome|great|super|wow", "Glad you like it! Anything else you'd like to do?",
     "Accha laga sunkar! Aur kuch karna hai?", "अच्छा लगा! और कुछ?"),
    (r"help|help me|i need help|can you help(?: me)?", "Sure! Tell me what you need help with.",
     "Zaroor! Batao kis cheez me madad chahiye.", "ज़रूर! बताइए किसमें मदद चाहिए।"),
    (r"who are you|what(?:'s| is|s) your name|tum kaun ho",
     "I'm NEXA AI, the assistant of NEXA 2050. I'm here to chat and to help with your banking. It is a demo bank, so no real money is involved.",
     "Main NEXA AI hu, NEXA 2050 ka assistant. Ye demo bank hai, asli paisa nahi hai.", "मैं NEXA AI हूँ। यह डेमो बैंक है, असली पैसा नहीं।"),
    (r"(?:tell(?: me)? )?(?:a |another )?joke|ek joke sunao",
     ("Why did the banker switch careers? He lost interest.",
      "Why was the maths book sad? It had too many problems.",
      "Why do programmers dislike nature? It has too many bugs."),
     "Banker ne job kyun chhodi? Uska interest khatam ho gaya.", "बैंकर ने नौकरी क्यों छोड़ी? उसका इंटरेस्ट खत्म हो गया।"),
    (r"(?:(?:what(?:'s| is|s)|tell me) )?(?:the |today's |todays )?(?:date|day)(?: (?:is it|today|is today))?|what day is (?:it|today)",
     "Today is {date}.", "Aaj {date} hai.", "आज {date} है।"),
    (r"what time is it|(?:(?:what(?:'s| is|s)|tell me) )?(?:the )?time(?: now)?",
     "It is {time} in India.", "India me abhi {time} hua hai.", "भारत में अभी {time} बजे हैं।"),
]

OWNER = os.environ.get("OWNER_NAME") or "Alok"
OWNER_LINES = ("The owner of this website, NEXA 2050, is %s.", "Is website (NEXA 2050) ke owner %s hain.",
               "इस वेबसाइट (NEXA 2050) के मालिक %s हैं।")
SITE = r"(?:web ?site|site|web|bank|app|project|nexa(?: 2050)?)"
OWNER_CLEAR = "|".join([  # the message itself says which site, or asks about "you"
    r"who(?: is|'s|s)? (?:the )?(?:owner|founder|creator|developer|maker) of (?:(?:this|the|your) " + SITE + r"|nexa(?: 2050)?)",
    r"who(?: is|'s|s)? (?:this|the) " + SITE + r"(?:'s)? (?:owner|founder|creator)",
    r"who (?:owns|made|created|built|developed) (?:(?:this|the|your) " + SITE + r"|nexa(?: 2050)?|you|u)",
    r"who(?: is|'s|s)? your (?:owner|founder|creator|developer|maker|boss)",
    r"(?:(?:is|iss|es|ye|yeh) )?" + SITE + r" (?:ka|ke|ki) (?:owner|malik|maalik) (?:kaun|kon|koun)(?: (?:hai|he|h|hain))?",
    r"(?:tumhara|tera|aapka|apka) (?:owner|malik|maalik) (?:kaun|kon|koun)(?: (?:hai|he|h|hain))?",
    r"(?:(?:is|iss|es|ye|yeh) )?(?:" + SITE + r"|tumhe|tumko|aapko|apko) (?:ko )?(?:kisne|kis ne) (?:banaya|banayi|banai|bnaya|bnayi|bnai)(?: (?:hai|he|h))?",
    r"(?:(?:इस|ये|यह) )?(?:वेबसाइट|बैंक|ऐप|साइट) (?:का|के|की) (?:मालिक|ओनर) कौन(?: (?:है|हैं))?",
    r"(?:आपका|तुम्हारा) (?:मालिक|ओनर) कौन(?: (?:है|हैं))?",
    r"(?:(?:इस|ये|यह) )?(?:वेबसाइट|बैंक|ऐप|साइट|तुम्हें|आपको) (?:को )?किसने (?:बनाया|बनाई)(?: (?:है|हैं))?"])
OWNER_BARE = (r"who(?: is|'s|s)? (?:the )?(?:owner|founder)|(?:owner|malik|maalik) (?:kaun|kon|koun)(?: (?:hai|he|h))?"
              r"|(?:(?:ye|yeh) )?(?:kisne|kis ne) (?:banaya|bnaya)(?: (?:hai|he|h))?|(?:मालिक|ओनर) कौन(?: (?:है|हैं))?")

def plain(msg):
    return " ".join(re.sub(r"[^\w\s'\u0900-\u097f]+|।", " ", msg.lower().replace("’", "'")).split())

def owner_answer(msg, i, bare_ok):
    pattern = OWNER_CLEAR + ("|" + OWNER_BARE if bare_ok else "")
    if re.fullmatch(r"(?:(?:hi+|hello+|hey+|hlo) )*(?:" + pattern + ")", plain(msg)):
        return OWNER_LINES[i] % OWNER
    return None

def small_talk(msg, i):
    low = plain(msg)
    for pattern, *answers in SMALL_TALK:
        if re.fullmatch(r"(?:(?:hi+|hello+|hey+|hlo) )*(?:" + pattern + ")", low):
            answer = answers[i]
            if isinstance(answer, tuple):
                answer = random.choice(answer)
            t = datetime.now(IST)
            return answer.format(date=t.strftime("%A, %d %B %Y"), time=t.strftime("%I:%M %p"))
    return None

# offline answers: (keywords, English, Hinglish, Hindi)
INTENTS = [
    (("sign up", "signup", "register", "create account", "new account", "open account", "account kaise", "account banana", "खाता"),
     "Press Create account, fill your name, username, email, password, a unique 4-digit transfer code, a secret PIN and pick a card.",
     "Create account dabaiye: naam, username, email, password, apna 4-digit transfer code, secret PIN bhariye aur card chuniye.",
     "Create account दबाइए: नाम, यूज़रनेम, ईमेल, पासवर्ड, 4 अंकों का ट्रांसफ़र कोड, गुप्त PIN भरिए और कार्ड चुनिए।"),
    (("password", "forgot", "login", "log in", "पासवर्ड"),
     "If you forgot your password, open Login, press Forgot password and enter the recovery code shown when you signed up.",
     "Password bhool gaye to Login me Forgot password dabaiye aur signup par mila recovery code daaliye.",
     "पासवर्ड भूल गए तो Login में Forgot password दबाइए और साइनअप पर मिला रिकवरी कोड डालिए।"),
    (("transfer", "send money", "send", "bhej", "bhejo", "bhejna", "bhejte", "bheju", "भेज"),
     "Open Send and add money, enter the receiver's 4-digit code (their name fills in), the amount and your secret PIN.",
     "Send and add money kholiye, receiver ka 4-digit code (naam apne aap aayega), amount aur apna secret PIN daaliye.",
     "Send and add money खोलिए, प्राप्तकर्ता का 4 अंकों का कोड, राशि और अपना गुप्त PIN डालिए।"),
    (("pin",), "Your secret PIN is used only to send money. Never share it with anyone.",
     "Secret PIN sirf paisa bhejne ke liye hai. Kisi ko mat batana.", "गुप्त PIN सिर्फ़ पैसा भेजने के लिए है। किसी को न बताएँ।"),
    (("deposit", "add money", "jama", "जमा"), "Open Send and add money, choose Deposit and enter the amount. It is demo money only.",
     "Send and add money me Deposit par amount daaliye. Ye sirf demo paisa hai.", "Send and add money में Deposit पर राशि डालिए। यह सिर्फ़ डेमो पैसा है।"),
    (("withdraw", "nikal", "निकाल"), "Use Withdraw on the Send and add money page. You can take out up to your balance.",
     "Send and add money page par Withdraw use kijiye. Balance tak nikal sakte hain.", "Send and add money पेज पर Withdraw से बैलेंस तक राशि निकाल सकते हैं।"),
    (("balance", "बैलेंस"), "Log in and your balance is shown at the top of the dashboard.",
     "Login karte hi dashboard ke upar balance dikhta hai.", "लॉगिन करते ही डैशबोर्ड पर बैलेंस दिखता है।"),
    (("freeze", "block", "frozen", "lost card", "ब्लॉक"), "Open My card and press Freeze card. No money can leave while it is frozen.",
     "My card me Freeze card dabaiye. Frozen rehne tak paisa bahar nahi jayega.", "My card में Freeze card दबाइए। तब तक पैसा बाहर नहीं जाएगा।"),
    (("card", "cards", "cashback", "upgrade", "कार्ड"),
     "There are six cards with cashback from 1% to 5% on demo bills. Change yours any time on the My card page.",
     "6 cards hain, demo bill par 1% se 5% cashback. My card page par kabhi bhi badal sakte hain.",
     "छह कार्ड हैं, डेमो बिल पर 1% से 5% कैशबैक। My card पेज पर कभी भी बदलें।"),
    (("bill", "recharge", "electricity", "बिल"), "Open Services, choose Payments, pick the bill, enter a reference and amount, then press Pay now.",
     "Services me Payments kholiye, bill chuniye, reference aur amount daal kar Pay now dabaiye.", "Services में Payments खोलकर बिल चुनिए और Pay now दबाइए।"),
    (("saving", "savings", "goal", "bachat", "बचत"), "On Savings goals, set a target and add small amounts until you reach it.",
     "Savings goals me target banaiye aur thoda thoda add kijiye.", "Savings goals में लक्ष्य बनाकर थोड़ा-थोड़ा जोड़िए।"),
    (("loan", "emi", "interest", "लोन"), "Open Services and use the EMI Calculator. This demo bank does not give real loans.",
     "Services me EMI Calculator kholiye. Ye demo bank asli loan nahi deta.", "Services में EMI Calculator देखिए। यह डेमो बैंक असली लोन नहीं देता।"),
    (("gold", "silver", "dollar", "rate", "currency", "सोना"), "The Insights page shows gold, silver, currency rates and a converter.",
     "Insights page par gold, silver, currency rate aur converter hai.", "Insights पेज पर सोना, चाँदी, मुद्रा दर और कन्वर्टर है।"),
    (("history", "statement", "download", "transaction"), "History lists every transaction, with search, CSV download and print.",
     "History me har transaction, search, CSV download aur print hai.", "History में हर लेन-देन, खोज, CSV डाउनलोड और प्रिंट है।"),
    (("qr",), "My QR shows your code. Others can scan it to pay you.", "My QR scan karke log aapko paisa bhej sakte hain.", "My QR स्कैन करके लोग आपको पैसा भेज सकते हैं।"),
    (("safe", "security", "otp", "fraud", "scam"), "Never share your password or PIN. Freeze your card if something looks wrong. This is a demo, so do not enter real bank details.",
     "Password ya PIN kisi ko mat do. Kuch gadbad lage to card freeze karo. Ye demo hai, asli bank details mat daalo.",
     "पासवर्ड या PIN किसी को न दें। गड़बड़ लगे तो कार्ड फ्रीज़ करें। असली बैंक विवरण न डालें।"),
    (("who are you", "your name", "tum kaun", "about", "nexa", "real bank"),
     "I am NEXA AI, the helper of NEXA 2050. It is a student-built demo bank with no real money.",
     "Main NEXA AI hu. NEXA 2050 ek demo bank hai, isme asli paisa nahi hai.", "मैं NEXA AI हूँ। NEXA 2050 एक डेमो बैंक है, असली पैसा नहीं।"),
    (("service", "services", "what can you do", "feature", "madad", "मदद"),
     "I can guide you through accounts, transfers, cards, bills, calculators, rates, savings and support requests. What do you need?",
     "Account, transfer, card, bill, calculator, rates, savings aur support me madad kar sakta hu. Kya chahiye?",
     "खाता, ट्रांसफ़र, कार्ड, बिल, कैलकुलेटर, दरें, बचत और सहायता में मदद कर सकता हूँ।"),
]
OFFLINE = {"English": 0, "Hinglish": 1, "Hindi": 2}
FALLBACK = ("I can only answer basic questions right now because full AI chat is not switched on yet. The website owner can switch it on by adding an AI key. Until then, ask me about transfers, cards, deposits, bills or loans.",
            "Abhi main sirf basic sawaal samajhta hu kyunki full AI chat on nahi hui hai. Website owner AI key daal kar ise on kar sakta hai. Tab tak transfer, card, deposit, bill ya loan ke baare me poochiye.",
            "अभी मैं सिर्फ़ सामान्य सवाल समझता हूँ क्योंकि पूरा AI चैट चालू नहीं है। वेबसाइट owner AI key डालकर इसे चालू कर सकता है। तब तक ट्रांसफ़र, कार्ड, जमा, बिल या लोन के बारे में पूछिए।")
SWITCHED = ("Sure, I will reply in English.", "Theek hai, ab main Hinglish me baat karunga.", "ठीक है, अब मैं हिंदी में बात करूँगा।")

BUSY = ("I could not get an AI answer just now. Please try again in a minute, or ask it another way.",
        "Abhi AI se jawab nahi mil paya. Ek minute baad ya dusre tarike se poochiye.",
        "अभी AI से उत्तर नहीं मिल पाया। एक मिनट बाद या दूसरे तरीके से पूछिए।")

def ai_key():
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")

def post_json(url, payload, headers, timeout):
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"content-type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def why(e):
    try:
        return "%s %s" % (e.code, json.load(e)["error"]["message"])
    except Exception:
        return str(e)

def llm(system, turns, max_tokens=1000, timeout=14, errors=None):
    """turns = [(is_user, text), ...]. Returns text or None."""
    g_key, a_key = os.environ.get("GEMINI_API_KEY"), os.environ.get("ANTHROPIC_API_KEY")
    try:
        if g_key:
            payload = {"systemInstruction": {"parts": [{"text": system}]},
                       "contents": [{"role": "user" if u else "model", "parts": [{"text": t}]} for u, t in turns]}
            for model in [os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite", "gemini-flash-latest"]:
                try:
                    j = post_json("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model,
                                  payload, {"x-goog-api-key": g_key}, timeout)
                    return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]
                                   if not p.get("thought")).strip() or None
                except Exception as e:
                    reason = why(e)[:220]
                    app.logger.warning("Gemini %s error: %s", model, reason)
                    if errors is not None:
                        errors.append("%s: %s" % (model, reason))
        if a_key:
            j = post_json("https://api.anthropic.com/v1/messages",
                          {"model": os.environ.get("AI_MODEL", "claude-haiku-5-5"), "max_tokens": max_tokens, "system": system,
                           "messages": [{"role": "user" if u else "assistant", "content": t} for u, t in turns]},
                          {"x-api-key": a_key, "anthropic-version": "2023-06-01"}, timeout)
            return "".join(p.get("text", "") for p in j["content"] if p.get("type") == "text").strip() or None
    except Exception as e:
        reason = why(e)[:220]
        app.logger.warning("AI error: %s", reason)
        if errors is not None:
            errors.append(reason)
    return None

def ask_ai(msg, lang, ai_only=False, history=()):
    known = [dict(r) for r in q("SELECT question,answer FROM knowledge ORDER BY id DESC LIMIT 50").fetchall()]
    for k in [] if ai_only else known:  # owner-taught answers win
        w = words_of(k["question"])
        if w and len(w & words_of(msg)) / len(w) >= 0.75 and len(words_of(msg)) <= len(w) + 5:  # not inside a long unrelated question
            return k["answer"], False
    if not ai_only and (lang in OFFLINE or not ai_key()):
        reply = owner_answer(msg, OFFLINE.get(lang, 0), not ai_key() or not history)
        if reply:
            return reply, False
    if ai_key():
        system = (
            "You are NEXA AI, an all-round assistant built into NEXA 2050, an educational DEMO bank with no real money. "
            "Talk like a friendly modern chat assistant: natural, warm and human. Reply to greetings and small talk such as hi or hru "
            "casually and briefly, ask how they are, and do not list features unless asked. "
            "Banking comes first: for anything about this site or about money, answer with extra care and point to the right screen. "
            "The owner of this website, NEXA 2050, is " + OWNER + ". If anyone asks who owns, runs or made this website, bank or you, "
            "say the owner is " + OWNER + ". "
            "Answer questions on any subject, including school and exam questions: solve them step by step, explain ideas with "
            "examples, and make notes or practice questions when asked. Never say you can only help with banking. "
            "You also help fully with anything else: studies, maths, science, coding, writing, translation, ideas, health basics, "
            "travel, cooking, general knowledge and casual chat. Do not steer unrelated questions back to banking. "
            "Answer simple questions briefly and give complete, step-by-step answers when the task needs it. "
            "The chat shows plain text only, so do not use markdown symbols such as ** or #. Use short lines, numbers or • for lists. "
            "You cannot browse the internet: say so when asked for today's news, weather, scores or prices. "
            "You cannot see this customer's account or move money. "
            "Site features: dashboard, 100+ services, deposit, withdraw, transfer by the receiver's 4-digit code plus your own secret PIN, "
            "demo bills and recharges with card cashback, savings goals, six royal cards, card freeze, QR, history CSV, "
            "EMI and SIP calculators, gold, silver and currency rates on the Insights page, support requests, "
            "recovery code for a forgotten password. "
            "Today is " + datetime.now(IST).strftime("%A, %d %B %Y") + " in India. "
            "Always reply in " + lang + ", whatever language the customer types, unless they ask you to change it. "
            "Never ask for passwords, PINs, OTPs or real bank details. "
            "Owner-provided facts: " + json.dumps(known, ensure_ascii=False)[:4000])
        turns = list(history) + [(True, msg)]
        while turns and not turns[0][0]:
            turns.pop(0)
        answer = llm(system, turns, 2000, 25)
        if answer:
            return answer, False
    if ai_only:
        return None, True
    i = OFFLINE.get(lang, 0)
    reply = small_talk(msg, i)
    if reply:
        return reply, False
    low = msg.lower()
    best, score = None, 0
    for keys, *answers in INTENTS:
        hits = sum(len(k) for k in keys
                   if (re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", low) if k.isascii() else k in low))
        if hits > score:
            best, score = answers, hits
    if best:
        return best[i], False
    return (BUSY if ai_key() else FALLBACK)[i], True

@app.post("/api/chat")
def chat():
    limit("chat", 30, 300)
    d = body()
    msg = text(d, "message", 1, 2000)
    lang = d.get("lang") if d.get("lang") in LANG_NAMES.values() else "English"
    wanted = asked_language(msg, loose=not ai_key())
    if wanted:
        lang = wanted
        if not ai_key() and lang not in OFFLINE:
            return jsonify(reply="Full %s chat needs an AI key to be added by the owner. I can reply in English, Hindi or Hinglish for now." % lang,
                           escalate=False, lang="English")
        explain = ai_key() and d.get("history") and re.search("batao|bataiye|samjha|बताओ|बताइए|समझा", msg.lower())
        if len(msg.split()) <= 6 and not explain:  # "hindi me samjhao" means: explain the last answer
            reply = SWITCHED[OFFLINE[lang]] if lang in OFFLINE else llm(
                "Confirm in one short sentence, written in %s, that you will now chat in %s." % (lang, lang), [(True, msg)])
            return jsonify(reply=reply or "OK, %s." % lang, escalate=False, lang=lang)
    history = [(bool(h.get("me")), str(h.get("t", ""))[:1500]) for h in (d.get("history") or [])[-8:] if isinstance(h, dict) and h.get("t")]
    reply, escalate = ask_ai(msg, lang, history=history)
    return jsonify(reply=reply, escalate=escalate, lang=lang)

@app.get("/api/qr.svg")
@user_only
def qr():
    img = qrcode.make(request.host_url + "?pay=" + (g.user["code"] or ""),
                      image_factory=qrcode.image.svg.SvgPathFillImage)
    return Response(img.to_string(), mimetype="image/svg+xml")

def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "nexa/1.0"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.load(r)

@app.get("/api/market")
def market():
    if time.time() - CACHE.get("at", 0) > 600:
        data = {"fx": {}, "metals": {}}
        try:
            rates = fetch_json("https://open.er-api.com/v6/latest/USD")["rates"]
            data["fx"] = {c: rates["INR"] / rates[c] for c in ("USD", "EUR", "GBP", "AED", "JPY", "SGD", "CAD", "AUD", "CHF", "CNY", "SAR", "NPR", "BDT", "LKR")}
            for sym, label, grams in (("XAU", "Gold 10g", 10), ("XAG", "Silver 1kg", 1000), ("XPT", "Platinum 10g", 10)):
                price = fetch_json("https://api.gold-api.com/price/" + sym)["price"]
                data["metals"][label] = price / 31.1035 * grams * rates["INR"]
        except Exception as e:
            app.logger.warning("market error: %s", e)
        CACHE.update(at=time.time() - (0 if data["metals"] else 540), data=data)
    return jsonify(CACHE["data"])

@app.post("/api/admin/login")
def admin_login():
    limit("admin", 10, 600)
    d = body()
    uid, pw = str(d.get("userid", "")).strip().lower(), str(d.get("password", ""))
    row = None
    if uid in ("", "admin"):  # main admin: the password set on the server
        real = os.environ.get("ADMIN_PASSWORD", "")
        if len(real) < 10:
            raise Bad("Set ADMIN_PASSWORD (10+ characters) on the server first.", 503)
        if not secrets.compare_digest(pw.encode(), real.encode()):
            raise Bad("Wrong user ID or password.", 401)
        if setting("main_admin_off") == "1":
            raise Bad("The owner has switched off the main admin login.", 403)
    else:  # admins added by the owner
        row = q("SELECT * FROM admins WHERE userid=?", uid).fetchone()
        if not row or not check_password_hash(row["password"], pw):
            raise Bad("Wrong user ID or password.", 401)
        if not row["active"]:
            raise Bad("The owner has switched off your admin access.", 403)
    if setting("admin_off") == "1":
        raise Bad("The owner has switched off the admin panel.", 403)
    session.clear(); session["admin"] = True
    if row:
        session["aid"], session["astamp"], session["auid"] = row["id"], row["stamp"], row["userid"]
        q("UPDATE admins SET last_login=? WHERE id=?", now(), row["id"]); log("admin:" + row["userid"], "login")
    log(actor(), "login"); db().commit()
    return jsonify(ok=True)

@app.get("/api/admin/data")
@admin_only
def admin_data():
    rows = lambda s: [dict(r) for r in q(s).fetchall()]
    one = lambda s: int(q(s).fetchone()["n"])
    users = rows("SELECT id,username,name,email,code,acct,card,balance,blocked,admin_freeze,seen FROM users ORDER BY id DESC LIMIT 100")
    for u in users:
        u["online"] = time.time() - u.pop("seen") < 75
    me = {"role": "owner", "name": "Owner " + OWNER} if session.get("owner") else {"role": "main", "name": "Main admin"}
    if session.get("aid"):
        me = {"role": "staff", "name": q("SELECT name FROM admins WHERE id=?", session["aid"]).fetchone()["name"]}
    return jsonify(
        me=me,
        stats={"users": one("SELECT COUNT(*) AS n FROM users"), "tx": one("SELECT COUNT(*) AS n FROM tx"),
               "balance": one("SELECT COALESCE(SUM(balance),0) AS n FROM users")},
        users=users,
        tx=rows("SELECT t.id,t.kind,t.amount,t.category,t.note,t.created,u.username FROM tx t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC LIMIT 100"),
        announcement=setting("announcement"), knowledge=rows("SELECT * FROM knowledge ORDER BY id DESC"),
        requests=rows("SELECT r.*,u.username FROM requests r JOIN users u ON u.id=r.user_id ORDER BY r.id DESC LIMIT 60"),
        tickets=rows("SELECT t.*,u.username FROM tickets t LEFT JOIN users u ON u.id=t.user_id ORDER BY t.id DESC LIMIT 50"),
        logs=rows("SELECT * FROM logs %s ORDER BY id DESC LIMIT 60" % ("" if session.get("owner") else "WHERE actor<>'owner'")),
        flags={k: setting(k) == "1" for k in ("maintenance", "signup_off", "login_off")})

@app.post("/api/admin/suggest")
@admin_only
def admin_suggest():
    t = q("SELECT t.message,COALESCE(u.frozen,0) AS frozen,COALESCE(u.blocked,0) AS blocked,COALESCE(u.balance,0) AS balance "
          "FROM tickets t LEFT JOIN users u ON u.id=t.user_id WHERE t.id=?",
          int(body().get("id") or 0)).fetchone()
    if not t:
        raise Bad("Ticket not found")
    facts = "card frozen: %s, account blocked: %s, balance: %.2f demo rupees" % (
        "yes" if t["frozen"] else "no", "yes" if t["blocked"] else "no", t["balance"] / 100)
    reply = None
    if ai_key():
        reply = ask_ai("Write a short, polite support reply in the customer's language. Account facts: %s. Customer wrote: %s"
                       % (facts, t["message"]), "the customer's language", ai_only=True)[0]
    if reply:
        return jsonify(reply=str(reply)[:500], source="AI")
    if t["blocked"]:
        reply = "Your account is currently blocked. Our team is reviewing it and will update you here."
    elif t["frozen"]:
        reply = "Your card is frozen, so outgoing payments are stopped. Open Card and unfreeze it, then try again."
    else:
        reply = "We checked your account: it is active and your card is not frozen. Please try once more and share the exact message you see."
    return jsonify(reply=reply, source="Smart template")

@app.post("/api/admin/aitest")
@admin_only
def admin_aitest():
    limit("aitest", 6, 300)
    if not ai_key():
        return jsonify(ok=False, message="Full AI is OFF: no key found. Add GEMINI_API_KEY in Render under Environment, save, and wait for the new deploy.")
    errors = []
    reply = llm("Answer in one short sentence.", [(True, "What is the capital of France?")], 200, 20, errors)
    if reply:
        return jsonify(ok=True, message="Full AI is ON. Test question: capital of France. Answer: " + reply[:200])
    return jsonify(ok=False, message="A key is set but the AI did not answer. Reason: " + (" | ".join(errors) or "empty answer"))

@app.post("/api/owner/login")
def owner_login():
    limit("owner", 5, 600)
    real = os.environ.get("OWNER_PASSWORD", "")
    if len(real) < 10 or real == os.environ.get("ADMIN_PASSWORD"):
        raise Bad("Set OWNER_PASSWORD on the server first: 10+ characters, different from the admin password.", 503)
    if not secrets.compare_digest(str(body().get("password", "")).encode(), real.encode()):
        raise Bad("Wrong owner password.", 401)
    session.clear(); session["admin"] = session["owner"] = True
    log("owner", "login"); db().commit()
    return jsonify(ok=True)

@app.get("/api/owner/report")
@owner_only
def owner_report():
    def rows(sql, *a):
        out = [dict(r) for r in q(sql, *a).fetchall()]
        for r in out:  # PostgreSQL returns sums as Decimal
            for k in ("total", "users", "blocked", "frozen", "balance", "n"):
                if k in r:
                    r[k] = int(r[k])
        return out
    since = (datetime.now(IST) - timedelta(days=13)).strftime("%Y-%m-%d")
    totals = rows("SELECT COUNT(*) AS users, COALESCE(SUM(blocked),0) AS blocked, "
                  "COALESCE(SUM(CASE WHEN blocked=0 THEN admin_freeze ELSE 0 END),0) AS frozen, "
                  "COALESCE(SUM(balance),0) AS balance FROM users")[0]
    return jsonify(
        **totals,
        cats=rows("SELECT category, kind, COUNT(*) AS n, SUM(amount) AS total FROM tx WHERE status='success' "
                  "GROUP BY category, kind ORDER BY total DESC"),
        days=rows("SELECT substr(created,1,10) AS day, kind, SUM(amount) AS total FROM tx "
                  "WHERE status='success' AND created>=? GROUP BY 1, 2 ORDER BY 1", since),
        top=rows("SELECT name, code, balance FROM users ORDER BY balance DESC LIMIT 5"),
        logs=rows("SELECT * FROM logs WHERE actor=? OR actor LIKE ? ORDER BY id DESC LIMIT 30", "admin", "admin:%"),
        admins=rows("SELECT id,name,userid,active,created,last_login FROM admins ORDER BY id"),
        credential_events=rows("SELECT * FROM credential_events ORDER BY id DESC LIMIT 100"),
        security_events=rows("SELECT s.id,s.user_id,u.username,s.event,s.detail,s.created FROM security_events s LEFT JOIN users u ON u.id=s.user_id ORDER BY s.id DESC LIMIT 100"),
        main_admin_off=setting("main_admin_off") == "1",
        admin_off=setting("admin_off") == "1")

@app.post("/api/owner/admin")
@owner_only
def owner_admin():
    off = "1" if body().get("off") else "0"
    put("admin_off", off)
    log("owner", "admin panel " + ("off" if off == "1" else "on")); db().commit()
    return jsonify(ok=True)

def admin_password(d):
    pw = str(d.get("password", ""))
    if not 8 <= len(pw) <= 64:
        raise Bad("Password must be 8 to 64 characters.")
    if pw in (os.environ.get("ADMIN_PASSWORD"), os.environ.get("OWNER_PASSWORD")):
        raise Bad("Choose a password that is different from the server passwords.")
    return generate_password_hash(pw)

@app.post("/api/owner/admins")
@owner_only
def owner_admins():
    d = body()
    a = d.get("action")
    if a == "add":
        name = text(d, "name", 2, 40)
        uid = str(d.get("userid", "")).strip().lower()
        if not re.fullmatch(r"[a-z0-9_.-]{3,20}", uid) or uid in ("admin", "owner"):
            raise Bad("User ID must be 3 to 20 letters, numbers, . _ or - (not admin or owner).")
        hashed = admin_password(d)
        if q("SELECT 1 FROM admins WHERE userid=?", uid).fetchone():
            raise Bad("This user ID is already taken.")
        if int(q("SELECT COUNT(*) AS n FROM admins").fetchone()["n"]) >= 20:
            raise Bad("You can keep up to 20 admins. Delete one first.")
        q("INSERT INTO admins(name,userid,password,stamp,created) VALUES(?,?,?,?,?)",
          name, uid, hashed, secrets.token_hex(8), now())
        credential_event("admin", q("SELECT id FROM admins WHERE userid=?", uid).fetchone()["id"], uid, "password created", "owner")
        done = "added admin " + uid
    elif a == "reset_customer":
        uid = int(d.get("id") or 0)
        u = q("SELECT id,username FROM users WHERE id=?", uid).fetchone()
        if not u: raise Bad("Customer not found.", 404)
        temp = secrets.token_urlsafe(12)
        q("UPDATE users SET pw=? WHERE id=?", generate_password_hash(temp), uid)
        credential_event("customer", uid, u["username"], "owner password reset", "owner")
        security_event(uid, "password reset", "Owner-issued temporary password")
        log("owner", "reset customer password for " + u["username"])
        db().commit()
        return jsonify(ok=True, temporary_password=temp, username=u["username"], message="Temporary password shown once. Ask the customer to change it after login.")
    elif a == "main":
        off = "1" if d.get("off") else "0"
        put("main_admin_off", off)
        done = "main admin login " + ("off" if off == "1" else "on")
    elif a in ("toggle", "password", "delete"):
        r = q("SELECT * FROM admins WHERE id=?", int(d.get("id") or 0)).fetchone()
        if not r:
            raise Bad("Admin not found.")
        if a == "toggle":  # a new stamp logs that admin out everywhere
            q("UPDATE admins SET active=1-active, stamp=? WHERE id=?", secrets.token_hex(8), r["id"])
            done = ("switched off admin " if r["active"] else "switched on admin ") + r["userid"]
        elif a == "password":
            q("UPDATE admins SET password=?, stamp=? WHERE id=?", admin_password(d), secrets.token_hex(8), r["id"])
            credential_event("admin", r["id"], r["userid"], "password reset", "owner")
            done = "new password for admin " + r["userid"]
        else:
            q("DELETE FROM admins WHERE id=?", r["id"])
            done = "deleted admin " + r["userid"]
    else:
        raise Bad("Unknown action")
    log("owner", done); db().commit()
    return jsonify(ok=True)

@app.get("/owner")
def owner_page():
    return render_template("admin.html")

@app.get("/admin")
def admin_page():
    return render_template("admin.html")

@app.get("/api/admin/backup")
@admin_only
def backup():
    if session.get("aid"):
        raise Bad("Only the owner or the main admin can download the backup.", 403)
    data = {t: [dict(r) for r in q("SELECT * FROM " + t).fetchall()]
            for t in ("users", "tx", "goals", "requests", "tickets", "knowledge", "settings", "logs", "admins", "credential_events", "security_events")}
    for u in data["users"]:
        for secret in ("pw", "pin", "recovery"):
            u.pop(secret)
    for a in data["admins"]:
        for secret in ("password", "stamp"):
            a.pop(secret, None)
    return Response(json.dumps(data, ensure_ascii=False), mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=nexa-backup.json"})

@app.post("/api/admin/action")
@admin_only
def admin_action():
    d = body()
    a = d.get("action")
    if a == "block":
        q("UPDATE users SET blocked=1-blocked WHERE id=?", int(d.get("id") or 0))
    elif a == "freeze":
        q("UPDATE users SET admin_freeze=1-admin_freeze WHERE id=?", int(d.get("id") or 0))
    elif a == "request" and d.get("status") in ("approved", "rejected"):
        q("UPDATE requests SET status=? WHERE id=?", d["status"], int(d.get("id") or 0))
    elif a == "toggle" and d.get("key") in ("maintenance", "signup_off", "login_off"):
        put(d["key"], "1" if d.get("on") else "0")
    elif a == "announce":
        put("announcement", str(d.get("message", ""))[:200])
    elif a == "reply":
        q("UPDATE tickets SET reply=? WHERE id=?", text(d, "reply", 1, 500), int(d.get("id") or 0))
    elif a == "teach":
        q("INSERT INTO knowledge(question,answer) VALUES(?,?)", text(d, "question", 3, 200), text(d, "answer", 1, 500))
    elif a == "forget":
        q("DELETE FROM knowledge WHERE id=?", int(d.get("id") or 0))
    elif a == "send":
        r = q("SELECT id FROM users WHERE code=?", str(d.get("to", "")).strip()).fetchone()
        if not r:
            raise Bad("Account not found.")
        amount = money(d)
        credit(r["id"], amount)
        record(r["id"], "credit", amount, "Transfer", "From NEXA Admin (demo)")
    else:
        raise Bad("Unknown action")
    log(actor(), a); db().commit()
    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
