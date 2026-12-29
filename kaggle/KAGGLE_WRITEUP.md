# GenAI Podcast Condenser v2.0 Studio — Interactive Summaries, Mind Maps, Flow Charts, ERD Diagrams & Grounded Q&A

**Subtitle:** Upgrading my 1st college AI project into a resilient, visual podcast intelligence studio with Map-Reduce summarization, Mermaid v11 diagrams, clickable chapters, audio recaps, and zero-key offline fallback.

**Live Deployed Web App (Render):** https://genai-podcast-condenser-studio.onrender.com  
**GitHub Repository:** https://github.com/Damncoolcoder/GenAI-Podcast-Condenser-Leveraging-Generative-AI-Techniques-To-Summarize-Podcasts  
**AI-Narrated HD Video Walkthrough:** https://youtu.be/l2-PjilTQuw

---

## 1. Motivation & Evolution (v1.0 College Project → v2.0 Studio)

I originally built **GenAI Podcast Condenser** as my 1st college project at the **Department of Computer Science Engineering, Lords Institute of Engineering & Technology (LIET)**. Version 1.0 was a minimal 55-line Flask + `gpt-3.5-turbo` script that took a YouTube link and returned a plain text paragraph.

In real-world use, v1.0 had major engineering gaps:
- Brittle URL parsing (`url.split("v=")[-1]`) broke on `youtu.be`, `shorts/`, `live/`, and query parameters.
- Legacy `youtube-transcript-api 0.6.3` failed after YouTube's XML endpoint changes.
- Long 1–3 hour podcasts exceeded single-prompt token limits and crashed.
- Plain wall-of-text summaries were hard to scan, lacked timestamps, and broke completely if an API key expired or hit quota.

**v2.0 Studio** re-engineers the project into a modular, portfolio-grade application with rich visual knowledge maps.

---

## 2. Core Features & Engineering Architecture

### Multi-Source Ingestion (`services/youtube_service.py`)
- Supports every YouTube URL format (`watch?v=`, `youtu.be/`, `shorts/`, `live/`, `embed/`, raw 11-char IDs) with live oEmbed metadata (`title`, `creator`, `thumbnail`) and `youtube-transcript-api >= 1.2.6`.
- Includes **Paste Transcript Mode** (auto-parses raw text or `[MM:SS]` timestamped transcripts) and a **1-Click Instant Offline Demo**.

### Map-Reduce AI Engine + Smart Local Fallback (`services/summarizer_service.py`)
- **Modern LLM Pipeline:** Upgraded to `openai >= 1.50` (`gpt-4o-mini`) with automatic **Map-Reduce chunking** for multi-hour episodes and a **BYOK AI Settings modal** supporting OpenAI, Groq, OpenRouter, or Ollama.
- **5 Condenser Modes:** *Executive Brief*, *Study Notes*, *Bullet Digest*, *Deep Dive*, and *Social Thread* across 3 detail levels and 6 output languages.
- **Resilient Offline Fallback:** When no API key is configured or an API call returns `401`/`429`, the app seamlessly degrades to a pure-Python **TF-IDF + positional-weight extractive engine** with timeline chapter segmentation—zero crashes.

### Visual Maps Studio — Mind Map, Flow Chart & ERD (`services/diagram_service.py`)
Every condensed podcast automatically generates three validated **Mermaid v11** diagrams:
1. **🧠 Mind Map (`mindmap`):** Central episode node radiating into *Core Themes*, *Episode Chapters*, *Key Insights*, and *Action Plan*.
2. **🔀 Chronological Flow Chart (`flowchart TD`):** Traces the episode from opening → timestamped stages → *Core Synthesis* → actionable outcomes.
3. **🗂️ Concept ERD Diagram (`erDiagram`):** Models the podcast's knowledge structure (`PODCAST_EPISODE`, `CHAPTER`, `KEY_INSIGHT`, `ACTION_ITEM`, `NOTABLE_QUOTE`, and domain concept entities) with typed attributes and cardinality relationships.

All diagrams support **Zoom**, **Dark/Light theme sync**, **Mermaid code copy**, and **SVG / PNG export**.

### Interactive Consumption & Persistence (`services/history_service.py`)
- **Clickable `[MM:SS]` Chapters** synced to the embedded YouTube player.
- **Ask the Podcast (Grounded Q&A):** TF-IDF passage retrieval + LLM/extractive synthesis with clickable timestamp citations.
- **Searchable Transcript** with live match highlighting and clickable topic chips.
- **Audio Summary Recap:** Hands-free playback via Web Speech API (`1.0x`, `1.25x`, `1.5x`).
- **SQLite History Drawer** + one-click `.md`, `.txt`, and `.json` exports.

---

## 3. QA Verification & Results

- **Automated QA Suite (`tests/test_qa.py`):** **9/9 tests passing**, covering URL extraction, all 5 modes × 3 lengths, pasted transcript validation, Mermaid syntax invariants, grounded Q&A, and SQLite CRUD.
- **Live YouTube Benchmark:** Tested on *3Blue1Brown — But what is a neural network?* (`18:27`, `286` segments, `3,357` words) → condensed to a `2-minute` structured brief (`89.2%` compression ratio, `~16 min` saved) with 6 clickable chapters and all 3 Mermaid diagrams rendered cleanly.
- **Standalone Kaggle Notebook:** Included at `kaggle/genai_podcast_condenser_v2.ipynb` for one-click execution directly inside Kaggle.
