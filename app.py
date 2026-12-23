"""NEXA 2050 - educational demo bank. No real money."""
import csv, io, json, os, re, secrets, sqlite3, threading, time, urllib.request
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
    PERMANENT_SESSION_LIFETIME=timedelta(hours=2), MAX_CONTENT_LENGTH=32 * 1024)
DB = os.environ.get("DB_PATH", "nexa2.db")
PG = os.environ.get("DATABASE_URL")  # optional permanent PostgreSQL (Neon)
if PG:
    import psycopg
    from psycopg.rows import dict_row
THEMES = ("heritage", "luxury", "infinity", "elite", "diamond", "platinum")
CACHE = {}
IST = timezone(timedelta(hours=5, minutes=30))
LIMIT = 100_000_000_000  # paise: 100 crore demo rupees per transaction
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
CREATE TABLE IF NOT EXISTS logs(id {ID}, actor TEXT, action TEXT, created TEXT)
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
    c.close()

init()

def q(sql, *a):
    return db().execute(sql.replace("?", "%s") if PG else sql, a)

def setting(k, default=""):
    r = q("SELECT v FROM settings WHERE k=?", k).fetchone()
    return r["v"] if r else default

def log(actor, action):
    q("INSERT INTO logs(actor,action,created) VALUES(?,?,?)", actor, action, now())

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
        raise Bad("Bahut zyada koshish. Thodi der baad try karo.", 429)
    HITS[key].append(t)

def body():
    d = request.get_json(silent=True)
    return d if isinstance(d, dict) else {}

def text(d, key, lo=1, hi=80):
    v = str(d.get(key, "")).strip()
    if not lo <= len(v) <= hi:
        raise Bad(f"{key}: {lo} se {hi} characters chahiye")
    return v

def money(d, key="amount"):
    try:
        v = round(float(d.get(key)) * 100)
    except (TypeError, ValueError, OverflowError):
        raise Bad("Sahi amount daalo")
    if not 0 < v <= LIMIT:
        raise Bad("Amount 0.01 se 1,00,000 ke beech ho")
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
            raise Bad("Pehle login karo", 401)
        if setting("maintenance") == "1":
            raise Bad("Maintenance chal raha hai", 503)
        g.user = u
        return f(*a, **k)
    return w

def admin_only(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"):
            raise Bad("Admin access chahiye", 403)
        return f(*a, **k)
    return w

def record(uid, kind, amount, category, note):
    q("INSERT INTO tx(user_id,kind,amount,category,note,created) VALUES(?,?,?,?,?,?)",
      uid, kind, amount, category, note, now())

def check_pin(u, pin):
    limit("pin%s" % u["id"], 5, 300)
    if not check_password_hash(u["pin"], str(pin)):
        raise Bad("Galat 4-digit PIN")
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

def debit(u, amount):
    if u["frozen"]:
        raise Bad("Card frozen hai. Pehle unfreeze karo.")
    # single conditional update: balance can never go negative
    if q("UPDATE users SET balance=balance-? WHERE id=? AND balance>=?", amount, u["id"], amount).rowcount != 1:
        raise Bad("Balance kam hai")

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/state")
def state():
    out = {"maintenance": setting("maintenance") == "1", "announcement": setting("announcement"),
           "signup_off": setting("signup_off") == "1", "admin": bool(session.get("admin")), "user": None}
    u = q("SELECT * FROM users WHERE id=?", session.get("uid")).fetchone()
    if u and not u["blocked"] and not out["maintenance"] and setting("login_off") != "1":
        uid = u["id"]
        q("UPDATE users SET seen=? WHERE id=?", int(time.time()), uid)
        db().commit()
        rows = lambda s: [dict(r) for r in q(s, uid).fetchall()]
        out.update(
            user={k: u[k] for k in ("username", "name", "acct", "card", "balance", "frozen", "theme")},
            tx=rows("SELECT * FROM tx WHERE user_id=? ORDER BY id DESC LIMIT 100"),
            goals=rows("SELECT * FROM goals WHERE user_id=? ORDER BY id"),
            tickets=rows("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC LIMIT 20"))
    return jsonify(out)

@app.post("/api/signup")
def signup():
    limit("signup", 5, 600)
    if setting("maintenance") == "1" or setting("signup_off") == "1":
        raise Bad("Naye signup abhi band hain", 503)
    d = body()
    username = text(d, "username", 3, 20).lower()
    if not re.fullmatch(r"[a-z0-9_]+", username):
        raise Bad("Username me sirf letters, numbers, _")
    name, pw, pin = text(d, "name", 2, 40), str(d.get("password", "")), str(d.get("pin", ""))
    if not 8 <= len(pw) <= 100:
        raise Bad("Password kam se kam 8 characters")
    if not re.fullmatch(r"[0-9]{4}", pin):
        raise Bad("PIN 4 digit ka ho")
    theme = d.get("theme") if d.get("theme") in THEMES else "heritage"
    if q("SELECT 1 FROM users WHERE username=?", username).fetchone():
        raise Bad("Username pehle se liya hua hai")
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
    record(uid, "credit", 2_500_000, "Bonus", "Welcome demo balance")
    log(username, "signup")
    db().commit()
    session.clear(); session.permanent = True; session["uid"] = uid
    send_mail("NEXA: naya demo signup", username)
    return jsonify(ok=True, recovery=code)

@app.post("/api/forgot")
def forgot():
    limit("forgot", 5, 600)
    d = body()
    u = q("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip().lower()).fetchone()
    new = str(d.get("password", ""))
    if not u or not check_password_hash(u["recovery"], str(d.get("code", "")).strip().upper()):
        raise Bad("Username ya recovery code galat")
    if not 8 <= len(new) <= 100:
        raise Bad("Naya password kam se kam 8 characters")
    q("UPDATE users SET pw=? WHERE id=?", generate_password_hash(new), u["id"])
    log(u["username"], "password reset"); db().commit()
    return jsonify(ok=True)

@app.post("/api/login")
def login():
    limit("login", 8, 300)
    if setting("login_off") == "1":
        raise Bad("Customer login abhi band hai", 503)
    d = body()
    u = q("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip().lower()).fetchone()
    if not u or not check_password_hash(u["pw"], str(d.get("password", ""))):
        raise Bad("Username ya password galat", 401)
    if u["blocked"]:
        raise Bad("Account blocked hai", 403)
    session.clear(); session.permanent = True; session["uid"] = u["id"]
    log(u["username"], "login"); db().commit()
    return jsonify(ok=True)

@app.post("/api/logout")
def logout():
    if session.get("admin"):
        log("admin", "logout")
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
    if action == "deposit":
        q("UPDATE users SET balance=balance+? WHERE id=?", amount, u["id"])
        record(u["id"], "credit", amount, "Deposit", "Demo deposit")
    elif action == "withdraw":
        debit(u, amount)
        record(u["id"], "debit", amount, "Cash", "Demo withdrawal")
    elif action == "transfer":
        r = q("SELECT * FROM users WHERE acct=? AND blocked=0", str(d.get("to", "")).strip().upper()).fetchone()
        if not r or r["id"] == u["id"]:
            raise Bad("Receiver account nahi mila")
        check_pin(u, d.get("pin", ""))
        debit(u, amount)
        q("UPDATE users SET balance=balance+? WHERE id=?", amount, r["id"])
        record(u["id"], "debit", amount, "Transfer", "To " + r["name"])
        record(r["id"], "credit", amount, "Transfer", "From " + u["name"])
    elif action == "bill":
        kind = d.get("bill")
        if kind not in ("Electricity", "Mobile", "Water", "Internet", "Gas"):
            raise Bad("Bill type chuno")
        debit(u, amount)
        record(u["id"], "debit", amount, "Bills", kind + " bill (demo)")
    else:
        raise Bad("Unknown action", 404)
    db().commit()
    return jsonify(ok=True)

@app.post("/api/goal")
@user_only
def goal():
    d, u = body(), g.user
    if d.get("id"):
        gl = q("SELECT * FROM goals WHERE id=? AND user_id=?", str(d["id"]), u["id"]).fetchone()
        if not gl:
            raise Bad("Goal nahi mila", 404)
        if d.get("delete"):
            # delete first so a double click cannot refund twice
            gone = q("DELETE FROM goals WHERE id=? RETURNING saved", gl["id"]).fetchall()
            if gone and gone[0]["saved"]:
                q("UPDATE users SET balance=balance+? WHERE id=?", gone[0]["saved"], u["id"])
                record(u["id"], "credit", gone[0]["saved"], "Savings", "Goal closed: " + gl["title"])
        else:
            amount = money(d)
            debit(u, amount)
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
        raise Bad("Purana password galat")
    if not 8 <= len(new) <= 100:
        raise Bad("Naya password kam se kam 8 characters")
    q("UPDATE users SET pw=? WHERE id=?", generate_password_hash(new), g.user["id"])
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

FAQ = [
    (("transfer", "send", "bhej"), "Move Money tab me Transfer kholo, receiver ka NX account number aur amount daalo."),
    (("deposit", "add money", "jama"), "Move Money me Deposit chuno. Ye sirf demo paisa hai."),
    (("withdraw", "nikal"), "Move Money me Withdraw chuno. Balance se zyada nahi nikal sakte."),
    (("freeze", "card", "block"), "Card tab me Freeze dabao. Frozen hone par paisa bahar nahi jayega."),
    (("goal", "saving", "bachat"), "Goals tab me target banao aur thoda thoda paisa add karo."),
    (("password",), "Settings tab se password badlo. Kisi ko password mat batao."),
    (("statement", "history", "download"), "History tab me search aur CSV download hai."),
    (("loan", "emi"), "Tools tab me EMI calculator hai. Asli loan yahan nahi milta."),
]

def words_of(t):
    return set(re.findall(r"\w+", t.lower()))

def ask_ai(msg, lang):
    known = [dict(r) for r in q("SELECT question,answer FROM knowledge ORDER BY id DESC LIMIT 50").fetchall()]
    for k in known:  # owner-taught answers win
        w = words_of(k["question"])
        if w and len(w & words_of(msg)) / len(w) >= 0.75:
            return k["answer"], False
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        system = ("You are the help assistant of NEXA 2050, an educational DEMO bank with no real money. "
                  "Features: My Account insights, Explore Services, deposit, withdraw, PIN transfer by NX account "
                  "number, demo bills, savings goals, six royal card themes, freeze, QR, history CSV, EMI and SIP "
                  "calculators, gold/silver/currency rates, support tickets, recovery code for forgotten password. "
                  "Reply briefly in " + lang + ". Never ask for passwords, PINs, OTPs or real bank details. "
                  "Owner-provided facts: " + json.dumps(known, ensure_ascii=False)[:4000])
        payload = {"model": os.environ.get("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 1000,
                   "system": system, "messages": [{"role": "user", "content": msg}]}
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(payload).encode(),
                                     {"x-api-key": key, "anthropic-version": "2023-06-01",
                                      "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                parts = json.load(r)["content"]
            answer = "".join(p.get("text", "") for p in parts if p.get("type") == "text")
            if answer:
                return answer, False
        except Exception as e:
            app.logger.warning("AI error: %s", e)
    low = msg.lower()
    for keys, answer in FAQ:
        if any(w in low for w in keys):
            return answer, False
    return "Iska pakka jawab mere paas nahi hai. Aap ise owner ko bhej sakte ho.", True

@app.post("/api/chat")
def chat():
    limit("chat", 15, 300)
    d = body()
    lang = d.get("lang") if d.get("lang") in ("English", "Hindi", "Hinglish", "Punjabi") else "Hinglish"
    reply, escalate = ask_ai(text(d, "message", 1, 400), lang)
    return jsonify(reply=reply, escalate=escalate)

@app.get("/api/qr.svg")
@user_only
def qr():
    img = qrcode.make(f"NEXA 2050 DEMO (not a real bank)\nName: {g.user['name']}\nAccount: {g.user['acct']}",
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
            data["fx"] = {c: rates["INR"] / rates[c] for c in ("USD", "EUR", "GBP", "AED", "JPY", "SGD")}
            for sym, label, grams in (("XAU", "Gold 10g", 10), ("XAG", "Silver 1kg", 1000), ("XPT", "Platinum 10g", 10)):
                price = fetch_json("https://api.gold-api.com/price/" + sym)["price"]
                data["metals"][label] = price / 31.1035 * grams * rates["INR"]
        except Exception as e:
            app.logger.warning("market error: %s", e)
        CACHE.update(at=time.time() - (0 if data["metals"] else 540), data=data)
    return jsonify(CACHE["data"])

@app.post("/api/admin/login")
def admin_login():
    limit("admin", 5, 600)
    real = os.environ.get("ADMIN_PASSWORD", "")
    if len(real) < 10:
        raise Bad("Server par ADMIN_PASSWORD (10+ characters) set karo", 503)
    if not secrets.compare_digest(str(body().get("password", "")).encode(), real.encode()):
        raise Bad("Galat admin password", 401)
    session.clear(); session["admin"] = True
    log("admin", "login"); db().commit()
    return jsonify(ok=True)

@app.get("/api/admin/data")
@admin_only
def admin_data():
    rows = lambda s: [dict(r) for r in q(s).fetchall()]
    one = lambda s: int(q(s).fetchone()["n"])
    users = rows("SELECT id,username,name,acct,balance,blocked,seen FROM users ORDER BY id DESC LIMIT 100")
    for u in users:
        u["online"] = time.time() - u.pop("seen") < 75
    return jsonify(
        stats={"users": one("SELECT COUNT(*) AS n FROM users"), "tx": one("SELECT COUNT(*) AS n FROM tx"),
               "balance": one("SELECT COALESCE(SUM(balance),0) AS n FROM users")},
        users=users, knowledge=rows("SELECT * FROM knowledge ORDER BY id DESC"),
        tickets=rows("SELECT t.*,u.username FROM tickets t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC LIMIT 50"),
        logs=rows("SELECT * FROM logs ORDER BY id DESC LIMIT 60"),
        flags={k: setting(k) == "1" for k in ("maintenance", "signup_off", "login_off")})

@app.get("/api/admin/backup")
@admin_only
def backup():
    data = {t: [dict(r) for r in q("SELECT * FROM " + t).fetchall()]
            for t in ("users", "tx", "goals", "tickets", "knowledge", "settings", "logs")}
    for u in data["users"]:
        for secret in ("pw", "pin", "recovery"):
            u.pop(secret)
    return Response(json.dumps(data, ensure_ascii=False), mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=nexa-backup.json"})

@app.post("/api/admin/action")
@admin_only
def admin_action():
    d = body()
    a = d.get("action")
    def put(k, v):
        q("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, v)
    if a == "block":
        q("UPDATE users SET blocked=1-blocked WHERE id=?", int(d.get("id") or 0))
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
        r = q("SELECT id FROM users WHERE acct=?", str(d.get("to", "")).strip().upper()).fetchone()
        if not r:
            raise Bad("Account nahi mila")
        amount = money(d)
        q("UPDATE users SET balance=balance+? WHERE id=?", amount, r["id"])
        record(r["id"], "credit", amount, "Transfer", "From NEXA Admin (demo)")
    else:
        raise Bad("Unknown action")
    log("admin", a); db().commit()
    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
