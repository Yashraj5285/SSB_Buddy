from http.server import BaseHTTPRequestHandler
import socketserver, json, os, urllib.request, urllib.error, xml.etree.ElementTree as ET

def load_env():
    if os.path.exists(".env"):
        for line in open(".env"):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.strip().split("=", 1)
                val = v.strip().strip('"').strip("'")
                if val and "PASTE_YOUR" not in val:
                    os.environ[k.strip()] = val

load_env()
PORT = int(os.environ.get("PORT", 8000))

FEEDS = {
    "defense": "https://thehindu.com",
    "pib": "https://indiatimes.com",
    "geopolitics": "https://thehindu.com",
    "space": "https://thehindu.com"
}

BACKUP = {
    "defense": [
        {"title": "Indian Armed Forces accelerate theaterisation & tri-service joint logistics integration", "link": "https://mod.gov.in", "pubDate": "DEFENSE", "source": "DEFENSE"},
        {"title": "DRDO flight-tests indigenous long-range air-defence & hypersonic interceptor systems", "link": "https://drdo.gov.in", "pubDate": "DRDO", "source": "DEFENSE"},
        {"title": "Indian Navy expands Mission-Based Deployments across Indian Ocean chokepoints", "link": "https://indiannavy.nic.in", "pubDate": "NAVY", "source": "DEFENSE"}
    ],
    "pib": [
        {"title": "Ministry of Defence clears capital acquisition proposals under Buy (Indian-IDDM) category", "link": "https://pib.gov.in", "pubDate": "PIB", "source": "PIB"},
        {"title": "Border Roads Organisation completes all-weather strategic tunnels along LAC", "link": "https://pib.gov.in", "pubDate": "PIB", "source": "PIB"}
    ],
    "geopolitics": [
        {"title": "India balances Strategic Autonomy across QUAD, BRICS+, and Global South partnerships", "link": "https://mea.gov.in", "pubDate": "MEA", "source": "GEOPOLITICS"},
        {"title": "Strait of Hormuz & Red Sea maritime security: India's energy corridor contingency posture", "link": "https://mea.gov.in", "pubDate": "MEA", "source": "GEOPOLITICS"}
    ],
    "space": [
        {"title": "ISRO Gaganyaan human spaceflight abort tests & Bharatiya Antariksh Station timeline", "link": "https://isro.gov.in", "pubDate": "ISRO", "source": "SPACE"},
        {"title": "Chandrayaan-4 sample return architecture & NavIC constellation expansion", "link": "https://isro.gov.in", "pubDate": "ISRO", "source": "SPACE"}
    ]
}

def offline_brief(mode, topic, transcript):
    subj = topic or "National Security & Armed Forces Strategy"
    return (
        f"🎖 SSB TACTICAL BRIEFING: {subj.upper()}\n\n"
        f"1. CONTEXT: {subj} directly impacts India's national security and regional stability.\n"
        f"2. INDIA'S INTERESTS: Strengthening Atmanirbhar Bharat defence capability and strategic autonomy.\n"
        f"3. CHALLENGES: Asymmetric threats, rapid tech modernization, and multi-front coordination.\n"
        f"4. WAY FORWARD: Tri-service jointness, indigenous R&D, and civil-military synergy."
    )

def ask_gemini(api_key, payload):
    host = "https://googleapis.com"
    models = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-flash-latest", "gemini-pro-latest"]
    try:
        req = urllib.request.Request(f"{host}/v1beta/models?key={api_key}")
        mdata = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())
        live = [m["name"].replace("models/", "") for m in mdata.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m["name"]]
        if live: models = live[:4]
    except Exception:
        pass
    err = ""
    for m in models:
        try:
            req = urllib.request.Request(f"{host}/v1beta/models/{m}:generateContent?key={api_key}", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            res = json.loads(urllib.request.urlopen(req, timeout=25).read().decode())
            return res["candidates"][0]["content"]["parts"][0]["text"], None
        except Exception as e:
            err = f"{m}: {e}"
    return None, err


def handle_room_api(path, method, raw_body=b""):
    import time
    if "room=" not in path:
        return None
    code = "".join(c for c in path.split("room=")[1].split("&")[0].upper() if c.isalnum() or c == "-")[:16]
    if not code:
        return {"ok": False, "error": "Invalid code"}
    rfile = f"/tmp/ssb_room_{code}.json"
    room = json.load(open(rfile)) if os.path.exists(rfile) else {"code": code, "members": 0, "host_name": "Host Cadet", "guest_name": "", "drill": None, "stories": {}, "chat": [], "updated": time.time()}
    if method == "POST":
        d = json.loads(raw_body.decode() or "{}")
        act = d.get("action")
        cname = str(d.get("name") or "").strip()[:28]
        if act == "create":
            room = {"code": code, "members": 1, "host_name": cname or "Host Cadet", "guest_name": "", "drill": None, "stories": {}, "chat": [{"sender": "SYSTEM", "text": f"{cname or 'Host Cadet'} created Room {code}"}], "updated": time.time()}
        elif act == "join":
            room["members"] = 2
            room["guest_name"] = cname or "Buddy Cadet"
            room["chat"].append({"sender": "SYSTEM", "text": f"{room['guest_name']} joined & connected!"})
        elif act == "drill":
            room["drill"] = {"mode": d.get("mode", "ppdt"), "idx": int(d.get("idx", 0)), "img": d.get("img", ""), "ts": time.time()}
            label = "Custom Uploaded Slide" if d.get("img") else f"Slide #{int(d.get('idx',0))+1}"
            room["chat"].append({"sender": "SYNC", "text": f"Started shared {d.get('mode','PPDT').upper()} ({label})"})
        elif act == "story":
            room["stories"][d.get("role", "buddy")] = {"text": d.get("text", ""), "ts": time.time()}
            room["chat"].append({"sender": (cname or d.get("role", "CADET")).upper(), "text": "Shared completed story for review!"})
        elif act == "chat" and d.get("text"):
            room["chat"].append({"sender": (cname or d.get("role", "CADET")).upper(), "text": str(d.get("text"))[:300]})
        room["chat"] = room["chat"][-30:]
        room["updated"] = time.time()
        json.dump(room, open(rfile, "w"))
    return {"ok": True, "room": room}

class handler(BaseHTTPRequestHandler):
    def _json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        rm = handle_room_api(self.path, 'GET')
        if rm is not None: return self._json(rm)
        sec = self.path.split("sector=")[1].split("&")[0] if "sector=" in self.path else "defense"
        items = []
        try:
            req = urllib.request.Request(FEEDS.get(sec, FEEDS["defense"]), headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=8).read())
            for it in root.findall(".//item")[:12]:
                t = (it.findtext("title") or "").strip()
                if t:
                    items.append({"title": t, "link": (it.findtext("link") or "#").strip(), "pubDate": (it.findtext("pubDate") or "LIVE")[:16], "source": sec.upper()})
        except Exception:
            pass
        if not items:
            items = BACKUP.get(sec, BACKUP["defense"])
        self._json({"signals": items, "items": items})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n).decode()) if n else {}
            load_env()
            mode = data.get("mode", "brief")
            topic = data.get("topic") or data.get("headline") or data.get("title") or ""
            transcript = data.get("transcript", "")
            key = (data.get("api_key") or os.environ.get("GEMINI_API_KEY", "")).strip()
            if mode == "ppdt_fishmarket_gd":
                prompt = (
                    f"You are an SSB Stage-1 Screening Board (Psychologist, GTO & IO) observing a chaotic 15-candidate PPDT Group Discussion.\n"
                    f"Candidate's Written PPDT Story:\n{topic}\n\nCandidate's GD Intervention:\n{transcript}\n\n"
                    "1. SIMULATE 4 COMPETING CHEST NUMBERS (Chest 2, 7, 11, 14) arguing different characters/ages/moods.\n"
                    "2. STAGE-1 SCREENING VERDICT (SCREENED IN / BORDERLINE / SCREENED OUT) & SCORE (/100): Calmness in Fish-Market (/35), Theme Convergence (/35), Leadership Without Shouting (/30).\n"
                    "3. EXACT 20-SECOND WINNING INTERVENTION to unite the group and get nominated as Common Story Narrator."
                )
            elif mode == "blind_io_stress":
                prompt = (
                    f"You are a Senior SSB Interviewing Officer grading a candidate's Blind Audio Rapid-Fire response.\n"
                    f"Questions Fired Aloud:\n{topic}\n\nCandidate's Spoken Reply:\n{transcript}\n\n"
                    "Grade strictly out of 100:\n"
                    "1. SEQUENCE RECALL & MEMORY (/35): Did they answer all rapid-fire questions in order without forgetting any?\n"
                    "2. COMPOSURE & HONESTY UNDER PRESSURE (/35): Any contradiction, hesitation, or over-justification?\n"
                    "3. OLQ SNAPSHOT & 2 IO FOLLOW-UP TRAPS (/30): Give 2 sharp follow-up grill questions based on their reply."
                )
            elif mode == "gd_sparring_audit":
                prompt = (
                    f"You are an SSB GTO moderating a 10-candidate Group Discussion on: {topic}.\n"
                    f"Simulate 3 realistic co-candidates (Chest No. 4, Chest No. 9, Chest No. 14) arguing different leads, "
                    f"then grade the user's GD intervention:\n{transcript}\n\n"
                    "Output:\n1. CO-CANDIDATES' COUNTER-POINTS (Chest 4, 9, 14)\n"
                    "2. GTO GD SCORECARD (/100): Group Adaptability & Co-operation (/35), Logical Substance (/35), Polite Entry & Consensus Building (/30)\n"
                    "3. 2 SHARPER PHRASES to steer the group without sounding aggressive."
                )
            elif mode == "command_task_eval":
                prompt = (
                    f"You are an SSB GTO testing a candidate's Command Task leadership.\n"
                    f"Obstacle Scenario: {topic}\nCandidate's Briefing & Subordinate Plan:\n{transcript}\n\n"
                    "Grade strictly out of 100:\n1. PHYSICS & LOAD/FULCRUM LOGIC (/35)\n2. SUBORDINATE BRIEFING & COMMAND CLARITY (/35)\n3. GTO STRESS VARIATION (give 1 sudden rule change like 'Red rope is now out of bounds—what next?')."
                )
            elif mode == "av_delivery_audit":
                prompt = f"SSB GTO & IO grading recorded video+speech.\nTopic: {topic}\n{transcript}\nScore /100: 1. Posture & Eye Contact (/30) 2. Vocal Pace & Fillers (/25) 3. Content & OLQs (/30) 4. 3 Fixes (/15)."
            elif mode == "board_conference":
                prompt = (
                    "You are the SSB Board President conducting the Day-5 Final Board Conference alongside the Psychologist, GTO, and Interviewing Officer.\n"
                    f"Candidate Dossier & Multi-Assessor Inputs:\n{transcript}\n\n"
                    "Evaluate cross-assessor consistency across Psych (TAT/WAT/SRT/SDT), GTO (Lecturette/GPE), and IO (PIQ) and deliver:\n"
                    "1. BOARD CONFERENCE VERDICT: 'RECOMMENDED' or 'BORDERLINE — DEEP CROSS-EXAMINATION REQUIRED' with confidence %\n"
                    "2. CROSS-ASSESSOR CONSISTENCY AUDIT: Check if self-image (PIQ/SDT) matches subconscious actions (TAT/SRT) and ground execution (GPE/Lecturette).\n"
                    "3. 3 TOUGH BOARD PRESIDENT CONFERENCE QUESTIONS: Sharp, realistic questions probing any weak OLQ or discrepancy.\n"
                    "4. MODEL WINNING ANSWERS: Crisp, honest, officer-like ways to answer those 3 conference questions."
                )
            elif mode == "gpe_gto_eval":
                prompt = (
                    f"You are a Senior SSB GTO grading a candidate's Group Planning Exercise (GPE) Individual Written Solution.\n"
                    f"GPE Model Brief:\n{topic}\n\nCandidate's Tactical Plan:\n{transcript}\n\n"
                    f"Grade strictly out of 100 across real SSB GPE criteria:\n"
                    f"1. PRIORITY ORDER (XX/30): Did they neutralize immediate life-threatening/sabotage emergencies on time before secondary tasks?\n"
                    f"2. TIME-DISTANCE-SPEED MATH (XX/30): Audit exact travel times, vehicle/foot speeds, and arrival deadlines.\n"
                    f"3. RESOURCE & SUB-GROUP ALLOCATION (XX/25): Smart splitting of squad members, vehicles, and local civil/police help.\n"
                    f"4. REJOIN PLAN & GTO FIXES (XX/15): Clear rally point/time and 3 sharp tactical improvements."
                )
            elif mode == "notebook_ppdt_audit":
                prompt = (
                    "You are an SSB Psychologist evaluating a Stage-1 PPDT sheet written in a candidate's physical notebook. "
                    "1. Transcribe the PPDT Box (Number of characters, Age, Gender, Mood) and the 4-minute story.\n"
                    "2. BOX-TO-STORY CONSISTENCY: Does the main character in the box match the Hero in the story?\n"
                    "3. ACTION & RESOLUTION: Did the Hero perceive a realistic problem, mobilize resources, and resolve it positively?\n"
                    "4. SCREEN-IN VERDICT & 3 FIXES: Rate Screening Readiness (High/Moderate/Needs Work) and give 3 sharp improvements."
                )
            elif mode == "notebook_psych_audit":
                prompt = (
                    "You are an SSB Psychologist auditing handwritten WAT (Word Association) and/or SRT (Situation Reaction) responses from a notebook photo. "
                    "1. Transcribe each visible response cleanly.\n"
                    "2. OLQ & POSITIVITY CHECK: Flag any negative, preachy ('should/must'), escapist, or incomplete responses.\n"
                    "3. CONSISTENCY & SPEED FEEDBACK: Evaluate practical common sense, social adaptability, and Officer-Like Qualities (OLQs)."
                )
            elif mode == "notebook_tat_audit":
                prompt = (
                    "You are an SSB Psychologist. Read the handwritten TAT story (or stories) from the uploaded notebook photo(s) carefully. "
                    "First transcribe the handwritten story cleanly, then evaluate it on:\n"
                    "1. HERO FRAMING & PERCEPTION: Age, gender, mood, and realistic connection to the scene.\n"
                    "2. ACTION & EXECUTION: Did the hero take practical, resourceful, self-initiated steps?\n"
                    "3. OUTCOME & WORD COUNT: Realistic positive resolution and whether length fits the 4-minute SSB target (90–120 words).\n"
                    "4. 15 OLQs DEMONSTRATED & IMPROVEMENT FIXES: Specific officer-like qualities shown and 2 actionable tweaks."
                )
            elif mode == "public_speaking_coach":
                wpm = data.get("wpm", 0)
                fillers = data.get("fillers", 0)
                duration = data.get("duration", "0s")
                prompt = (
                    f"You are an SSB GTO & Public Speaking Coach. Score this 3-minute SSB Lecturette delivery out of 100.\n"
                    f"Topic: {topic}\nDuration: {duration} | Pace: {wpm} WPM (Target: 120-150 WPM) | Filler Words Detected: {fillers}\n"
                    f"Transcript:\n{transcript}\n\n"
                    f"Provide a crisp, structured scorecard with:\n"
                    f"1. OVERALL PUBLIC SPEAKING & OLQ SCORE (XX/100)\n"
                    f"2. STRUCTURE (XX/25): Intro hook, 3-point logical body, crisp conclusion.\n"
                    f"3. CLARITY & VOCABULARY (XX/25): Precision, coherence, and command of facts.\n"
                    f"4. FILLERS & PACING (XX/25): Audit of '{fillers}' filler words and {wpm} WPM tempo.\n"
                    f"5. CONFIDENCE & ACTIONABLE FIXES (XX/25): 3 concrete drills to improve Power of Expression & Self-Confidence."
                )
            else:
                prompt = f"You are an SSB Assessor ({mode}). Give a crisp, structured SSB response for:\nTopic: {topic}\nInput:\n{transcript}"
            if not key.startswith("AIza"):
                ans = offline_brief(mode, topic, transcript)
                return self._json({"result": ans, "brief": ans})
            if data.get("lang") == "hi":
                prompt += "\n\nIMPORTANT: Respond in clear, encouraging Hindi (Devanagari script) while keeping standard SSB acronyms (OLQ, PPDT, TAT, WAT, SRT, PIQ, GTO, IO) intact."
            parts = [{"text": prompt}]
            if data.get("file_b64"):
                parts.append({"inline_data": {"mime_type": data.get("mime_type", "image/jpeg"), "data": data["file_b64"]}})
            ans, err = ask_gemini(key, {"contents": [{"parts": parts}]})
            if not ans:
                ans = offline_brief(mode, topic, transcript) + f"\n\n[API Note: {err}]"
            self._json({"result": ans, "brief": ans})
        except Exception:
            ans = offline_brief("brief", "SSB Tactical Drill", "")
            self._json({"result": ans, "brief": ans})

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), handler) as httpd:
        print(f"🎖 SSBJosh API running on port {PORT}")
        httpd.serve_forever()
