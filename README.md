<div align="center">

# 🛡 SSB Buddy
### *5-Day Services Selection Board (SSB) Preparatory Suite & OSINT Tactical HUD*

[![Live App](https://shields.io)](https://vercel.app)
[![Python](https://shields.io)](https://python.org)
[![Gemini AI](https://shields.io)](https://google.com)
[![Portfolio](https://shields.io)](https://github.io)

**Train across all 5 days of SSB—Screening, Psychology, GTO, and Personal Interview—in one zero-dependency tactical HUD.**

<br/>

<img src="https://githubusercontent.com" alt="SSB Buddy Tactical HUD Preview" width="95%"/>

</div>

---

## ⚡ System Architecture

```text
┌──────────────────────┐     ┌─────────────────────────┐     ┌──────────────────────────┐
│  OSINT & GK ENGINE   │────▶│   5-DAY DRILL MODULES   │────▶│   GEMINI AI ASSESSOR     │
│  Defence • PIB • MEA │     │  OIR • PPDT • WAT • SRT │     │  OLQ Audit • IO Cross-Q  │
│  ISRO • 18 Offline   │     │  GTO • GPE • 12-TAT     │     │  PIQ Parser • GD Briefs  │
└──────────────────────┘     └─────────────────────────┘     └──────────────────────────┘
```

---

## 🎯 6-Module SSB Training Suite

| Module | SSB Stage | Core Capabilities |
| :--- | :--- | :--- |
| **00 // Command Home** | Overview | LoreGuard-style mission launchpad, live telemetry, and 1-click drill navigation |
| **01 // Intel & GK Vault** | Current Affairs & GD | Live Defence, PIB, Geopolitics & ISRO feeds, AI SSB angles, and 18 offline study briefs |
| **02 // Stage-1 Screening** | Day 1 (OIR & PPDT) | Timed Verbal/Non-Verbal OIR sprint + PPDT simulator (*30s view → 4m story → 1m voice*) |
| **03 // Psych Suite** | Day 2 (WAT, SRT & SDT) | 15s WAT & 30s SRT rapid-fire drills with `Enter`-submission + persistent SDT vault |
| **04 // GTO Ground** | Days 3–4 (Lecturette) | 3-Min Lecturette timer with **45+ real board cards**, live WPM/filler tracker & IO follow-ups |
| **05 // IO & OLQ Radar** | Days 2–4 (Interview) | Persistent PIQ dossier, tailored rapid-fire IO simulator, and HTML5 `<canvas>` **15-OLQ Radar** |
| **06 // GPE & 12-TAT** | Tactical Planning | Interactive Group Planning Exercise sand-table, 12-slide TAT mode & printable PDF dossier |

---

## ✨ Key Highlights

* **Zero External Python Dependencies:** Built purely on Python's standard library (`http.server`, `urllib`, `xml.etree.ElementTree`) for instant serverless cold starts on Vercel.
* **Resilient Hybrid AI + Offline Engine:** Auto-discovers active Gemini models on your API key and falls back seamlessly to built-in structured SSB briefing frameworks.
* **Collapsible Command Rail & Mobile-First HUD:** Smooth desktop icon-rail toggle, sticky mobile navigation, Web Speech API voice narration/WPM tracking, and 1-click dossier printing.

---

## 🚀 Local Quick Start

```bash
git clone https://github.com
cd SSB_Buddy
export GEMINI_API_KEY="your_aistudio_api_key"
python3 app.py
```

Open **`http://localhost:8000`** in your browser—or launch the live cloud deployment directly at **[ssbbuddy.vercel.app](https://vercel.app)**.

---

<div align="center">

**Engineered by [Yash "Josh" Raj](https://github.io)** • Sainik School Purulia '26 • B.Tech CSE @ Techno India University  
*Service Before Self • Jai Hind 🇮🇳*

</div>
