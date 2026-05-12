from flask import Flask, render_template, jsonify
import requests
from bs4 import BeautifulSoup
import datetime
import re
import time
import traceback

app = Flask(__name__)

DAILY_URL = "https://www.pib.gov.in/allRel.aspx?reg=3&lang=1"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
}

UPSC_KEYWORDS = [
    # Paste your full keyword list here
    "parliament", "supreme court", "election", "constitution", "bill", "act",
    "president", "governor", "amendment", "fundamental rights", "dpsp",
    "judiciary", "tribunal", "federalism", "local government", "panchayati raj",
    "prime minister", "cabinet", "approves", "launch", "scheme",
    "gdp", "inflation", "budget", "fiscal", "rbi", "monetary policy", "exports",
    "import", "msme", "startup", "unemployment", "poverty", "economic survey",
    "banking", "insurance", "tax", "gst", "disinvestment",
    "climate change", "biodiversity", "pollution", "conservation", "wildlife",
    "forest", "river", "monsoon", "earthquake", "disaster", "renewable energy",
    "wetland", "ramsar", "carbon", "paris agreement",
    "isro", "nasa", "satellite", "mission", "ai ", "artificial intelligence",
    "5g", "digital india", "cyber", "biotech", "vaccine", "health", "disease",
    "united nations", "who", "imf", "world bank", "g20", "bilateral", "summit",
    "neighbourhood", "saarc", "bimstec", "foreign policy", "diaspora",
    "caste", "gender", "tribe", "education", "migration", "urban",
    "rural", "inequality", "social justice", "empowerment",
    "committee", "commission", "report", "index", "portal", "yojana"
]

def clean_text(text):
    return re.sub(r'\s+', ' ', re.sub(r'<.*?>', '', text)).strip()

def extract_summary(url):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        soup = BeautifulSoup(resp.text, "html.parser")
        div = None
        for s in ["div#Releseases", "div.press-content", "div.content-area", "div.col-xs-12"]:
            div = soup.select_one(s)
            if div:
                break
        if not div:
            div = soup.body
        for tag in div(["script", "style"]):
            tag.decompose()
        text = clean_text(div.get_text())
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        text = ' '.join([l for l in lines if len(l)>30 or re.search(r'[A-Z][a-z]{3,}', l)])
        words = text.split()
        return ' '.join(words[:800]) + ('...' if len(words)>800 else '')
    except Exception as e:
        return f"[Summary error: {e}]"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/fetch')
def fetch():
    try:
        # Step 1: Get the list of releases
        resp = requests.get(DAILY_URL, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        releases = []
        for a in soup.find_all("a", href=re.compile(r"PressRelease(Page|Iframe)")):
            title = a.get_text(strip=True)
            link = a["href"]
            if link.startswith("/"):
                link = "https://www.pib.gov.in" + link
            if title and link:
                releases.append({"title": title, "link": link})

        # Deduplicate by title
        unique = {r["title"]: r for r in releases}.values()

        # Filter relevant
        relevant = [r for r in unique if any(kw in r["title"].lower() for kw in UPSC_KEYWORDS)]

        articles = []
        for i, r in enumerate(relevant):
            print(f"Fetching {i+1}/{len(relevant)}: {r['title'][:60]}")
            summary = extract_summary(r["link"])
            articles.append({
                "title": r["title"],
                "link": r["link"],
                "summary": summary
            })
            time.sleep(0.5)  # be gentle

        return jsonify({
            "date": datetime.date.today().strftime("%d %B %Y"),
            "articles": articles
        })
    except Exception as e:
        # Return the full error so we can see it on the page
        return jsonify({
            "error": f"{type(e).__name__}: {str(e)}",
            "trace": traceback.format_exc()
        }), 500