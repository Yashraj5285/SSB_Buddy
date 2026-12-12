import os
import json
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash"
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
    items = []
    seen = set()
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) SSBBuddy/4.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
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
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "ERROR: GEMINI_API_KEY environment variable not set on server."
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "maxOutputTokens": 950}
    }).encode("utf-8")

    last_err = "Unknown error"
    for model in GEMINI_MODELS:
        url = f"https://googleapis.com{model}:generateContent?key={api_key}"
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=22) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return text
        except urllib.error.HTTPError as e:
            last_err = f"{model} HTTP {e.code}"
            continue
        except Exception as e:
            last_err = f"{model} {str(e)}"
            continue
    return f"AI Fallback Exhausted ({last_err}). Check API quota or key."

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
            sector = "defense"
            if "sector=" in self.path:
                sector = self.path.split("sector=")[1].split("&")[0]
            signals = fetch_rss(sector)
            self._send_json(200, {"signals": signals})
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
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)

        if self.path == "/api/brief":
            sector = data.get("sector", "DEFENSE").upper()
            headlines = data.get("headlines", [])[:8]
            joined = "\n".join(f"- {h}" for h in headlines) or "No live headlines fetched."
            prompt = (
                f"You are an Indian Armed Forces SSB Mentor & Strategic Analyst. Analyze these {sector} headlines:\n{joined}\n\n"
                "Provide a crisp tactical SSB briefing with:\n"
                "1. KEY STRATEGIC TAKEAWAYS (3 bullet points with facts)\n"
                "2. NATIONAL SECURITY POSTURE IMPACT\n"
                "3. POTENTIAL SSB LECTURETTE & GD TOPIC + 2-LINE OPENING STANCE."
            )
            self._send_json(200, {"brief": call_gemini(prompt)})
            return

        if self.path == "/api/ssb_ai":
            mode = data.get("mode", "prep_outline")
            topic = data.get("topic", "Indian Defence Modernization")
            transcript = data.get("transcript", "")
            wpm = data.get("wpm", 0)

            if mode == "prep_outline":
                prompt = (
                    f"Create a crisp 3-Minute SSB Lecturette Prep Sheet for the topic: '{topic}'.\n"
                    "Structure strictly into:\n"
                    "• HOOK / DEFINITION (15 sec)\n"
                    "• 3 CORE PILLARS WITH HARD FACTS/DATA (2 min)\n"
                    "• CHALLENGES & WAY FORWARD FOR INDIA (30 sec)\n"
                    "• POWERFUL CONCLUSION (15 sec). Keep bullets punchy and easy to memorize in 3 minutes."
                )
            elif mode == "gto_eval":
                prompt = (
                    f"You are a senior GTO at an Indian SSB Board evaluating a 3-minute Lecturette on '{topic}'.\n"
                    f"Measured Pace: {wpm} WPM.\nTranscript:\n\"{transcript}\"\n\n"
                    "Evaluate strictly on:\n"
                    "1. STRUCTURE & CLARITY (Intro -> Body -> Conclusion)\n"
                    "2. FACTUAL DEPTH & LOGICAL FLOW\n"
                    "3. POWER OF EXPRESSION & PACE FEEDBACK (Ideal SSB pace is 110-140 WPM)\n"
                    "4. SCORE OUT OF 10 + TOP 2 ACTIONABLE FIXES."
                )
            elif mode == "io_grill":
                prompt = (
                    f"You are an experienced Interviewing Officer (IO) at an SSB Board. A candidate just spoke on '{topic}'.\n"
                    f"Their transcript was:\n\"{transcript}\"\n\n"
                    "Fire 3 sharp, realistic cross-examination follow-up questions to test their depth, presence of mind, and logical consistency. "
                    "After each question, add a 1-line '[IO Hint: what a recommended candidate answers]'."
                )
            elif mode == "signal_angle":
                prompt = (
                    f"For an SSB candidate, break down this news headline in 3 crisp bullets:\n'{topic}'\n"
                    "1. CORE CONTEXT (What happened)\n"
                    "2. WHY IT MATTERS FOR INDIA'S SECURITY / ECONOMY\n"
                    "3. LIKELY IO RAPID-FIRE QUESTION ON THIS."
                )
            elif mode == "ppdt_eval":
                prompt = (
                    f"You are an SSB Stage-1 Assessor evaluating a PPDT story.\n"
                    f"Scenario Prompt: {topic}\n"
                    f"Candidate Box & Story:\n{transcript}\n\n"
                    "Evaluate strictly on:\n"
                    "1. PERCEPTION & CHARACTER BOX ALIGNMENT (Age/Sex/Mood/Action clarity)\n"
                    "2. HERO IDENTIFICATION & CONSTRUCTIVE ACTION (Did the hero solve the problem practically?)\n"
                    "3. OUTCOME & 1-MINUTE NARRATION READINESS (Score /10 + 2 crisp fixes)."
                )
            elif mode == "wat_eval":
                prompt = (
                    f"You are an SSB Psychologist evaluating a 15-second Word Association Test (WAT) batch:\n{transcript}\n\n"
                    "For each word-sentence pair, rate OLQ projection (Positive Action vs Passive/Preachy), flag weak responses, and rewrite them into crisp, natural officer-like sentences."
                )
            elif mode == "srt_eval":
                prompt = (
                    f"You are an SSB Psychologist evaluating Situation Reaction Test (SRT) responses:\n{transcript}\n\n"
                    "Grade each response on Practicality, Speed of Action, Resourcefulness, and Completeness. Give an overall score /10 and sharper model responses."
                )
            elif mode == "gd_spar":
                prompt = (
                    f"You are moderating an SSB Group Discussion on: '{topic}'.\n"
                    f"Candidate's Opening Point:\n{transcript}\n\n"
                    "Simulate 2 rival SSB candidates responding realistically (one supportive with hard data, one challenging with a sharp counter-perspective), then give the candidate a 2-line GTO tip on how to steer the group toward consensus."
                )
            elif mode == "io_interview":
                prompt = (
                    f"You are a senior SSB Interviewing Officer (IO) conducting a Personal Interview.\n"
                    f"Candidate PIQ & SDT Profile:\n{transcript}\n\n"
                    f"Recent Pinned Current Affairs / Focus: {topic}\n\n"
                    "Generate a realistic 6-question IO Rapid-Fire sequence tailored directly to their schooling/NCC, hometown, sports/hobbies, and current defense affairs, followed by 3 crisp '[IO Assessment Tips]' on answering under stress."
                )
            else:
                prompt = f"Give 3 SSB points on {topic}"

            self._send_json(200, {"result": call_gemini(prompt)})
            return

        self._send_json(404, {"error": "Unknown endpoint"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"SSB Buddy HUD running at http://localhost:{port}")
    HTTPServer(("0.0.0.0", port), handler).serve_forever()
