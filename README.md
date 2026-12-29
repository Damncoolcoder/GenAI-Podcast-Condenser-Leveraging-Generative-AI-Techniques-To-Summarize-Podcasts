# 🎙️ GenAI Podcast Condenser — v2.0 Studio

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-412991?style=for-the-badge&logo=openai&logoColor=white)
![Mermaid](https://img.shields.io/badge/Mermaid-v11_Visual_Maps-FF3670?style=for-the-badge&logo=mermaid&logoColor=white)
![QA](https://img.shields.io/badge/QA_Suite-9%2F9_Passing-34D399?style=for-the-badge)

> **Originally built as my 1st college project at Lords Institute of Engineering & Technology (Dept. of CSE), now upgraded into a full-featured AI Podcast Intelligence Studio.**  
> Turn long YouTube podcasts, interviews, and technical lectures into structured executive briefs, interactive **Mind Maps**, **Flow Charts**, **ERD Diagrams**, clickable timestamped chapters, grounded Q&A, and audio recaps—working with OpenAI / custom LLMs *or* 100% offline via the built-in Local Smart Engine.

---

## 🎬 AI-Narrated Video Walkthrough (HD • 2m 11s)

Watch the full AI-narrated walkthrough covering the v1.0 → v2.0 evolution, multi-source ingestion, Map-Reduce + offline fallback architecture, interactive **Mind Map**, **Flow Chart**, **ERD Diagram**, grounded Q&A, and QA benchmarks:

[![Watch AI-Narrated HD Walkthrough on YouTube](https://img.youtube.com/vi/l2-PjilTQuw/hqdefault.jpg)](https://youtu.be/l2-PjilTQuw)

[![Live Demo on Render](https://img.shields.io/badge/🚀_Live_Demo-Render_Studio-34D399?style=for-the-badge)](https://genai-podcast-condenser-studio.onrender.com)
[![Watch on YouTube](https://img.shields.io/badge/▶_Watch_on_YouTube_(HD,_2m_11s)-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](https://youtu.be/l2-PjilTQuw)
[![Kaggle Writeup](https://img.shields.io/badge/Kaggle-Project_Writeup-20BEFF?style=for-the-badge&logo=kaggle&logoColor=white)](https://www.kaggle.com/writeups/imaazali/genai-podcast-condenser-v2-0-studio-summaries-m)

> **🚀 Live Web App:** https://genai-podcast-condenser-studio.onrender.com  
> **▶ Direct YouTube Link:** https://youtu.be/l2-PjilTQuw  
> **📥 Offline MP4 Copy:** [`docs/demo/genai_podcast_condenser_v2_demo.mp4`](docs/demo/genai_podcast_condenser_v2_demo.mp4)

---

## 📸 Screenshots & Visual Showcase

### 1. Studio Workspace & Executive Brief
*Multi-source ingestion (YouTube URL, Paste Transcript, Offline Demo), 5 Condenser Modes, Reading-Time-Saved KPI cards, and structured TL;DR & Takeaways.*

![GenAI Podcast Condenser v2.0 Studio](docs/screenshots/01_studio_brief.png)

### 2. Interactive Mind Map (`🧠 Visual Maps`)
*Auto-generated Mermaid v11 radial mind map organizing Core Themes, Episode Chapters, Key Insights, and Action Plan—with zoom, code copy, and SVG/PNG export.*

![Podcast Mind Map](docs/screenshots/02_mind_map.png)

### 3. Episode Flow Chart & Concept ERD Diagram
*Chronological argument flow and Entity-Relationship knowledge model extracted directly from the podcast summary.*

| 🔀 Chronological Flow Chart | 🗂️ Concept ERD Diagram |
| :---: | :---: |
| ![Episode Flow Chart](docs/screenshots/03_flow_chart.png) | ![Concept ERD Diagram](docs/screenshots/04_erd_diagram.png) |

---

## ✨ What's New in v2.0 Studio (v1.0 → v2.0)

| Area | Original v1.0 (1st College Project) | Upgraded v2.0 Studio |
| --- | --- | --- |
| **YouTube Ingestion** | `url.split("v=")[-1]` + `youtube-transcript-api 0.6.3` | Supports all YouTube URLs (`watch`, `youtu.be`, `shorts`, `live`, `embed`, raw 11-char ID), live oEmbed metadata, `youtube-transcript-api >= 1.2`, plus **Paste Transcript** & **1-Click Offline Demo** |
| **AI Engine** | Single `gpt-3.5-turbo` call (`openai 0.28`) | Modern `openai >= 1.50` (`gpt-4o-mini`), **Map-Reduce chunking** for 1–3 hour podcasts, BYOK support for OpenAI / Groq / OpenRouter / Ollama, plus **Built-in Local Smart Engine** (zero-key offline fallback) |
| **Summary Output** | Plain `<textarea>` | 5 Modes (*Executive Brief*, *Study Notes*, *Bullet Digest*, *Deep Dive*, *Social Thread*), 3 Depth levels, Multi-language, TL;DR, Takeaways, Notable Quotes, Checkable Action Items, and KPI Compression Stats |
| **Visual Maps** | None | Interactive **Mind Map**, **Flow Chart**, and **ERD Diagram** (Mermaid v11) with Zoom, Dark/Light theme sync, Mermaid Code viewer/copy, and **SVG / PNG** download |
| **Interactivity** | Static output | Clickable `[MM:SS]` Chapters synced to the YouTube player, **Ask the Podcast** grounded Q&A with timestamp citations, Searchable Transcript, **Audio Summary Recap** (Web Speech API), **SQLite History**, and `.md`/`.txt`/`.json` export |

---

## 🚀 Quick Start (Local Web App)

```bash
git clone https://github.com/Damncoolcoder/GenAI-Podcast-Condenser-Leveraging-Generative-AI-Techniques-To-Summarize-Podcasts.git
cd "GenAI-Podcast-Condenser-Leveraging-Generative-AI-Techniques-To-Summarize-Podcasts/Podcast Condenser-20250106T081355Z-001/Podcast Condenser"

# 1. Create and activate virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure API key (optional — works offline via Local Smart Engine too!)
cp .env.example .env
# Edit .env to add OPENAI_API_KEY, or configure a key inside the UI's ⚙️ AI Settings modal.

# 4. Run the Studio server
python app.py
```

Open **http://localhost:5050** in your browser.

---

## 🧪 Automated QA Test Suite

```bash
cd "Podcast Condenser-20250106T081355Z-001/Podcast Condenser"
python tests/test_qa.py
```

Verifies multi-format YouTube URL extraction, all 5 condenser modes × 3 lengths, pasted timestamped transcript parsing & validation, Mermaid Mind Map / Flow Chart / ERD syntax invariants, grounded Q&A retrieval, and SQLite history CRUD.

---

## 📓 Kaggle Notebook

A standalone Kaggle notebook is included at [`kaggle/genai_podcast_condenser_v2.ipynb`](kaggle/genai_podcast_condenser_v2.ipynb). Import it directly into Kaggle (**File → Import Notebook → GitHub**) to condense any YouTube podcast and render interactive **Mind Maps**, **Flow Charts**, and **ERD Diagrams** directly inside Kaggle cells.

---

## 🏗️ Project Architecture

```text
├── docs/screenshots/             # Studio UI, Mind Map, Flow Chart & ERD preview images
├── kaggle/
│   └── genai_podcast_condenser_v2.ipynb
└── Podcast Condenser-20250106T081355Z-001/Podcast Condenser/
    ├── app.py                    # Flask REST API (/api/condense, /api/diagrams, /api/chat, /api/history)
    ├── requirements.txt          # Flask 3.1, openai >= 1.50, youtube-transcript-api >= 1.2
    ├── .env.example              # Sample environment configuration
    ├── services/
    │   ├── youtube_service.py    # Multi-format YouTube parser, oEmbed metadata, transcript fetcher & demo
    │   ├── summarizer_service.py # Map-Reduce LLM condenser, Local Smart Engine fallback & TF-IDF Q&A
    │   ├── diagram_service.py    # Mind Map, Flow Chart & ERD blueprint builder + Mermaid compiler
    │   └── history_service.py    # SQLite persistence for condensed podcast history
    ├── templates/
    │   └── index.html            # Responsive Dark/Light Studio UI
    ├── static/
    │   ├── css/style.css         # Editorial Studio theme & responsive layout
    │   ├── js/app.js             # Mermaid v11 renderer, SVG/PNG export, Web Speech TTS, Q&A & search
    │   ├── logo.png              # LIET Generative AI badge
    │   └── Lords.png             # Lords Institute of Engineering & Technology logo
    └── tests/
        └── test_qa.py            # Automated QA unit & API test suite
```
