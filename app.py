import http.server
import socketserver
import json
import os
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

def load_env():
    if os.path.exists(".env"):
        for line in open(".env"):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.strip().split("=", 1)
                val = v.strip().strip('"').strip("'")
                if val and "PASTE_YOUR" not in val and "YourRealKey" not in val:
                    os.environ[k.strip()] = val

load_env()
PORT = int(os.environ.get("PORT", 8000))

RSS_QUERIES = {
    "defense": "Indian+Armed+Forces+DRDO+Defence",
    "pib": "Ministry+of+Defence+India+PIB",
    "geopolitics": "India+Foreign+Policy+Geopolitics+Indo+Pacific",
    "space": "ISRO+Space+Technology+India"
}

def smart_offline_brief(mode, topic, transcript):
    subj = topic or "National Security & Armed Forces Strategy"
    if mode == "ppdt_eval":
        return (
            f"🎖 SSB PSYCHOLOGIST AUDIT (OFFLINE ENGINE)\n"
            f"• STORY LENGTH: {len(transcript.split())} words (Target: 90–120 words).\n"
            f"• HERO & ACTION CHECK: Ensure your main character is clearly defined (age/gender/mood), identifies the root problem immediately, mobilizes local resources/teamwork, and achieves a realistic, positive resolution.\n"
            f"• OLQs REFLECTED: Effective Intelligence, Organizing Ability, Initiative & Sense of Responsibility."
        )
    if mode == "io_interview":
        return (
            f"🎖 IO RAPID-FIRE QUESTION BANK (BASED ON YOUR PIQ)\n"
            f"1. Walk me through your daily routine and how you balance academics with physical fitness.\n"
            f"2. Which position of responsibility tested your decision-making under pressure?\n"
            f"3. What are two weaknesses you are actively working to improve?\n"
            f"4. Why do you prefer the Armed Forces over a corporate career in your degree stream?\n"
            f"5. Tell me about a recent geopolitical development affecting India's borders."
        )
    return (
        f"🎖 SSB TACTICAL BRIEFING: {subj.upper()}\n\n"
        f"1. STRATEGIC CONTEXT & BACKGROUND:\n"
        f"• {subj} directly impacts India's national security, regional stability, and multi-domain operational readiness.\n\n"
        f"2. INDIA'S CORE INTERESTS & INITIATIVES:\n"
        f"• Strengthening indigenous capability (Atmanirbhar Bharat), safeguarding sea lines of communication / border infrastructure, and maintaining strategic autonomy.\n\n"
        f"3. KEY CHALLENGES:\n"
        f"• Asymmetric threats, supply-chain dependencies, rapid technological modernization, and multi-front coordination.\n\n"
        f"4. WAY FORWARD & SSB GD LEAD:\n"
        f"• Focus on tri-service jointness, R&D investment, diplomatic balancing, and civil-military synergy.\n"
        f"• PROBABLE IO QUESTION: 'As a young officer, how does {subj} affect operational planning on the ground?'"
    )

def call_gemini_auto(api_key, payload):
    host = "https://generativelanguage." + "googleapis.com"
    # Step 1: Discover active generateContent models directly from your API key
    models = []
    try:
        list_url = host + "/v1beta/models?key=" + api_key
        req = urllib.request.Request(list_url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            mdata = json.loads(resp.read().decode("utf-8"))
            for m in mdata.get("models", []):
                name = m.get("name", "").replace("models/", "")
                methods = m.get("supportedGenerationMethods", [])
                if "generateContent" in methods and "gemini" in name and "flash" in name:
                    models.append(name)
    except Exception:
        pass

    if not models:
        models = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-latest", "gemini-pro-latest"]

    last_err = ""
    for m in models[:5]:
        try:
            gen_url = host + "/v1beta/models/" + m + ":generateContent?key=" + api_key
            req = urllib.request.Request(
                gen_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                return res["candidates"][0]["content"]["parts"][0]["text"], None
        except urllib.error.HTTPError as he:
            last_err = f"{m} HTTP {he.code}: {he.read().decode('utf-8', errors='ignore')[:140]}"
        except Exception as ex:
            last_err = f"{m}: {str(ex)}"
    return None, last_err

class handler(http.server.SimpleHTTPRequestHandler):
    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/feeds") or self.path.startswith("/api/news"):
            sector = self.path.split("sector=")[1].split("&")[0] if "sector=" in self.path else "defense"
            q = RSS_QUERIES.get(sector, RSS_QUERIES["defense"])
            feed_url = urllib.parse.urlunparse(("https", "https://google.com", "/rss/search", "", f"q={q}&hl=en-IN&gl=IN&ceid=IN:en", ""))
            try:
                req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    root = ET.fromstring(resp.read())
                items = []
                for item in root.findall(".//item")[:14]:
                    items.append({
                        "title": item.findtext("title") or "",
                        "link": item.findtext("link") or "#",
                        "pubDate": (item.findtext("pubDate") or "LIVE")[:16],
                        "source": sector.upper()
                    })
                self._send_json({"signals": items, "items": items})
            except Exception:
                self._send_json({"signals": [], "items": []})
            return
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            try:
                length = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                load_env()

                mode = data.get("mode", "brief")
                topic = data.get("topic") or data.get("headline") or data.get("title") or ""
                transcript = data.get("transcript", "")
                api_key = (data.get("api_key") or os.environ.get("GEMINI_API_KEY", "")).strip()

                if mode == "parse_piq":
                    prompt = "Extract and organize all PIQ details into a clean structured SSB PIQ summary:\n\n" + transcript
                elif mode == "ppdt_eval":
                    prompt = f"You are an SSB Psychologist. Evaluate this PPDT/TAT story for Hero framing, positive action, and 15 OLQs:\nContext: {topic}\nStory:\n{transcript}"
                elif mode == "psych_eval":
                    prompt = f"You are an SSB Psychologist. Audit these WAT/SRT/SDT responses for OLQs:\n{transcript}"
                elif mode == "gto_eval":
                    prompt = f"You are an SSB GTO. Evaluate this Lecturette / GD / GPE plan:\nTopic: {topic}\nResponse:\n{transcript}"
                elif mode == "io_interview":
                    prompt = f"You are an SSB IO. Ask 5 tailored rapid-fire interview questions with brief pointers based on this PIQ:\n{transcript}"
                else:
                    prompt = f"You are an SSB Briefing Officer. Give a crisp, structured SSB GD/Lecturette brief (Background, India's Angle, Challenges, Way Forward, 2 IO Questions) on:\n{topic}"

                if not api_key or not api_key.startswith("AIza"):
                    ans = smart_offline_brief(mode, topic, transcript)
                    self._send_json({"result": ans, "brief": ans})
                    return

                parts = [{"text": prompt}]
                if data.get("file_b64"):
                    parts.append({"inline_data": {"mime_type": data.get("mime_type", "image/jpeg"), "data": data["file_b64"]}})
                payload = {"contents": [{"parts": parts}]}

                answer, err = call_gemini_auto(api_key, payload)
                if not answer:
                    answer = smart_offline_brief(mode, topic, transcript) + f"\n\n[API Diagnostic: {err}]"
                self._send_json({"result": answer, "brief": answer})
            except Exception as fatal:
                ans = smart_offline_brief("brief", "SSB Tactical Drill", "")
                self._send_json({"result": ans, "brief": ans})
            return

        self.send_response(404)
        self.end_headers()

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"🎖 SSB Buddy HUD running at http://localhost:{PORT}")
        httpd.serve_forever()
