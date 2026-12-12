import os
if os.path.exists(".env"):
    for line in open(".env"):
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.strip().split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

if os.path.exists(".env"):
    for line in open(".env"):
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.strip().split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash"
]

RSS_FEEDS = {
    "defense": [
        "https://thehindu.com",
        "https://indiatimes.com"
    ],
    "pib": [
        "https://pib.gov.in",
        "https://thehindu.com"
    ],
    "geopolitics": [
        "https://thehindu.com",
        "https://indiatimes.com"
    ],
    "isro": [
        "https://thehindu.com",
        "https://indiatimes.com"
    ]
}

FALLBACK_SIGNALS = {
    "defense": [
        {"title": "DRDO & Armed Forces accelerate indigenous drone swarm and air-defence integration", "link": "https://pib.gov.in", "pubDate": "Tactical Brief", "sector": "DEFENSE"},
        {"title": "Integrated Theatre Commands roadmap: Tri-service logistics and jointness milestones", "link": "https://pib.gov.in", "pubDate": "Tactical Brief", "sector": "DEFENSE"},
        {"title": "Indian Navy expands Indian Ocean Region (IOR) surveillance & anti-piracy patrols", "link": "https://pib.gov.in", "pubDate": "Tactical Brief", "sector": "DEFENSE"}
    ],
    "pib": [
        {"title": "Ministry of Defence clears capital acquisition proposals under Atmanirbhar Bharat", "link": "https://pib.gov.in", "pubDate": "PIB Release", "sector": "PIB"},
        {"title": "Border Roads Organisation (BRO) fast-tracks all-weather forward connectivity along LAC", "link": "https://pib.gov.in", "pubDate": "PIB Release", "sector": "PIB"}
    ],
    "geopolitics": [
        {"title": "Strait of Hormuz chokepoint tensions: Energy security & 9M Indian Gulf diaspora contingency", "link": "https://mea.gov.in", "pubDate": "Geo Intel", "sector": "GEOPOLITICS"},
        {"title": "Pax Silica & Semiconductor supply chains: India balances strategic autonomy with tech access", "link": "https://mea.gov.in", "pubDate": "Geo Intel", "sector": "GEOPOLITICS"}
    ],
    "isro": [
        {"title": "Gaganyaan & Chandrayaan-4 dual-stack LVM-3 lunar docking architecture progress", "link": "https://isro.gov.in", "pubDate": "Space Intel", "sector": "ISRO"}
    ]
}

def fetch_rss(sector):
    urls = RSS_FEEDS.get(sector, RSS_FEEDS["defense"])
    items, seen = [], set()
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) SSBBuddy/4.0"})
            with urllib.request.urlopen(req, timeout=7) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:10]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "#").strip()
                pub = (item.findtext("pubDate") or "Recent").strip()
                if title and title not in seen:
                    seen.add(title)
                    items.append({"title": title, "link": link, "pubDate": pub, "sector": sector.upper()})
        except Exception:
            continue
    return items[:12] if items else FALLBACK_SIGNALS.get(sector, FALLBACK_SIGNALS["defense"])

def call_gemini(prompt):
    api_key = (data.get("api_key") or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not api_key:
        return "ERROR: GEMINI_API_KEY is not set. Run: export GEMINI_API_KEY='your_key' and restart python3 app.py."
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "maxOutputTokens": 1000}
    }).encode("utf-8")

    last_err = "Unknown error"
    for model in GEMINI_MODELS:
        url = f"https://googleapis.com{model}:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=22) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")[:160]
            last_err = f"{model} HTTP {e.code}: {err_body}"
            continue
        except Exception as e:
            last_err = f"{model} {str(e)}"
            continue
    return f"AI Fallback Exhausted ({last_err}). Verify your GEMINI_API_KEY in Google AI Studio."

class handler(BaseHTTPRequestHandler):
    def _send_json(self, code, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/feeds"):
            sector = self.path.split("sector=")[1].split("&")[0] if "sector=" in self.path else "defense"
            self._send_json(200, {"signals": fetch_rss(sector)})
            return

        file_path = "index.html" if self.path in ("/", "") else self.path.lstrip("/")
        if os.path.isfile(file_path):
            ctype = "text/html; charset=utf-8" if file_path.endswith(".html") else "text/plain"
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            self._send_json(404, {"error": f"Path not found: {self.path}"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)

        if self.path == "/api/brief":
            sector = data.get("sector", "DEFENSE").upper()
            headlines = data.get("headlines", [])[:8]
            joined = "\n".join(f"- {h}" for h in headlines) or "No live headlines fetched."
            prompt = (
                f"You are an Indian Armed Forces SSB Mentor. Analyze these {sector} headlines:\n{joined}\n\n"
                "Provide:\n1. KEY STRATEGIC TAKEAWAYS (3 bullets)\n2. NATIONAL SECURITY IMPACT\n3. LIKELY SSB LECTURETTE/GD TOPIC + 2-LINE OPENING STANCE."
            )
            self._send_json(200, {"brief": call_gemini(prompt), "result": call_gemini(prompt)})
            return

        if self.path == "/api/ssb_ai":
            mode = data.get("mode", "prep_outline")
            topic = data.get("topic", "Indian Defence Modernization")
            transcript = data.get("transcript", "")
            wpm = data.get("wpm", 0)

            prompts = {
                "prep_outline": f"Create a 3-Minute SSB Lecturette Prep Sheet for '{topic}':\n• HOOK / DEFINITION (15s)\n• 3 CORE PILLARS WITH HARD DATA (2m)\n• CHALLENGES & WAY FORWARD FOR INDIA (30s)\n• CONCLUSION (15s).",
                "gto_eval": f"As a senior SSB GTO, evaluate this 3-min Lecturette on '{topic}' (Pace: {wpm} WPM):\n\"{transcript}\"\nGrade Structure, Factual Depth, Expression/Pace (ideal 110-140 WPM), Score /10, and Top 2 Fixes.",
                "io_grill": f"As an SSB Interviewing Officer, fire 3 sharp cross-examination questions on '{topic}' based on:\n\"{transcript}\"\nAfter each question, add a 1-line '[Recommended Answer Strategy]'.",
                "signal_angle": f"Break down this headline for an SSB candidate in 3 crisp bullets:\n'{topic}'\n1. CORE CONTEXT\n2. INDIA SECURITY/ECONOMIC IMPACT\n3. LIKELY IO RAPID-FIRE QUESTION.",
                "ppdt_eval": f"As an SSB Stage-1 Assessor, evaluate this PPDT Box & Story for scenario '{topic}':\n{transcript}\nGrade Perception alignment, Hero action, Practicality, Score /10, and 2 fixes.",
                "wat_eval": f"As an SSB Psychologist, evaluate these 15-sec WAT responses for OLQs:\n{transcript}\nFlag weak/preachy lines and provide sharper officer-like alternatives.",
                "srt_eval": f"As an SSB Psychologist, grade these SRT responses on Practicality, Speed, and Completeness (Score /10 + model answers):\n{transcript}",
                "gd_spar": f"Moderate an SSB Group Discussion on '{topic}' starting from:\n{transcript}\nWrite 2 rival candidate responses (one supportive with data, one counter-argument) + a 2-line GTO tip.",
                "io_interview": f"As a senior SSB IO, generate a 6-question Rapid-Fire Interview tailored to this PIQ/SDT:\n{transcript}\nFocus areas: {topic}. Include 3 '[IO Stress-Test Tips]'."
            }
            prompt = prompts.get(mode, f"Provide 3 crisp SSB officer-level points on: {topic}\n{transcript}")
            reply = call_gemini(prompt)
            self._send_json(200, {"result": reply, "brief": reply})
            return

        self._send_json(404, {"error": f"Unknown API endpoint: {self.path}"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"SSB Buddy HUD running at http://localhost:{port}")
    HTTPServer(("0.0.0.0", port), handler).serve_forever()
