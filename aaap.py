"""JobConnect - nearby jobs for unskilled and semi-skilled workers.
Run:  pip install flask   then   python app.py   ->  http://127.0.0.1:5000
Demo employer: phone 9999999999, password demo123
"""
import os, sys, sqlite3
from contextlib import closing
from functools import wraps
from flask import Flask, request, session, redirect, url_for, render_template, flash, g
from jinja2 import DictLoader
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jobconnect.db")
SKILLS = ["Helper", "Mason", "Electrician", "Plumber", "Painter", "Carpenter", "Driver", "Cook", "Farm work", "Other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, phone TEXT UNIQUE, pw TEXT, role TEXT, skill TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, employer_id INTEGER, title TEXT, skill TEXT, wage INTEGER,
  place TEXT, descr TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, job_id INTEGER, worker_id INTEGER, UNIQUE(job_id, worker_id));
"""

# ---- Languages (English / Kannada / Hindi). Missing keys fall back to English. Please proofread. ----
T = {
 "en": dict(title="JobConnect", nearby="Nearby jobs", login="Login", register="Register", logout="Logout",
  post="Post a job", apply="Apply", applied="Applied", wage="Daily wage (₹)", skill="Skill", distance="km away",
  use_loc="Use my location", all="All jobs", dash="My page", name="Name", phone="Mobile number", password="Password",
  role="I am a", worker="Worker", employer="Employer", radius="Within (km)", descr="Details", place="Place name",
  save="Save job", no_jobs="No jobs found. Try a bigger distance.", jtitle="Job title", applicants="Applicants",
  find="Find jobs", lat="Latitude", lng="Longitude", no_apps="Nothing yet."),
 "kn": dict(title="ಜಾಬ್‌ಕನೆಕ್ಟ್", nearby="ಹತ್ತಿರದ ಕೆಲಸಗಳು", login="ಲಾಗಿನ್", register="ನೋಂದಣಿ", logout="ಲಾಗ್ ಔಟ್",
  post="ಕೆಲಸ ಪೋಸ್ಟ್ ಮಾಡಿ", apply="ಅರ್ಜಿ ಹಾಕಿ", applied="ಅರ್ಜಿ ಹಾಕಲಾಗಿದೆ", wage="ದಿನದ ಕೂಲಿ (₹)", skill="ಕೌಶಲ್ಯ",
  distance="ಕಿ.ಮೀ ದೂರ", use_loc="ನನ್ನ ಸ್ಥಳ ಬಳಸಿ", all="ಎಲ್ಲಾ ಕೆಲಸಗಳು", dash="ನನ್ನ ಪುಟ", name="ಹೆಸರು",
  phone="ಮೊಬೈಲ್ ಸಂಖ್ಯೆ", password="ಪಾಸ್‌ವರ್ಡ್", role="ನಾನು", worker="ಕೆಲಸಗಾರ", employer="ಕೆಲಸ ಕೊಡುವವರು",
  radius="ವ್ಯಾಪ್ತಿ (ಕಿ.ಮೀ)", descr="ವಿವರ", place="ಸ್ಥಳದ ಹೆಸರು", save="ಉಳಿಸಿ", no_jobs="ಯಾವುದೇ ಕೆಲಸ ಸಿಗಲಿಲ್ಲ",
  jtitle="ಕೆಲಸದ ಹೆಸರು", applicants="ಅರ್ಜಿದಾರರು", find="ಕೆಲಸ ಹುಡುಕಿ"),
 "hi": dict(title="जॉबकनेक्ट", nearby="आसपास के काम", login="लॉगिन", register="रजिस्टर करें", logout="लॉगआउट",
  post="काम पोस्ट करें", apply="आवेदन करें", applied="आवेदन हो गया", wage="दिन की मजदूरी (₹)", skill="कौशल",
  distance="कि.मी. दूर", use_loc="मेरा स्थान उपयोग करें", all="सभी काम", dash="मेरा पेज", name="नाम",
  phone="मोबाइल नंबर", password="पासवर्ड", role="मैं हूँ", worker="कामगार", employer="काम देने वाला",
  radius="दायरा (कि.मी.)", descr="विवरण", place="जगह का नाम", save="सेव करें", no_jobs="कोई काम नहीं मिला",
  jtitle="काम का नाम", applicants="आवेदक", find="काम खोजें"),
}

ICON = {"Helper": "🧰", "Mason": "🧱", "Electrician": "💡", "Plumber": "🚰", "Painter": "🎨", "Carpenter": "🔨",
        "Driver": "🚚", "Cook": "🍳", "Farm work": "🌾", "Other": "🛠️"}
EXTRA = {
 "en": dict(jobs_nav="Jobs", h_title="Find work", h_hl="near you.", h_find="Find jobs near me", h_hire="I want to hire",
  h_sub="JobConnect links daily-wage and skilled workers with employers around them. Free, simple, in your language.",
  how="How it works", skills_h="Browse by skill", st_jobs="Open jobs", st_workers="Workers", st_emp="Employers", st_apps="Applications",
  s1="Register", s2="Pick a skill", s3="Apply and call", avail="{n} {s} job(s) available", all_avail="{n} job(s) available",
  none="No {s} jobs available right now. Try another skill.", live="Live activity", applied_for="{w} applied for {j}",
  applied_n="applied", login_see="login to see number"),
 "kn": dict(jobs_nav="ಕೆಲಸಗಳು", h_title="ಕೆಲಸ ಹುಡುಕಿ", h_hl="ನಿಮ್ಮ ಹತ್ತಿರವೇ.", h_find="ಹತ್ತಿರದ ಕೆಲಸ ಹುಡುಕಿ", h_hire="ನನಗೆ ಕೆಲಸಗಾರರು ಬೇಕು",
  h_sub="ಜಾಬ್‌ಕನೆಕ್ಟ್ ಕೆಲಸಗಾರರನ್ನು ಹತ್ತಿರದ ಕೆಲಸ ಕೊಡುವವರೊಂದಿಗೆ ಸೇರಿಸುತ್ತದೆ. ಉಚಿತ, ಸರಳ, ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ.",
  how="ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ", skills_h="ಕೌಶಲ್ಯದ ಪ್ರಕಾರ ನೋಡಿ", st_jobs="ಖಾಲಿ ಕೆಲಸಗಳು", st_workers="ಕೆಲಸಗಾರರು", st_emp="ಕೆಲಸ ಕೊಡುವವರು",
  st_apps="ಅರ್ಜಿಗಳು", s1="ನೋಂದಣಿ ಮಾಡಿ", s2="ಕೌಶಲ್ಯ ಆಯ್ಕೆಮಾಡಿ", s3="ಅರ್ಜಿ ಹಾಕಿ, ಕರೆ ಮಾಡಿ", avail="{s}: {n} ಕೆಲಸ ಲಭ್ಯವಿದೆ",
  all_avail="{n} ಕೆಲಸಗಳು ಲಭ್ಯ", none="{s} ಕೆಲಸ ಈಗ ಲಭ್ಯವಿಲ್ಲ. ಬೇರೆ ಕೌಶಲ್ಯ ಆಯ್ಕೆಮಾಡಿ.", live="ಲೈವ್ ಚಟುವಟಿಕೆ",
  applied_for="{w} — {j} ಕೆಲಸಕ್ಕೆ ಅರ್ಜಿ ಹಾಕಿದರು", applied_n="ಅರ್ಜಿ", login_see="ನಂಬರ್ ನೋಡಲು ಲಾಗಿನ್ ಮಾಡಿ"),
 "hi": dict(jobs_nav="काम", h_title="काम खोजें", h_hl="अपने पास ही।", h_find="पास के काम खोजें", h_hire="मुझे कामगार चाहिए",
  h_sub="जॉबकनेक्ट कामगारों को पास के काम देने वालों से जोड़ता है। मुफ़्त, आसान, आपकी भाषा में।",
  how="यह कैसे काम करता है", skills_h="कौशल के अनुसार देखें", st_jobs="खुले काम", st_workers="कामगार", st_emp="काम देने वाले",
  st_apps="आवेदन", s1="रजिस्टर करें", s2="कौशल चुनें", s3="आवेदन करें और कॉल करें", avail="{s}: {n} काम उपलब्ध",
  all_avail="{n} काम उपलब्ध", none="अभी {s} का कोई काम उपलब्ध नहीं। दूसरा कौशल चुनें।", live="लाइव गतिविधि",
  applied_for="{w} ने {j} के लिए आवेदन किया", applied_n="आवेदन", login_see="नंबर देखने के लिए लॉगिन करें"),
}
for _l, _d in EXTRA.items():
    T[_l].update(_d)
EXTRA2 = {
 "en": dict(search_ph="Search area or job (e.g. Main road, painter)", posted="Posted", del_="Delete", sure="Delete this job?",
            no_jobs="No jobs found. Try a different skill or search."),
 "kn": dict(search_ph="ಪ್ರದೇಶ ಅಥವಾ ಕೆಲಸ ಹುಡುಕಿ", posted="ಪೋಸ್ಟ್ ಮಾಡಿದ್ದು", del_="ಅಳಿಸಿ", sure="ಈ ಕೆಲಸ ಅಳಿಸಬೇಕೇ?"),
 "hi": dict(search_ph="इलाका या काम खोजें", posted="पोस्ट किया", del_="हटाएं", sure="यह काम हटाएं?"),
}
for _l, _d in EXTRA2.items():
    T[_l].update(_d)

# ---- Templates (kept inline so the whole app is one file) ----
TEMPLATES = {
"base": """<!doctype html><html lang="{{ lang }}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ t('title') }}</title>
<style>
:root{--ink:#0f1f2a;--ink2:#1d3a4a;--hi:#ffc700;--bg:#f4f5f0;--line:#dfe3d8;--mute:#5a6a62}
*{box-sizing:border-box}body{margin:0;font:17px/1.5 system-ui,"Noto Sans Kannada","Noto Sans Devanagari",sans-serif;background:var(--bg);color:var(--ink)}
nav{position:sticky;top:0;z-index:1000;background:var(--ink);padding:10px 16px;display:flex;flex-wrap:wrap;gap:4px 16px;align-items:center}
nav a{color:#e8efe9;text-decoration:none;padding:6px 0}nav a:hover{color:var(--hi)}nav .brand{font-weight:800;font-size:1.3em;color:var(--hi);margin-right:auto}
main{max-width:1000px;margin:0 auto;padding:16px}
.hero{background:radial-gradient(circle at 80% 0,#2b5568,transparent 55%),var(--ink);color:#fff;text-align:center;padding:56px 18px 64px}
.hero h1{font-size:clamp(2.2rem,7vw,3.6rem);line-height:1.08;margin:0 0 14px}.hero h1 span{color:var(--hi)}
.hero p{max-width:580px;margin:0 auto 26px;color:#c9d6cf;font-size:1.12em}
h1,h2{margin:.4em 0}h2{font-size:1.2em}
.card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px;margin:12px 0;box-shadow:0 2px 6px rgba(15,31,42,.06)}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}.grid .card{margin:0;text-align:center}
.stat b{display:block;font-size:2.2rem}.stat span,.mute{color:var(--mute)}.step{font-size:2rem}
label{display:block;margin:10px 0 4px;font-weight:600}
input,select,textarea{width:100%;padding:12px;font:inherit;border:2px solid var(--line);border-radius:10px;background:#fff}
button,.btn{display:inline-block;background:var(--hi);color:var(--ink);border:0;border-radius:10px;padding:12px 18px;font:inherit;font-weight:700;cursor:pointer;text-decoration:none;margin-top:10px}
button:hover,.btn:hover{filter:brightness(.95)}.big{padding:15px 26px;font-size:1.05em}
.alt{background:#fff;border:2px solid var(--ink)}.hero .alt{background:transparent;color:#fff;border-color:#fff}
.chip{display:inline-flex;gap:6px;align-items:center;margin:4px;padding:9px 15px;border-radius:99px;background:#fff;border:1px solid var(--line);color:var(--ink);text-decoration:none;font-weight:600}
.chip:hover{border-color:var(--ink)}.chip i{font-style:normal;background:var(--hi);border-radius:99px;padding:0 8px;font-size:.85em}
.job{display:flex;gap:14px}.ic{flex:none;width:52px;height:52px;border-radius:14px;background:var(--hi);display:grid;place-items:center;font-size:1.7rem}
.job h2{margin:0 0 4px}.tag{background:var(--ink);color:#fff;border-radius:6px;padding:2px 8px;font-size:.85em}
.contact{background:#f0f3ec;border-radius:10px;padding:10px 12px;margin-top:10px}
.banner{padding:12px 14px;border-radius:10px;font-weight:700;margin:12px 0}
.ok{background:#e0f3ec;color:#0a5a44;border:1px solid #9fd3c1}.warn{background:#fff0dc;color:#7a3d06;border:1px solid #efc088}
.err{background:#ffe3df;border:1px solid #c0392b;padding:10px;border-radius:8px;margin:10px 0}
.row{display:flex;gap:10px;flex-wrap:wrap}.row>*{flex:1;min-width:130px}
.split{display:grid;gap:14px}
@media(min-width:860px){.split{grid-template-columns:1.1fr 1fr}.side{position:sticky;top:64px;align-self:start}}
footer{text-align:center;color:var(--mute);padding:24px 12px;font-size:.9em}
:focus-visible{outline:3px solid #0a6cff;outline-offset:2px}
</style></head><body>
<nav><a class="brand" href="/">⚒ {{ t('title') }}</a><a href="/jobs">{{ t('jobs_nav') }}</a>
{% if user %}<a href="/dashboard">{{ t('dash') }}</a>{% if user.role=='employer' %}<a href="/post">{{ t('post') }}</a>{% endif %}<a href="/logout">{{ t('logout') }}</a>
{% else %}<a href="/login">{{ t('login') }}</a><a href="/register">{{ t('register') }}</a>{% endif %}
<a href="/lang/en">EN</a><a href="/lang/kn">ಕನ್ನಡ</a><a href="/lang/hi">हिंदी</a></nav>
{% block hero %}{% endblock %}
<main>{% for m in get_flashed_messages() %}<div class="err">{{ m }}</div>{% endfor %}{% block body %}{% endblock %}</main>
<footer>{{ t('title') }}</footer></body></html>""",

"home": """{% extends 'base' %}
{% block hero %}<section class="hero"><h1>{{ t('h_title') }} <span>{{ t('h_hl') }}</span></h1><p>{{ t('h_sub') }}</p>
<a class="btn big" href="/jobs">🔎 {{ t('h_find') }}</a>
<a class="btn big alt" href="{{ '/post' if user and user.role=='employer' else '/register' }}">👷 {{ t('h_hire') }}</a></section>{% endblock %}
{% block body %}
<div class="grid">
<div class="card stat"><b>{{ stats.jobs }}</b><span>{{ t('st_jobs') }}</span></div>
<div class="card stat"><b>{{ stats.workers }}</b><span>{{ t('st_workers') }}</span></div>
<div class="card stat"><b>{{ stats.employers }}</b><span>{{ t('st_emp') }}</span></div>
<div class="card stat"><b>{{ stats.apps }}</b><span>{{ t('st_apps') }}</span></div></div>
<h1>{{ t('how') }}</h1>
<div class="grid"><div class="card"><div class="step">📝</div><b>1. {{ t('s1') }}</b></div>
<div class="card"><div class="step">🔎</div><b>2. {{ t('s2') }}</b></div>
<div class="card"><div class="step">📞</div><b>3. {{ t('s3') }}</b></div></div>
<h1>{{ t('skills_h') }}</h1>
<div>{% for s in SKILLS %}<a class="chip" href="/jobs?skill={{ s|urlencode }}">{{ ICON[s] }} {{ s }} <i>{{ counts.get(s,0) }}</i></a>{% endfor %}</div>
{% endblock %}""",

"index": """{% extends 'base' %}{% block body %}
<h1>{{ t('nearby') }}</h1>
<form id="f" class="card" method="get">
 <div class="row"><div><label>{{ t('skill') }}</label><select name="skill" onchange="f.submit()"><option value="">{{ t('all') }}</option>
 {% for s in SKILLS %}<option value="{{ s }}" {{ 'selected' if s==skill }}>{{ ICON[s] }} {{ s }} ({{ counts.get(s,0) }})</option>{% endfor %}</select></div>
 <div style="flex:2"><label>🔎</label><input name="q" value="{{ q }}" placeholder="{{ t('search_ph') }}"></div></div>
 <button type="submit">{{ t('find') }}</button> <a class="btn alt" href="/jobs">{{ t('all') }}</a>
</form>
{% if jobs %}<div class="banner ok">✔ {{ t('avail').format(n=jobs|length, s=skill) if skill else t('all_avail').format(n=jobs|length) }}</div>
{% else %}<div class="banner warn">✖ {{ t('none').format(s=skill) if skill else t('no_jobs') }}</div>{% endif %}
<div class="split"><div id="list">
{% for j in jobs %}<div class="card job"><div class="ic">{{ j.icon }}</div><div style="flex:1">
 <h2>{{ j.title }}</h2><span class="tag">{{ j.skill }}</span> <b>₹{{ j.wage }}</b> · 📅 {{ j.created[:10] }} · 👥 {{ j.napps }} {{ t('applied_n') }}
 {% if j.descr %}<p>{{ j.descr }}</p>{% endif %}
 <div class="contact">🏢 <b>{{ j.employer }}</b> · {{ j.place }}<br>📞 {% if user %}<a href="tel:{{ j.ephone }}">{{ j.ephone }}</a>{% else %}{{ j.ephone }} · <a href="/login">{{ t('login_see') }}</a>{% endif %}</div>
 {% if user and user.role=='worker' %}{% if j.id in applied %}<span class="tag">✔ {{ t('applied') }}</span>
 {% else %}<form method="post" action="/apply/{{ j.id }}"><button>{{ t('apply') }}</button></form>{% endif %}
 {% elif not user %}<a class="btn" href="/login">{{ t('apply') }}</a>{% endif %}</div></div>{% endfor %}</div>
<div class="side"><div class="card" id="feed"><b>🔴 {{ t('live') }}</b>
{% for a in feed %}<p>👷 {{ t('applied_for').format(w=a.name.split()[0], j=a.title) }}</p>{% else %}<p class="mute">–</p>{% endfor %}</div></div></div>
<script>
const f=document.getElementById('f');
setInterval(async()=>{if(document.hidden)return;try{
 const h=new DOMParser().parseFromString(await (await fetch(location.href)).text(),'text/html');
 ['list','feed'].forEach(i=>document.getElementById(i).innerHTML=h.getElementById(i).innerHTML)}catch(e){}},8000);
</script>{% endblock %}""",

"login": """{% extends 'base' %}{% block body %}<h1>{{ t('login') }}</h1>
<form class="card" method="post"><label>{{ t('phone') }}</label><input name="phone" inputmode="numeric" required>
<label>{{ t('password') }}</label><input name="pw" type="password" required><button>{{ t('login') }}</button></form>{% endblock %}""",

"register": """{% extends 'base' %}{% block body %}<h1>{{ t('register') }}</h1>
<form class="card" method="post"><label>{{ t('name') }}</label><input name="name" required>
<label>{{ t('phone') }}</label><input name="phone" inputmode="numeric" pattern="[0-9]{10}" maxlength="10" required>
<label>{{ t('password') }}</label><input name="pw" type="password" minlength="6" required>
<label>{{ t('role') }}</label><select name="role" onchange="sk.style.display=this.value=='worker'?'':'none'"><option value="worker">{{ t('worker') }}</option><option value="employer">{{ t('employer') }}</option></select>
<div id="sk"><label>{{ t('skill') }}</label><select name="skill">{% for s in SKILLS %}<option>{{ s }}</option>{% endfor %}</select></div>
<button>{{ t('register') }}</button></form>{% endblock %}""",

"post": """{% extends 'base' %}{% block body %}<h1>{{ t('post') }}</h1>
<form class="card" method="post"><label>{{ t('jtitle') }}</label><input name="title" required>
<div class="row"><div><label>{{ t('skill') }}</label><select name="skill">{% for s in SKILLS %}<option>{{ s }}</option>{% endfor %}</select></div>
<div><label>{{ t('wage') }}</label><input name="wage" type="number" min="0" required></div></div>
<label>{{ t('place') }}</label><input name="place" required>
<label>{{ t('descr') }}</label><textarea name="descr" rows="3"></textarea><button>{{ t('save') }}</button></form>{% endblock %}""",

"dashboard": """{% extends 'base' %}{% block body %}<h1>{{ user.name }}</h1>
{% if user.role=='worker' %}{% for a in items %}<div class="card"><h2>{{ a.title }}</h2><p>{{ a.place }} · ₹{{ a.wage }}</p>
<p>{{ a.employer }}: <a href="tel:{{ a.phone }}">{{ a.phone }}</a></p></div>{% else %}<p class="card">{{ t('no_apps') }}</p>{% endfor %}
{% else %}{% for j in items %}<div class="card"><h2>{{ j.title }}</h2><p class="mute">{{ j.place }} · ₹{{ j.wage }}</p>
<form method="post" action="/delete/{{ j.id }}" onsubmit="return confirm('{{ t('sure') }}')" style="float:right"><button class="alt">🗑 {{ t('del_') }}</button></form>
<b>{{ t('applicants') }} ({{ j.apps|length }})</b>{% for p in j.apps %}<p>{{ p.name }} · {{ p.skill }} · <a href="tel:{{ p.phone }}">{{ p.phone }}</a></p>{% endfor %}</div>
{% else %}<p class="card">{{ t('no_apps') }}</p>{% endfor %}{% endif %}{% endblock %}""",
}
app.jinja_loader = DictLoader(TEMPLATES)

# ---- Helpers ----
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()

def current_user():
    uid = session.get("uid")
    return db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None

@app.context_processor
def inject():
    lang = session.get("lang", "en")
    return dict(t=lambda k: T[lang].get(k) or T["en"][k], lang=lang, user=current_user(), SKILLS=SKILLS, ICON=ICON)

def role_required(role):
    def deco(fn):
        @wraps(fn)
        def wrap(*a, **kw):
            u = current_user()
            if not u:
                return redirect(url_for("login"))
            if role and u["role"] != role:
                return redirect(url_for("index"))
            return fn(*a, **kw)
        return wrap
    return deco

def init_db():
    with closing(sqlite3.connect(DB)) as c:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM users").fetchone():  # demo data on a fresh database
            c.execute("INSERT INTO users(name,phone,pw,role,skill) VALUES('Demo Employer','9999999999',?, 'employer','')",
                      (generate_password_hash("demo123"),))
            demo = [("Mason needed for wall work", "Mason", 800, "Market area"), ("Painter for 2BHK house", "Painter", 700, "New layout"),
                    ("Helper for loading", "Helper", 500, "Bus stand"), ("Electrician - wiring fix", "Electrician", 900, "Main road"),
                    ("Plumber for bathroom pipes", "Plumber", 800, "Old town"), ("Carpenter for door repair", "Carpenter", 750, "Station road"),
                    ("Driver for goods van", "Driver", 700, "Industrial area"), ("Cook for small hotel", "Cook", 600, "Hospital road"),
                    ("Farm work - harvesting", "Farm work", 450, "Village outskirts"), ("General helper wanted", "Other", 400, "Shop street")]
            c.executemany("INSERT INTO jobs(employer_id,title,skill,wage,place,descr) VALUES(1,?,?,?,?,'')", demo)
        c.commit()

# ---- Routes ----
def skill_counts():
    return {r[0]: r[1] for r in db().execute("SELECT skill, COUNT(*) FROM jobs GROUP BY skill")}

def query_jobs(skill, q):
    sql = """SELECT j.*, u.name AS employer, u.phone AS ephone,
             (SELECT COUNT(*) FROM applications a WHERE a.job_id=j.id) AS napps
             FROM jobs j JOIN users u ON u.id=j.employer_id WHERE 1=1"""
    args = []
    if skill:
        sql += " AND j.skill=?"; args.append(skill)
    if q:
        sql += " AND (j.title LIKE ? OR j.place LIKE ? OR j.descr LIKE ?)"; args += [f"%{q}%"] * 3
    jobs = [dict(r) for r in db().execute(sql + " ORDER BY j.id DESC LIMIT 300", args)]
    for j in jobs:
        j["icon"] = ICON.get(j["skill"], "🛠️")
    return jobs

@app.route("/")
def home():
    one = lambda sql: db().execute(sql).fetchone()[0]
    stats = dict(jobs=one("SELECT COUNT(*) FROM jobs"), apps=one("SELECT COUNT(*) FROM applications"),
                 workers=one("SELECT COUNT(*) FROM users WHERE role='worker'"), employers=one("SELECT COUNT(*) FROM users WHERE role='employer'"))
    return render_template("home", stats=stats, counts=skill_counts())

@app.route("/jobs")
def index():
    skill, q = request.args.get("skill", ""), request.args.get("q", "").strip()
    jobs = query_jobs(skill, q)
    u = current_user()
    if not u:  # guests see a masked number until they log in
        for j in jobs:
            j["ephone"] = j["ephone"][:2] + "••••••" + j["ephone"][-2:]
    applied = {r["job_id"] for r in db().execute("SELECT job_id FROM applications WHERE worker_id=?", (u["id"],))} if u else set()
    feed = db().execute("""SELECT w.name, j.title FROM applications a JOIN users w ON w.id=a.worker_id
                           JOIN jobs j ON j.id=a.job_id ORDER BY a.id DESC LIMIT 6""").fetchall()
    return render_template("index", jobs=jobs, feed=feed, counts=skill_counts(), skill=skill, q=q, applied=applied)

@app.route("/lang/<code>")
def lang(code):
    if code in T:
        session["lang"] = code
    return redirect(request.referrer or url_for("index"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        f = request.form
        name, phone, pw = f["name"].strip(), f["phone"].strip(), f["pw"]
        if not (phone.isdigit() and len(phone) == 10) or len(pw) < 6 or not name:
            flash("Enter a 10-digit mobile number and a password of 6+ characters.")
        elif f["role"] not in ("worker", "employer") or (f["role"] == "worker" and f.get("skill") not in SKILLS):
            flash("Invalid choice.")
        else:
            try:
                cur = db().execute("INSERT INTO users(name,phone,pw,role,skill) VALUES(?,?,?,?,?)",
                                   (name, phone, generate_password_hash(pw), f["role"], f["skill"] if f["role"] == "worker" else ""))
                db().commit()
                session["uid"] = cur.lastrowid
                return redirect(url_for("index"))
            except sqlite3.IntegrityError:
                flash("This mobile number is already registered.")
    return render_template("register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE phone=?", (request.form["phone"].strip(),)).fetchone()
        if u and check_password_hash(u["pw"], request.form["pw"]):
            session["uid"] = u["id"]
            return redirect(url_for("dashboard"))
        flash("Wrong mobile number or password.")
    return render_template("login")

@app.route("/logout")
def logout():
    session.pop("uid", None)
    return redirect(url_for("index"))

@app.route("/post", methods=["GET", "POST"])
@role_required("employer")
def post():
    if request.method == "POST":
        f = request.form
        try:
            wage, title, place = int(f["wage"]), f["title"].strip(), f["place"].strip()
            assert f["skill"] in SKILLS and wage >= 0 and title and place
        except (ValueError, AssertionError, KeyError):
            flash("Please check the job title, place and wage.")
            return render_template("post")
        db().execute("INSERT INTO jobs(employer_id,title,skill,wage,place,descr) VALUES(?,?,?,?,?,?)",
                     (session["uid"], title, f["skill"], wage, place, f.get("descr", "").strip()))
        db().commit()
        return redirect(url_for("dashboard"))
    return render_template("post")

@app.route("/delete/<int:jid>", methods=["POST"])
@role_required("employer")
def delete_job(jid):
    d = db()
    if d.execute("SELECT 1 FROM jobs WHERE id=? AND employer_id=?", (jid, session["uid"])).fetchone():
        d.execute("DELETE FROM applications WHERE job_id=?", (jid,))
        d.execute("DELETE FROM jobs WHERE id=?", (jid,))
        d.commit()
    return redirect(url_for("dashboard"))

@app.route("/apply/<int:jid>", methods=["POST"])
@role_required("worker")
def apply(jid):
    if db().execute("SELECT 1 FROM jobs WHERE id=?", (jid,)).fetchone():
        db().execute("INSERT OR IGNORE INTO applications(job_id,worker_id) VALUES(?,?)", (jid, session["uid"]))
        db().commit()
    return redirect(request.referrer or url_for("index"))

@app.route("/dashboard")
@role_required(None)
def dashboard():
    u = current_user()
    if u["role"] == "worker":
        items = db().execute("""SELECT j.title,j.place,j.wage,e.name AS employer,e.phone FROM applications a
            JOIN jobs j ON j.id=a.job_id JOIN users e ON e.id=j.employer_id WHERE a.worker_id=? ORDER BY a.id DESC""", (u["id"],)).fetchall()
    else:
        items = []
        for j in db().execute("SELECT * FROM jobs WHERE employer_id=? ORDER BY id DESC", (u["id"],)):
            j = dict(j)
            j["apps"] = db().execute("SELECT w.name,w.phone,w.skill FROM applications a JOIN users w ON w.id=a.worker_id WHERE a.job_id=?", (j["id"],)).fetchall()
            items.append(j)
    return render_template("dashboard", items=items)

init_db()
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "reset":  # python app.py reset  -> wipe all data and start fresh
        if os.path.exists(DB):
            os.remove(DB)
        init_db()
        print("Database reset. Now run: python app.py")
    else:
        app.run(debug=True, use_reloader=False)
