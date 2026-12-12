import http.server
import socketserver
import json
import os
import urllib.request
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET

if os.path.exists(".env"):
    for line in open(".env"):
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.strip().split("=", 1)
            os.environ[k.strip()] = v.strip().strip('"').strip("'")

PORT = int(os.environ.get("PORT", 8000))

RSS_QUERIES = {
    "defense": "Indian+Armed+Forces+DRDO+Defence",
    "pib": "Ministry+of+Defence+India+PIB",
    "geopolitics": "India+Foreign+Policy+Geopolitics+Indo+Pacific",
    "space": "ISRO+Space+Technology+India"
}

class handler(http.server.SimpleHTTPRequestHandler):
    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/api/news"):
            sector = "defense"
            if "sector=" in self.path:
                sector = self.path.split("sector=")[1].split("&")[0]
            q = RSS_QUERIES.get(sector, RSS_QUERIES["defense"])
            feed_url = "https://google.com" + "/rss/search?q=" + q + "&hl=en-IN&gl=IN&ceid=IN:en"
            try:
                req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    xml_data = resp.read()
                root = ET.fromstring(xml_data)
                items = []
                for item in root.findall(".//item")[:14]:
                    title = item.findtext("title") or ""
                    link = item.findtext("link") or "#"
                    pub = item.findtext("pubDate") or "LIVE INTEL"
                    items.append({"title": title, "link": link, "pubDate": pub[:16], "source": sector.upper()})
                self._send_json({"items": items})
            except Exception:
                self._send_json({"items": []})
            return
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            try:
                length = int(self.headers.get("Content-Length", 0))
                raw = self.rfile.read(length).decode("utf-8") if length else "{}"
                data = json.loads(raw)

                mode = data.get("mode", "brief")
                topic = data.get("topic") or data.get("headline") or data.get("title") or ""
                transcript = data.get("transcript", "")
                api_key = (data.get("api_key") or os.environ.get("GEMINI_API_KEY", "")).strip()

                if mode == "parse_piq":
                    prompt = (
                        "Extract and organize all Personal Information Questionnaire (PIQ) details from the attached file/text into a structured SSB PIQ summary "
                        "(Name, Hometown/State, Education & Marks, Family, NCC/Sports/Extracurriculars, Positions of Responsibility, Hobbies, SSB Attempts, Why Armed Forces):\n\n" + transcript
                    )
                elif mode == "ppdt_eval":
                    prompt = f"You are an SSB Psychologist. Evaluate this PPDT/TAT story for Hero framing, positive actionable plot, practical outcome, and 15 OLQs:\nContext: {topic}\nStory:\n{transcript}"
                elif mode == "psych_eval":
                    prompt = f"You are an SSB Psychologist. Audit these WAT/SRT/SDT responses for officer-like positivity, speed of decision, social responsibility, and practical action:\n{transcript}"
                elif mode == "gto_eval":
                    prompt = f"You are an SSB GTO. Evaluate this Lecturette / GD / GPE plan on structure, prioritization, time-distance logic, and leadership:\nTopic: {topic}\nResponse:\n{transcript}"
                elif mode == "io_interview":
                    prompt = f"You are an SSB Interviewing Officer (IO). Based on this candidate's PIQ, ask 5 sharp rapid-fire questions and give brief model answer pointers:\nPIQ:\n{transcript}"
                else:
                    prompt = f"You are an SSB Briefing Officer. Give a crisp, structured SSB GD/Lecturette tactical brief (Background, India's Strategic Angle, Challenges, Way Forward) on:\n{topic}"

                if not api_key or "YourRealKey" in api_key or "YOUR_ACTUAL" in api_key:
                    offline = (
                        f"[OFFLINE SSB ASSESSOR — {mode.upper()}]\n"
                        f"• SUBJECT: {topic or 'SSB Tactical Drill'}\n"
                        f"• OLQ FOCUS: Effective Intelligence, Organizing Ability, Social Adaptability & Initiative.\n"
                        f"• FRAMEWORK: 1) Identify core objective & constraints. 2) Divide resources & assign sub-leaders. 3) Execute safely & verify outcome.\n"
                        f"• TIP: Paste a free AIzaSy... key from https://google.com via 🔑 API KEY."
                    )
                    self._send_json({"result": offline, "brief": offline})
                    return

                parts = [{"text": prompt}]
                if data.get("file_b64"):
                    parts.append({"inline_data": {"mime_type": data.get("mime_type", "image/jpeg"), "data": data["file_b64"]}})
                payload = {
                    "contents": [{"parts": parts}],
                    "generationConfig": {"thinkingConfig": {"thinkingBudget": 0}}
                }

                models = ["gemini-2.5-flash-preview-tts", "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-flash-image"]
                answer = None
                last_err = ""
                host = "https://generativelanguage." + "googleapis.com"
                path_prefix = "/v1beta/models/"

                for m in models:
                    try:
                        url = host + path_prefix + m + ":generateContent?key=" + api_key
                        req = urllib.request.Request(
                            url,
                            data=json.dumps(payload).encode("utf-8"),
                            headers={"Content-Type": "application/json"}
                        )
                        with urllib.request.urlopen(req, timeout=20) as resp:
                            res_data = json.loads(resp.read().decode("utf-8"))
                            answer = res_data["candidates"][0]["content"]["parts"][0]["text"]
                            break
                    except urllib.error.HTTPError as he:
                        last_err = f"{m} (HTTP {he.code}): {he.read().decode('utf-8', errors='ignore')[:160]}"
                    except Exception as ex:
                        last_err = f"{m}: {str(ex)}"

                if not answer:
                    answer = (
                        f"[OFFLINE FALLBACK — {mode.upper()}]\n"
                        f"• SUBJECT: {topic or 'SSB Evaluation'}\n"
                        f"• ACTION PLAN: Structure your response into Situation -> Resources/Constraints -> Priority Actions -> Positive Outcome.\n"
                        f"• API NOTE: {last_err}"
                    )
                self._send_json({"result": answer, "brief": answer})
            except Exception as fatal:
                self._send_json({"result": f"[SAFE HANDLER] {str(fatal)}", "brief": f"[SAFE HANDLER] {str(fatal)}"})
            return

        self.send_response(404)
        self.end_headers()

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"🎖 SSB Buddy HUD running at http://localhost:{PORT}")
        httpd.serve_forever()
