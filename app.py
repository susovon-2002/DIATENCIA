from flask import Flask, jsonify, render_template_string, request
import feedparser
import requests
from bs4 import BeautifulSoup
import time

app = Flask(__name__)

# ---------------- NEWS SOURCES ----------------
RSS_FEEDS = [
    # Google News searches
    "https://news.google.com/rss/search?q=accident+OR+fire+OR+earthquake+OR+flood+OR+explosion+OR+crime&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=disaster+OR+shooting+OR+terror+attack+OR+landslide&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=cyclone+OR+tsunami+OR+storm+warning+OR+heavy+rain+alert&hl=en-IN&gl=IN&ceid=IN:en",

    # International feeds
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
    "https://www.thehindu.com/news/national/feeder/default.rss",
    "https://feeds.skynews.com/feeds/rss/world.xml",
    "https://www.aljazeera.com/xml/rss/all.xml",
]

WEB_SCRAPE_SITES = [
    "https://www.bbc.com/news/world",
    "https://timesofindia.indiatimes.com/",
    "https://www.aljazeera.com/news/",
    "https://www.thehindu.com/news/national/",
    "https://indianexpress.com/section/india/",
    "https://www.ndtv.com/world-news",
]

# ---------------- RULE-BASED CLASSIFIER ----------------
HIGH_DANGER_WORDS = [
    "killed", "dead", "deaths", "massacre", "explosion", "blast", "bomb",
    "terror", "attack", "shooting", "gunfire", "earthquake",
    "cyclone", "tsunami", "major flood", "severe flood", "collapsed", "collapse",
]

MEDIUM_DANGER_WORDS = [
    "injured", "injury", "accident", "fire", "landslide",
    "storm", "violence", "clash", "disaster", "serious",
]

LOW_DANGER_WORDS = [
    "warning", "alert", "risk", "minor", "heatwave", "advisory", "watch",
]

COUNTRIES = {
    "India": (20.59, 78.96),
    "USA": (37.09, -95.71),
    "China": (35.86, 104.19),
    "Pakistan": (30.38, 69.35),
    "Japan": (36.20, 138.25),
    "UK": (55.37, -3.43),
    "France": (46.23, 2.21),
    "Germany": (51.17, 10.45),
    "Russia": (61.52, 105.32),
    "Italy": (41.87, 12.56),
    "Spain": (40.46, -3.75),
    "Canada": (56.13, -106.35),
    "Australia": (-25.27, 133.77),
    "Bangladesh": (23.68, 90.36),
    "Sri Lanka": (7.87, 80.77),
    "Nepal": (28.39, 84.12),
    "Brazil": (-14.24, -51.93),
    "South Africa": (-30.56, 22.94),
    "Mexico": (23.63, -102.55),
}

# user-published news (via /publish)
user_alerts = []

# cache for scraped data (for serverless env)
last_fetch_time = 0
cached_alerts = []
cached_danger_stats = {"high": 0, "medium": 0, "low": 0, "safe": 0}
cached_country_stats = {c: 0 for c in COUNTRIES.keys()}


def classify_danger(text: str) -> str:
    t = text.lower()
    score = 0

    for w in HIGH_DANGER_WORDS:
        if w in t:
            score += 3
    for w in MEDIUM_DANGER_WORDS:
        if w in t:
            score += 2
    for w in LOW_DANGER_WORDS:
        if w in t:
            score += 1

    if score >= 5:
        return "high"
    if score >= 3:
        return "medium"
    if score >= 1:
        return "low"
    return "safe"


def detect_country(text: str) -> str:
    for c in COUNTRIES.keys():
        if c.lower() in text.lower():
            return c
    return "Unknown"


def fetch_rss():
    data = []
    for url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries:
                title = e.title
                danger = classify_danger(title)
                country = detect_country(title)
                data.append({
                    "title": title,
                    "link": getattr(e, "link", url),
                    "danger": danger,
                    "country": country,
                    "source": "rss",
                })
        except Exception:
            pass
    return data


def fetch_web():
    data = []
    for site in WEB_SCRAPE_SITES:
        try:
            html = requests.get(site, timeout=8).text
            soup = BeautifulSoup(html, "html.parser")
            headlines = [h.get_text().strip() for h in soup.find_all(["h1", "h2", "h3"])]

            for h in headlines:
                if not h:
                    continue
                danger = classify_danger(h)
                country = detect_country(h)
                data.append({
                    "title": h,
                    "link": site,
                    "danger": danger,
                    "country": country,
                    "source": "web",
                })
        except Exception:
            pass
    return data


# ---------------- HTML TEMPLATES ----------------
INDEX_HTML = """
<!DOCTYPE html>
<html lang='en'>
<head>
<meta charset='UTF-8'>
<title>Global Emergency Intelligence & Monitoring System</title>
<script src='https://cdn.jsdelivr.net/npm/chart.js'></script>
<style>
:root{
  --primary:#0b5ed7;
  --muted:#6c757d;
  --dark1:#0f172a;
  --dark2:#1e293b;
}
body{margin:0;background:#f5f7fb;font-family:system-ui;}
header{
  background:#0b5ed7;color:white;padding:16px 28px;
  display:flex;justify-content:space-between;align-items:center;
  box-shadow:0 2px 4px rgba(0,0,0,0.2);
}
h1{margin:0;font-size:22px;font-weight:700;}
.subtitle{font-size:13px;opacity:.9;}
.publish-link{
  background:white;color:#0b5ed7;font-size:13px;
  padding:6px 14px;border-radius:999px;
  text-decoration:none;font-weight:600;
}
.publish-link:hover{background:#e0edff;}
main{padding:20px;}

.card-row{display:flex;gap:16px;margin-bottom:20px;flex-wrap:wrap;}
.card{
  background:white;border-radius:10px;padding:14px;
  box-shadow:0 1px 4px rgba(0,0,0,0.1);flex:1 1 180px;
}
.card-value{font-size:24px;font-weight:700;}
.badge{padding:3px 8px;border-radius:20px;font-size:11px;}
.badge-danger{background:#fde2e4;color:#b91c1c;}
.badge-warning{background:#fff4cc;color:#b58900;}
.badge-low{background:#e8dcff;color:#5f2eea;}
.badge-safe{background:#d1f7e1;color:#2e8a57;}

.section-title{font-size:16px;margin-top:10px;margin-bottom:6px;font-weight:700;}
.muted{font-size:12px;color:var(--muted);margin-bottom:8px;}

.search-row{margin:10px 0;}
#searchInput{
  width:100%;padding:8px 10px;border-radius:999px;
  border:1px solid #cbd5e1;font-size:13px;
}

.grid-tables{
  display:grid;
  grid-template-columns:repeat(4,1fr);
  gap:14px;
}
@media(max-width:1100px){
  .grid-tables{grid-template-columns:repeat(2,1fr);}
}
@media(max-width:800px){
  .grid-tables{grid-template-columns:1fr;}
}

.table-container{
  background:white;border-radius:10px;
  box-shadow:0 1px 4px rgba(0,0,0,0.08);
  padding:10px;
}
.table-title{font-weight:600;margin-bottom:4px;font-size:13px;}
.table-body{max-height:240px;overflow-y:auto;}
table{width:100%;border-collapse:collapse;font-size:12px;}
td,th{padding:4px 6px;text-align:left;}
tbody tr:nth-child(even){background:#f9fbfd;}

.charts-row{
  display:grid;
  grid-template-columns:repeat(2,1fr);
  gap:16px;margin-top:18px;
}
@media(max-width:900px){
  .charts-row{grid-template-columns:1fr;}
}
.chart-box{
  background:white;border-radius:10px;padding:12px;
  height:260px;box-shadow:0 1px 4px rgba(0,0,0,0.08);
}

#mapWrapper{
  position:relative;margin-top:18px;
  width:750px;max-width:100%;
}
#worldMap{
  width:100%;border-radius:10px;
  box-shadow:0 1px 4px rgba(0,0,0,0.12);
}
#heatCanvas{
  position:absolute;top:0;left:0;pointer-events:none;
}

footer{
  background:linear-gradient(180deg,var(--dark1),var(--dark2));
  color:white;padding:50px 20px;margin-top:40px;
}
footer a{color:#cbd5e1;text-decoration:none;display:block;margin-top:6px;font-size:14px;}
footer a:hover{color:white;}
.footer-grid{
  max-width:1200px;margin:auto;
  display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:40px;
}
.footer-bottom{text-align:center;color:#94a3b8;font-size:13px;margin-top:26px;}
</style>
</head>
<body>

<header>
  <div>
    <h1>Global Emergency Intelligence & Monitoring System</h1>
    <div class="subtitle">
      Continuous real-time intelligence from worldwide verified news sources & public safety channels
    </div>
  </div>
  <div style="display:flex;gap:10px;align-items:center;">
    <a href="/publish" class="publish-link">Publish your news</a>
    <div class="subtitle">Last update: <span id="lastRefresh">--:--:--</span></div>
  </div>
</header>

<main>

<div class="card-row">
  <div class="card">
    High Severity
    <div class="card-value" id="highCount">0</div>
    <span class="badge badge-danger">CRITICAL</span>
  </div>
  <div class="card">
    Medium Severity
    <div class="card-value" id="mediumCount">0</div>
    <span class="badge badge-warning">ELEVATED</span>
  </div>
  <div class="card">
    Low Severity
    <div class="card-value" id="lowCount">0</div>
    <span class="badge badge-low">LOW</span>
  </div>
  <div class="card">
    Safe / Other
    <div class="card-value" id="safeCount">0</div>
    <span class="badge badge-safe">INFO</span>
  </div>
</div>

<h2 class="section-title">Live Incident Feed</h2>
<div class="muted">Events are automatically analysed and categorised using an adaptive threat-classification model.</div>

<div class="search-row">
  <input id="searchInput" placeholder="Search incidents by keyword or country...">
</div>

<div class="grid-tables">
  <div class="table-container">
    <div class="table-title">High Severity</div>
    <div class="table-body"><table><tbody id="highTable"></tbody></table></div>
  </div>
  <div class="table-container">
    <div class="table-title">Medium Severity</div>
    <div class="table-body"><table><tbody id="mediumTable"></tbody></table></div>
  </div>
  <div class="table-container">
    <div class="table-title">Low Severity</div>
    <div class="table-body"><table><tbody id="lowTable"></tbody></table></div>
  </div>
  <div class="table-container">
    <div class="table-title">Safe / Other</div>
    <div class="table-body"><table><tbody id="safeTable"></tbody></table></div>
  </div>
</div>

<h2 class="section-title">Analytical Overview</h2>
<div class="muted">Distribution of incidents by severity and by country.</div>
<div class="charts-row">
  <div class="chart-box"><canvas id="dangerPie"></canvas></div>
  <div class="chart-box"><canvas id="countryPie"></canvas></div>
</div>

<h2 class="section-title">Geographic Heatmap</h2>
<div class="muted">Approximate locations are estimated at country level.</div>
<div id="mapWrapper">
  <img id="worldMap" src="https://upload.wikimedia.org/wikipedia/commons/thumb/8/80/World_map_-_low_resolution.svg/900px-World_map_-_low_resolution.svg.png">
  <canvas id="heatCanvas"></canvas>
</div>

</main>

<footer>
  <div class="footer-grid">
    <div>
      <h2 style="margin:0 0 4px 0;font-size:22px;">🌐 EMIS</h2>
      <p style="color:#cbd5e1;margin:8px 0 14px;">
        Global Emergency Intelligence & Monitoring System
      </p>
      <p style="color:#cbd5e1;font-size:14px;">
        <strong>Contact Us</strong><br>
        <a href="mailto:susovonsantra4@gmail.com">susovonsantra4@gmail.com</a>
      </p>
    </div>
    <div>
      <h3>Company</h3>
      <a>About Us</a>
      <a>Team</a>
      <a>Careers</a>
    </div>
    <div>
      <h3>Resources</h3>
      <a>Documentation</a>
      <a>Support</a>
      <a>API Reference</a>
    </div>
    <div>
      <h3>Legal</h3>
      <a>Privacy Policy</a>
      <a>Terms of Use</a>
      <a>Data Protection</a>
    </div>
  </div>
  <div class="footer-bottom">
    © 2025 EMIS (Emergency Monitoring Intelligence System). All Rights Reserved.<br>
    Made with ❤ in India
  </div>
</footer>

<script>
let dangerChart=null;
let countryChart=null;
let firstRun=true;
let prevStats={high:0,medium:0,low:0,safe:0};

function speak(msg){
  try{
    const u=new SpeechSynthesisUtterance(msg);
    u.rate=1;u.pitch=1;
    speechSynthesis.speak(u);
  }catch(e){console.log(e);}
}

function voiceAlerts(stats,headline){
  if(firstRun){
    prevStats=stats;
    firstRun=false;
    return;
  }
  if(stats.high>prevStats.high){speak("High severity alert detected: "+headline);}
  if(stats.medium>prevStats.medium){speak("Medium severity incident: "+headline);}
  if(stats.low>prevStats.low){speak("Low severity update: "+headline);}
  prevStats=stats;
}

function drawCharts(stats,countries){
  if(dangerChart) dangerChart.destroy();
  if(countryChart) countryChart.destroy();

  dangerChart=new Chart(document.getElementById("dangerPie"),{
    type:"pie",
    data:{
      labels:["High","Medium","Low","Safe"],
      datasets:[{data:[stats.high,stats.medium,stats.low,stats.safe]}]
    }
  });

  let labels=[],values=[];
  for(let i=0;i<countries.labels.length;i++){
    if(countries.values[i]>0){
      labels.push(countries.labels[i]);
      values.push(countries.values[i]);
    }
  }
  countryChart=new Chart(document.getElementById("countryPie"),{
    type:"pie",
    data:{labels:labels,datasets:[{data:values}]}
  });
}

function drawHeatmap(points){
  const img=document.getElementById("worldMap");
  const canvas=document.getElementById("heatCanvas");
  const ctx=canvas.getContext("2d");
  canvas.width=img.clientWidth;
  canvas.height=img.clientHeight;
  ctx.clearRect(0,0,canvas.width,canvas.height);
  if(!points||points.length===0)return;

  let maxVal=0;
  points.forEach(p=>{if(p.value>maxVal)maxVal=p.value;});
  if(maxVal===0)maxVal=1;

  points.forEach(p=>{
    const x=(p.lon+180)/360*canvas.width;
    const y=(90-p.lat)/180*canvas.height;
    const r=6+10*(p.value/maxVal);
    const alpha=0.25+0.4*(p.value/maxVal);

    const g=ctx.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,"rgba(11,94,215,"+alpha+")");
    g.addColorStop(1,"rgba(11,94,215,0)");
    ctx.beginPath();
    ctx.fillStyle=g;
    ctx.arc(x,y,r,0,Math.PI*2);
    ctx.fill();
  });
}

function applySearch(){
  const q=document.getElementById("searchInput").value.toLowerCase();
  ["high","medium","low","safe"].forEach(type=>{
    const rows=document.querySelectorAll("#"+type+"Table tr");
    rows.forEach(r=>{
      const text=r.innerText.toLowerCase();
      r.style.display=text.includes(q)?"":"none";
    });
  });
}

function loadData(){
  fetch("/data").then(r=>r.json()).then(res=>{
    document.getElementById("highCount").innerText=res.danger_stats.high;
    document.getElementById("mediumCount").innerText=res.danger_stats.medium;
    document.getElementById("lowCount").innerText=res.danger_stats.low;
    document.getElementById("safeCount").innerText=res.danger_stats.safe;

    ["high","medium","low","safe"].forEach(t=>{
      document.getElementById(t+"Table").innerHTML="";
    });

    const newest=res.alerts.length?res.alerts[0].title:"";

    res.alerts.forEach(a=>{
      const row=`<tr>
        <td>${a.title}</td>
        <td>${a.country}</td>
        <td><a href="${a.link}" target="_blank">Open</a></td>
      </tr>`;
      document.getElementById(a.danger+"Table").innerHTML+=row;
    });

    document.getElementById("lastRefresh").innerText=new Date().toLocaleTimeString();

    drawCharts(res.danger_stats,res.countries);
    drawHeatmap(res.heatmap);
    voiceAlerts(res.danger_stats,newest);
    applySearch();
  });
}

document.getElementById("searchInput").addEventListener("keyup",applySearch);
loadData();
setInterval(loadData,20000);
</script>

</body>
</html>
"""

PUBLISH_HTML = """
<!DOCTYPE html>
<html lang='en'>
<head>
<meta charset='UTF-8'>
<title>Publish Your Emergency News</title>
<style>
body{margin:0;background:#f5f7fb;font-family:system-ui;}
header{
  background:#0b5ed7;color:white;padding:14px 26px;
  display:flex;justify-content:space-between;align-items:center;
}
a.back{color:white;text-decoration:none;font-size:13px;}
main{
  max-width:680px;margin:24px auto;background:white;
  padding:20px;border-radius:10px;box-shadow:0 1px 4px rgba(0,0,0,0.15);
}
h2{margin-top:0;}
label{display:block;margin-top:10px;font-size:13px;font-weight:600;}
input,select,textarea{
  width:100%;padding:8px 10px;margin-top:4px;
  border-radius:6px;border:1px solid #d0d7e2;font-size:14px;
}
button{
  margin-top:16px;padding:8px 14px;border-radius:999px;
  border:none;background:#0b5ed7;color:white;
  font-weight:600;cursor:pointer;
}
.info{font-size:12px;color:#6c757d;margin-bottom:8px;}
.success{color:green;font-size:13px;margin-bottom:6px;}
</style>
</head>
<body>
<header>
  <div>Publish Your Emergency News</div>
  <a href='/' class='back'>← Back to dashboard</a>
</header>
<main>
  {% if success %}
    <div class='success'>Your news has been published into the monitoring dashboard.</div>
  {% endif %}
  <p class='info'>
    Use this form to report an incident. Submitted entries are visible instantly in the dashboard.
  </p>
  <form method='post'>
    <label>Headline *</label>
    <input type='text' name='title' required>

    <label>Link (optional)</label>
    <input type='url' name='link' placeholder='https://example.com/news'>

    <label>Country (optional)</label>
    <input type='text' name='country' placeholder='India, USA, ...'>

    <label>Severity</label>
    <select name='danger'>
      <option value='auto'>Auto-detect from headline</option>
      <option value='high'>High</option>
      <option value='medium'>Medium</option>
      <option value='low'>Low</option>
      <option value='safe'>Safe / Info</option>
    </select>

    <button type='submit'>Publish to dashboard</button>
  </form>
</main>
</body>
</html>
"""

# ---------------- ROUTES ----------------
@app.route("/")
def index():
    return render_template_string(INDEX_HTML)


@app.route("/data")
def data():
    global last_fetch_time, cached_alerts, cached_danger_stats, cached_country_stats

    # re-scrape news at most once every 60 seconds
    if time.time() - last_fetch_time > 60 or not cached_alerts:
        scraped = fetch_rss() + fetch_web()

        danger = {"high": 0, "medium": 0, "low": 0, "safe": 0}
        countries = {c: 0 for c in COUNTRIES.keys()}

        for a in scraped:
            d = a["danger"]
            if d in danger:
                danger[d] += 1
            c = a["country"]
            if c in countries:
                countries[c] += 1

        cached_alerts = scraped
        cached_danger_stats = danger
        cached_country_stats = countries
        last_fetch_time = time.time()

    # start with cached stats
    danger = cached_danger_stats.copy()
    countries = cached_country_stats.copy()

    # add user-published alerts
    for a in user_alerts:
        d = a["danger"]
        if d in danger:
            danger[d] += 1
        c = a["country"]
        if c in countries:
            countries[c] += 1

    final_alerts = user_alerts + cached_alerts

    heatmap_points = []
    for name, count in countries.items():
        if count > 0 and name in COUNTRIES:
            lat, lon = COUNTRIES[name]
            heatmap_points.append({
                "name": name,
                "value": count,
                "lat": lat,
                "lon": lon,
            })

    return jsonify({
        "alerts": final_alerts,
        "danger_stats": danger,
        "countries": {
            "labels": list(countries.keys()),
            "values": list(countries.values()),
        },
        "heatmap": heatmap_points,
    })


@app.route("/publish", methods=["GET", "POST"])
def publish():
    global user_alerts
    success = False

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        link = request.form.get("link", "").strip()
        country = request.form.get("country", "").strip()
        danger = request.form.get("danger", "auto")

        if title:
            if not country:
                country = detect_country(title)
            if danger == "auto":
                danger = classify_danger(title)
            if danger not in ("high", "medium", "low", "safe"):
                danger = "safe"

            item = {
                "title": title,
                "link": link or "#",
                "danger": danger,
                "country": country if country else "Unknown",
                "source": "user",
            }
            user_alerts.insert(0, item)
            success = True

    return render_template_string(PUBLISH_HTML, success=success)


if __name__ == "__main__":
    app.run(debug=True)
