from http.server import BaseHTTPRequestHandler
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

FEEDS = {
    "defense": "https://news.google.com/rss/search?q=Indian+Defense+DRDO+Armed+Forces&hl=en-IN&gl=IN&ceid=IN:en",
    "geopolitics": "https://news.google.com/rss/search?q=India+Geopolitics+Foreign+Policy&hl=en-IN&gl=IN&ceid=IN:en",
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
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        api_key = body.get("apiKey") or os.getenv("GEMINI_API_KEY", "")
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

        try:
            list_req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?key=" + api_key)
            with urllib.request.urlopen(list_req, timeout=10) as lr:
                models_data = json.loads(lr.read().decode("utf-8")).get("models", [])
            valid = [m["name"] for m in models_data if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m["name"].lower() and not any(x in m["name"].lower() for x in ["tts", "image", "audio", "lite"])]
            if not valid:
                valid = [m["name"] for m in models_data if "generateContent" in m.get("supportedGenerationMethods", [])]
            model_path = valid[0] if valid else "models/gemini-2.0-flash"

            gen_url = "https://generativelanguage.googleapis.com/v1beta/" + model_path + ":generateContent?key=" + api_key
            req = urllib.request.Request(gen_url, data=payload, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as r:
                res = json.loads(r.read().decode("utf-8"))
            text = res["candidates"][0]["content"]["parts"][0]["text"]
            self.wfile.write(json.dumps({"brief": text}).encode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            self.wfile.write(json.dumps({"error": f"HTTP {e.code}: {err_body}"}).encode("utf-8"))
        except Exception as e:
            self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
