import os
import feedparser
from flask import Flask, jsonify, render_template_string, request
from google import genai

app = Flask(__name__)

FEEDS = {
    "defense": "https://news.google.com/rss/search?q=Indian+Defense+DRDO+Armed+Forces&hl=en-IN&gl=IN&ceid=IN:en",
    "geopolitics": "https://news.google.com/rss/search?q=India+Geopolitics+Foreign+Policy&hl=en-IN&gl=IN&ceid=IN:en",
    "aerospace": "https://news.google.com/rss/search?q=ISRO+Aerospace+Defense+Tech+India&hl=en-IN&gl=IN&ceid=IN:en"
}

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>JOSH UPDATES // Intel HUD</title>
<style>
  :root{--bg:#050807;--card:rgba(10,18,15,.85);--bdr:rgba(16,185,129,.28);--em:#10b981;--am:#f59e0b;--txt:#ecfdf5;--mut:#94a3b8}
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--txt);font-family:system-ui,sans-serif;line-height:1.6;padding:24px}
  .wrap{max-width:1100px;margin:0 auto}
  header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:16px;border-bottom:1px solid var(--bdr);padding-bottom:18px;margin-bottom:24px}
  h1{font-family:monospace;color:var(--em);font-size:1.6rem}
  .sub{font-family:monospace;font-size:12px;color:var(--am)}
  .controls{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:24px}
  select,input,button{background:var(--card);border:1px solid var(--bdr);color:#fff;padding:10px 14px;border-radius:8px;font-family:monospace;font-size:13px}
  button.primary{background:var(--em);color:#040706;font-weight:800;cursor:pointer;border:none}
  button.primary:hover{opacity:.9}
  .grid{display:grid;grid-template-columns:1.3fr 1fr;gap:22px}
  @media(max-width:800px){.grid{grid-template-columns:1fr}}
  .panel{background:var(--card);border:1px solid var(--bdr);border-radius:14px;padding:22px}
  .panel h2{font-family:monospace;font-size:14px;color:var(--am);margin-bottom:16px}
  .news-item{padding:12px 0;border-bottom:1px solid rgba(255,255,255,.07)}
  .news-item a{color:var(--txt);text-decoration:none;font-weight:600;font-size:14px;display:block}
  .news-item a:hover{color:var(--em)}
  .news-meta{font-family:monospace;font-size:11px;color:var(--mut);margin-top:4px}
  .brief-out{background:rgba(16,185,129,.08);border-left:3px solid var(--am);padding:16px;border-radius:8px;white-space:pre-wrap;font-size:14px;min-height:180px}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div><h1>🛡️ JOSH UPDATES // INTEL HUD</h1><div class="sub">DEFENSE, GEOPOLITICS &amp; SSB BRIEFING ENGINE • BY YASH "JOSH" RAJ</div></div>
    <a href="https://yashraj5285.github.io" target="_blank" style="color:var(--em);font-family:monospace;font-size:12px;text-decoration:none">← CMD_LOG PORTFOLIO</a>
  </header>
  <div class="controls">
    <select id="sector" onchange="loadIntel()">
      <option value="defense">Sector: Indian Defense &amp; DRDO</option>
      <option value="geopolitics">Sector: Global Geopolitics</option>
      <option value="aerospace">Sector: ISRO &amp; Aerospace</option>
    </select>
    <input id="apikey" type="password" placeholder="Paste Gemini API Key..." style="flex:1;min-width:220px" />
    <button class="primary" onclick="generateBrief()">⚡ GENERATE AI SSB BRIEF</button>
  </div>
  <div class="grid">
    <div class="panel"><h2>📡 INTERCEPTED SIGNALS (LIVE)</h2><div id="feed-list">Scanning...</div></div>
    <div class="panel"><h2>🧠 AI SSB TACTICAL SYNTHESIS</h2><div id="brief-box" class="brief-out">Paste your Gemini API key above and click "GENERATE AI SSB BRIEF" to synthesize today's takeaways and SSB Lecturette topics.</div></div>
  </div>
</div>
<script>
let currentHeadlines=[];
async function loadIntel(){
  const sec=document.getElementById("sector").value, list=document.getElementById("feed-list");
  list.innerHTML="Intercepting live RSS transmissions...";
  try{
    const res=await fetch(`/api/intel?sector=${sec}`), data=await res.json();
    currentHeadlines=data.items.map(i=>"- "+i.title);
    list.innerHTML=data.items.map((item,idx)=>`<div class="news-item"><a href="${item.link}" target="_blank">${idx+1}. ${item.title}</a><div class="news-meta">🕒 ${item.published}</div></div>`).join("");
  }catch(e){list.innerHTML="Signal disruption. Please retry.";}
}
async function generateBrief(){
  const box=document.getElementById("brief-box"), apiKey=document.getElementById("apikey").value.trim();
  const sector=document.getElementById("sector").options[document.getElementById("sector").selectedIndex].text;
  box.textContent="Synthesizing intelligence briefing via Gemini...";
  try{
    const res=await fetch("/api/intel",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({apiKey,sector,headlines:currentHeadlines})});
    const data=await res.json();
    box.textContent=data.brief||("Error: "+data.error);
  }catch(e){box.textContent="Transmission failed: "+e.message;}
}
loadIntel();
</script>
</body>
</html>"""

@app.route("/")
def index():
    return render_template_string(HTML)

@app.route("/api/intel", methods=["GET", "POST"])
def intel():
    if request.method == "GET":
        sector = request.args.get("sector", "defense")
        feed = feedparser.parse(FEEDS.get(sector, FEEDS["defense"]))
        items = [{"title": e.title, "published": e.get("published", "Recent"), "link": e.link} for e in feed.entries[:10]]
        return jsonify({"items": items})

    body = request.get_json(silent=True) or {}
    api_key = body.get("apiKey") or os.getenv("GEMINI_API_KEY", "")
    sector = body.get("sector", "Defense")
    headlines = body.get("headlines", [])
    if not api_key:
        return jsonify({"error": "Paste your Gemini API key in the input box above first."}), 400

    prompt = f"Military intelligence analyst SSB brief for {sector}:\n" + "\n".join(headlines) + "\nProvide: 1) Top 3 Strategic Takeaways 2) Impact on India's National Security 3) 1 Potential SSB Lecturette / GD Topic."
    try:
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        return jsonify({"brief": resp.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)
