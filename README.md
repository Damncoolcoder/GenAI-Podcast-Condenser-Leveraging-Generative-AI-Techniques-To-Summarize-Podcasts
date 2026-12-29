# 🎙️ GenAI Podcast Condenser — v2.0 Studio

> **Originally built as my 1st college project at Lords Institute of Engineering & Technology (Dept. of CSE), now upgraded into a full-featured Podcast Intelligence Studio with Mind Maps, Flow Charts, ERD Diagrams, Clickable Chapters, Grounded Q&A, Audio Recaps, and Smart Offline Fallback.**

## ✨ What's New in v2.0 Studio

| Area | Original v1.0 (College Project) | Upgraded v2.0 Studio |
| --- | --- | --- |
| **YouTube Ingestion** | `url.split("v=")[-1]` + `youtube-transcript-api 0.6.3` | Supports all YouTube URLs (`watch`, `youtu.be`, `shorts`, `live`, `embed`, raw ID), live oEmbed metadata, `youtube-transcript-api >= 1.2`, plus **Paste Transcript** & **1-Click Offline Demo** |
| **AI Engine** | Single `gpt-3.5-turbo` call (`openai 0.28`) | Modern `openai >= 1.50` (`gpt-4o-mini`), **Map-Reduce chunking** for 1–3 hour episodes, BYOK support for OpenAI / Groq / OpenRouter / Ollama, plus **Built-in Local Smart Engine** (zero-key offline fallback) |
| **Summary Output** | Plain `<textarea>` | 5 Modes (*Executive Brief*, *Study Notes*, *Bullet Digest*, *Deep Dive*, *Social Thread*), 3 Depth levels, Multi-language, TL;DR, Takeaways, Notable Quotes, Checkable Action Items, and KPI Compression Stats |
| **Visual Maps** | None | Interactive **Mind Map**, **Flow Chart**, and **ERD Diagram** (Mermaid v11) with Zoom, Dark/Light theme sync, Mermaid Code copy, and **SVG / 2× PNG** download |
| **Interactivity** | Static output | Clickable `[MM:SS]` Chapters linked to embedded YouTube player, **Ask the Podcast** grounded Q&A with timestamp citations, Searchable Transcript, **Audio Summary Recap** (Web Speech API), **SQLite History**, and `.md`/`.txt`/`.json` export |

---

## 🚀 Quick Start (Local Web App)

```bash
cd "Podcast Condenser-20250106T081355Z-001/Podcast Condenser"

# 1. Create and activate virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure API key (optional — works offline via Local Smart Engine too!)
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY, or configure a key inside the UI's AI Settings modal.

# 4. Run the Studio server
python app.py
```

Open **http://localhost:5050** in your browser.

---

## 🧪 Running Automated QA Tests

```bash
cd "Podcast Condenser-20250106T081355Z-001/Podcast Condenser"
python tests/test_qa.py
```

Covers YouTube URL extraction across all formats, all 5 condenser modes × 3 lengths, pasted timestamped transcript parsing, Mermaid Mind Map / Flow Chart / ERD syntax invariants, grounded Q&A retrieval, and SQLite history CRUD.

---

## 📓 Kaggle Notebook

A standalone, interactive Kaggle notebook is included at [`kaggle/genai_podcast_condenser_v2.ipynb`](kaggle/genai_podcast_condenser_v2.ipynb). You can import it directly into Kaggle (**File → Import Notebook → GitHub**) to condense any YouTube podcast and render interactive **Mind Maps**, **Flow Charts**, and **ERD Diagrams** directly inside Kaggle cells.

---

## 🏗️ Project Architecture

```text
Podcast Condenser-20250106T081355Z-001/Podcast Condenser/
├── app.py                        # Flask REST API (/api/condense, /api/diagrams, /api/chat, /api/history)
├── requirements.txt              # Modern dependencies (Flask 3.1, openai >= 1.50, youtube-transcript-api >= 1.2)
├── .env.example                  # Sample environment configuration
├── services/
│   ├── youtube_service.py        # Multi-format YouTube parser, oEmbed metadata, transcript fetcher & demo data
│   ├── summarizer_service.py     # Map-Reduce LLM condenser, Local Smart Engine fallback & TF-IDF Q&A retrieval
│   ├── diagram_service.py        # Mind Map, Flow Chart & ERD blueprint builder + strict Mermaid compiler
│   └── history_service.py        # SQLite persistence for condensed podcast history
├── templates/
│   └── index.html                # Responsive Studio UI
├── static/
│   ├── css/style.css             # Dark/Light theme editorial studio styling
│   ├── js/app.js                 # Mermaid v11 renderer, SVG/PNG export, Web Speech TTS, Q&A & transcript search
│   ├── logo.png                  # LIET Generative AI badge
│   └── Lords.png                 # Lords Institute of Engineering & Technology logo
└── tests/
    └── test_qa.py                # Automated QA test suite
```
