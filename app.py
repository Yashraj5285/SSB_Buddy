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

MULTI_FEEDS = {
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
    "space": [
        "https://indiatimes.com",
        "https://thehindu.com"
    ]
}

FALLBACK_INTEL = {
    "defense": [
        {"title": "Indian Armed Forces accelerate theaterisation & tri-service joint logistics integration", "link": "https://mod.gov.in", "pubDate": "INTEL BRIEF", "source": "DEFENSE"},
        {"title": "DRDO successfully flight-tests indigenous long-range hypersonic & air-defence interceptor systems", "link": "https://drdo.gov.in", "pubDate": "INTEL BRIEF", "source": "DRDO"},
        {"title": "Indian Navy expands Mission-Based Deployments across Malacca Strait & Arabian Sea chokepoints", "link": "https://indiannavy.nic.in", "pubDate": "INTEL BRIEF", "source": "NAVY"},
        {"title": "IAF AMCA 5th-Gen fighter & Tejas Mk-1A indigenous squadron induction roadmap reviewed", "link": "https://indianairforce.nic.in", "pubDate": "INTEL BRIEF", "source": "IAF"}
    ],
    "pib": [
        {"title": "Ministry of Defence clears capital acquisition proposals under Buy (Indian-IDDM) category", "link": "https://pib.gov.in", "pubDate": "PIB DEFENCE", "source": "PIB"},
        {"title": "Border Roads Organisation (BRO) completes all-weather strategic tunnels along LAC", "link": "https://pib.gov.in", "pubDate": "PIB DEFENCE", "source": "PIB"},
        {"title": "iDEX Defence Innovation Challenge scales indigenous drone swarms & counter-UAS tech", "link": "https://pib.gov.in", "pubDate": "PIB DEFENCE", "source": "PIB"}
    ],
    "geopolitics": [
        {"title": "India balances Strategic Autonomy across QUAD, BRICS+, and Global South maritime partnerships", "link": "https://mea.gov.in", "pubDate": "MEA INTEL", "source": "GEOPOLITICS"},
        {"title": "Red Sea & Strait of Hormuz maritime security: India's energy corridor & diaspora contingency posture", "link": "https://mea.gov.in", "pubDate": "MEA INTEL", "source": "GEOPOLITICS"},
        {"title": "Neighbourhood First & SAGAR doctrine: Port infrastructure and HADR diplomacy in Indian Ocean Region", "link": "https://mea.gov.in", "pubDate": "MEA INTEL", "source": "GEOPOLITICS"}
    ],
    "space": [
        {"title": "ISRO Gaganyaan human spaceflight abort tests & Bharatiya Antariksh Station timeline", "link": "https://isro.gov.in", "pubDate": "ISRO INTEL", "source": "SPACE"},
        {"title": "Chandrayaan-4 sample return architecture & NavIC constellation expansion for strategic navigation", "link": "https://isro.gov.in", "pubDate": "ISRO INTEL", "source": "SPACE"},
        {"title": "IN-SPACe private launch vehicle milestones strengthen India's dual-use space capability", "link": "https://isro.gov.in", "pubDate": "ISRO INTEL", "source": "SPACE"}
    ]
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
        if self.path.startswith("/api/feeds") or self.path.startswith("/api/news"):
            sector = self.path.split("sector=")[1].split("&")[0] if "sector=" in self.path else "defense"
            urls = MULTI_FEEDS.get(sector, MULTI_FEEDS["defense"])
            items = []
            for feed_url in urls:
                try:
                    req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0 (compatible; SSBBuddy/1.0)"})
                    with urllib.request.urlopen(req, timeout=7) as resp:
                        root = ET.fromstring(resp.read())
                    for item in root.findall(".//item")[:10]:
                        title = (item.findtext("title") or "").strip()
                        link = (item.findtext("link") or "#").strip()
                        pub = (item.findtext("pubDate") or "LIVE").strip()[:16]
                        if title:
                            items.append({"title": title, "link": link, "pubDate": pub, "source": sector.upper()})
                    if items:
                        break
                except Exception:
                    continue
            if not items:
                items = FALLBACK_INTEL.get(sector, FALLBACK_INTEL["defense"])
            self._send_json({"signals": items, "items": items})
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
