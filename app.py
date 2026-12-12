from http.server import BaseHTTPRequestHandler
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

FEEDS = {
    "defense": "https://news.google.com/rss/search?q=Indian+Defense+DRDO+Armed+Forces&hl=en-IN&gl=IN&ceid=IN:en",
    "geopolitics": "https://news.google.com/rss/search?q=India+Geopolitics+Foreign+Policy&hl=en-IN&gl=IN&ceid=IN:en",
    "pib": "https://news.google.com/rss/search?q=site:pib.gov.in+Defence+Ministry+of+Defence&hl=en-IN&gl=IN&ceid=IN:en",
    "aerospace": "https://news.google.com/rss/search?q=ISRO+Aerospace+Defense+Tech+India&hl=en-IN&gl=IN&ceid=IN:en"
}

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/intel":
            params = urllib.parse.parse_qs(parsed.query)
            sector = params.get("sector", ["defense"])[0]
            url = FEEDS.get(sector, FEEDS["defense"])
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                xml_data = r.read()
            root = ET.fromstring(xml_data)
            items = [
                {
                    "title": item.findtext("title", ""),
                    "published": item.findtext("pubDate", "Recent"),
                    "link": item.findtext("link", "#")
                }
                for item in root.findall(".//item")[:12]
            ]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"items": items}).encode("utf-8"))
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        with open("index.html", "rb") as f:
            self.wfile.write(f.read())

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        api_key = body.get("apiKey") or os.getenv("GEMINI_API_KEY", "")

        if parsed.path == "/api/prep":
            topic = body.get("topic", "General SSB Topic")
            self.send_response(200 if api_key else 400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if not api_key:
                self.wfile.write(json.dumps({"error": "Missing Gemini API key."}).encode("utf-8"))
                return
            prompt = (
                f"You are an SSB mentor helping a candidate prepare a 3-minute Lecturette on: '{topic}'.\n"
                f"Give a crisp, easy-to-memorize speaking outline:\n"
                f"1. **Opening Hook (20 sec)** — 2 strong opening sentences.\n"
                f"2. **3 Core Key Points (2 min)** — 3 bullet points with facts/examples.\n"
                f"3. **Conclusion & Way Forward (30 sec)** — 2 impactful closing sentences."
            )
        elif parsed.path == "/api/evaluate":
            topic = body.get("topic", "General Defense Topic")
            transcript = body.get("transcript", "").strip()
            duration = body.get("duration", 0)
            self.send_response(200 if (api_key and transcript) else 400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if not api_key:
                self.wfile.write(json.dumps({"error": "Missing Gemini API key."}).encode("utf-8"))
                return
            if not transcript:
                self.wfile.write(json.dumps({"error": "No speech transcript recorded. Speak into your mic first."}).encode("utf-8"))
                return
            prompt = (
                f"You are an SSB GTO (Group Testing Officer) evaluating a candidate's 3-minute Lecturette.\n"
                f"Topic: {topic}\nSpeaking Duration: {duration} seconds\nTranscript:\n{transcript}\n\n"
                f"Give a crisp, constructive SSB assessment with:\n"
                f"1. **Structure & Content Score (out of 10)**\n"
                f"2. **Strengths** (what went well)\n"
                f"3. **Issues Detected** (filler words, abrupt ending, missing intro/conclusion, pacing)\n"
                f"4. **2 Actionable Fixes** for the next drill."
            )
        else:
            sector = body.get("sector", "Defense")
            headlines = body.get("headlines", [])

            self.send_response(200 if api_key else 400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if not api_key:
                self.wfile.write(json.dumps({"error": "Missing Gemini API key."}).encode("utf-8"))
                return
            prompt = (
                f"You are a military intelligence analyst preparing an SSB candidate.\n"
                f"Analyze these latest headlines under '{sector}':\n" + "\n".join(headlines) +
                "\n\nProvide a sharp briefing with:\n"
                "1. **Top 3 Strategic Takeaways** (bullet points)\n"
                "2. **Impact on India's National Security / Tech Posture** (2 sentences)\n"
                "3. **1 Potential SSB Lecturette / GD Topic** based on today's news."
            )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")

        models_chain = [
            "gemini-3.5-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
            "gemini-flash-latest"
        ]
        last_err = "No models responded."
        success = False
        try:
            for m in models_chain:
                try:
                    gen_url = "https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent?key=" + api_key
                    req = urllib.request.Request(gen_url, data=payload, headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=8) as r:
                        res = json.loads(r.read().decode("utf-8"))
                    text = res["candidates"][0]["content"]["parts"][0]["text"]
                    self.wfile.write(json.dumps({"brief": text, "model": m}).encode("utf-8"))
                    success = True
                    break
                except urllib.error.HTTPError as he:
                    last_err = f"{m} -> HTTP {he.code}"
                    continue
                except Exception as ex:
                    last_err = f"{m} -> {str(ex)}"
                    continue
            if not success:
                self.wfile.write(json.dumps({"error": f"All fallback models failed. Last status: {last_err}"}).encode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            self.wfile.write(json.dumps({"error": f"HTTP {e.code}: {err_body}"}).encode("utf-8"))
        except Exception as e:
            self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
