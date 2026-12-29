import re
from urllib.parse import parse_qs, urlparse
import requests
from youtube_transcript_api import YouTubeTranscriptApi


VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
TIMESTAMP_LINE_RE = re.compile(r"^\s*\[?(\d{1,2}):(\d{2})(?::(\d{2}))?\]?\s*[-–:]?\s*(.*)$")


def extract_video_id(url_or_id: str) -> str | None:
    """Extract an 11-character YouTube video ID from any common YouTube URL or raw ID."""
    if not url_or_id:
        return None
    candidate = url_or_id.strip()
    if VIDEO_ID_RE.match(candidate):
        return candidate

    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate

    try:
        parsed = urlparse(candidate)
    except Exception:
        return None

    host = (parsed.netloc or "").lower().replace("www.", "").replace("m.", "")
    path_parts = [p for p in (parsed.path or "").split("/") if p]

    if host in ("youtu.be",):
        if path_parts and VIDEO_ID_RE.match(path_parts[0]):
            return path_parts[0]

    if host in ("youtube.com", "youtube-nocookie.com", "music.youtube.com"):
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"] and VIDEO_ID_RE.match(qs["v"][0]):
            return qs["v"][0]
        if len(path_parts) >= 2 and path_parts[0] in ("embed", "shorts", "live", "v"):
            if VIDEO_ID_RE.match(path_parts[1]):
                return path_parts[1]

    # Final fallback regex scan
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([A-Za-z0-9_-]{11})", url_or_id)
    return match.group(1) if match else None


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS or H:MM:SS."""
    total = max(0, int(round(seconds or 0)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def fetch_video_metadata(video_id: str) -> dict:
    """Fetch public YouTube title, channel, and thumbnail via oEmbed."""
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    fallback = {
        "video_id": video_id,
        "title": f"YouTube Podcast ({video_id})",
        "author": "YouTube Creator",
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        "url": watch_url,
    }
    try:
        resp = requests.get(
            "https://www.youtube.com/oembed",
            params={"url": watch_url, "format": "json"},
            timeout=6,
        )
        if resp.ok:
            data = resp.json()
            return {
                "video_id": video_id,
                "title": data.get("title") or fallback["title"],
                "author": data.get("author_name") or fallback["author"],
                "thumbnail_url": data.get("thumbnail_url") or fallback["thumbnail_url"],
                "url": watch_url,
            }
    except Exception:
        pass
    return fallback


def _normalize_entry(entry) -> dict:
    if isinstance(entry, dict):
        start = float(entry.get("start", 0.0))
        duration = float(entry.get("duration", 0.0))
        text = str(entry.get("text", "")).replace("\n", " ").strip()
    else:
        start = float(getattr(entry, "start", 0.0))
        duration = float(getattr(entry, "duration", 0.0))
        text = str(getattr(entry, "text", "")).replace("\n", " ").strip()
    # Collapse excess whitespace
    text = re.sub(r"\s+", " ", text)
    return {
        "start": round(start, 2),
        "duration": round(duration, 2),
        "timestamp": format_timestamp(start),
        "text": text,
    }


def fetch_transcript(video_id: str) -> dict:
    """Fetch timestamped transcript using youtube-transcript-api v1.x (with v0.6 compatibility)."""
    preferred_langs = ["en", "en-US", "en-GB"]
    language = "English"
    language_code = "en"
    is_generated = False

    api = YouTubeTranscriptApi()
    raw_entries = None

    if hasattr(api, "list"):
        transcript_list = api.list(video_id)
        chosen = None
        try:
            chosen = transcript_list.find_manually_created_transcript(preferred_langs)
        except Exception:
            pass
        if chosen is None:
            try:
                chosen = transcript_list.find_generated_transcript(preferred_langs)
            except Exception:
                pass
        if chosen is None:
            available = list(transcript_list)
            if not available:
                raise RuntimeError("No captions or transcripts are available for this video.")
            chosen = available[0]
            if getattr(chosen, "is_translatable", False):
                try:
                    chosen = chosen.translate("en")
                except Exception:
                    pass

        language = getattr(chosen, "language", "Unknown")
        language_code = getattr(chosen, "language_code", "en")
        is_generated = bool(getattr(chosen, "is_generated", False))
        fetched = chosen.fetch()
        raw_entries = list(fetched)
    else:
        # Legacy fallback for older youtube-transcript-api
        raw_entries = YouTubeTranscriptApi.get_transcript(video_id, languages=preferred_langs)

    segments = [_normalize_entry(e) for e in raw_entries]
    segments = [s for s in segments if s["text"]]
    if not segments:
        raise RuntimeError("Transcript was retrieved but contained no readable text.")

    full_text = " ".join(s["text"] for s in segments)
    last = segments[-1]
    duration_seconds = int(round(last["start"] + max(last["duration"], 2.0)))
    word_count = len(full_text.split())

    return {
        "segments": segments,
        "full_text": full_text,
        "duration_seconds": duration_seconds,
        "duration_formatted": format_timestamp(duration_seconds),
        "word_count": word_count,
        "language": language,
        "language_code": language_code,
        "is_generated": is_generated,
    }


def parse_pasted_transcript(raw_text: str, title: str = "") -> dict:
    """Convert raw or timestamped pasted podcast text into normalized segments."""
    cleaned = (raw_text or "").strip()
    if len(cleaned) < 40:
        raise ValueError("Please paste at least 40 characters of podcast transcript text.")

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    segments = []
    synthetic_sec = 0.0

    for line in lines:
        m = TIMESTAMP_LINE_RE.match(line)
        if m:
            p1, p2, p3, body = m.groups()
            if p3 is not None:
                start = int(p1) * 3600 + int(p2) * 60 + int(p3)
            else:
                start = int(p1) * 60 + int(p2)
            text = body.strip()
            if text:
                segments.append(
                    {
                        "start": float(start),
                        "duration": 10.0,
                        "timestamp": format_timestamp(start),
                        "text": text,
                    }
                )
                synthetic_sec = start + 10.0
        else:
            # Split long paragraphs into readable chunks (~35 words each)
            words = line.split()
            if len(words) <= 45:
                est_dur = max(4.0, round(len(words) / 2.5, 1))
                segments.append(
                    {
                        "start": round(synthetic_sec, 1),
                        "duration": est_dur,
                        "timestamp": format_timestamp(synthetic_sec),
                        "text": line,
                    }
                )
                synthetic_sec += est_dur
            else:
                sentences = re.split(r"(?<=[.!?])\s+", line)
                buf = []
                buf_words = 0
                for sent in sentences:
                    sw = len(sent.split())
                    if buf and buf_words + sw > 42:
                        chunk_txt = " ".join(buf)
                        est_dur = max(4.0, round(buf_words / 2.5, 1))
                        segments.append(
                            {
                                "start": round(synthetic_sec, 1),
                                "duration": est_dur,
                                "timestamp": format_timestamp(synthetic_sec),
                                "text": chunk_txt,
                            }
                        )
                        synthetic_sec += est_dur
                        buf = [sent]
                        buf_words = sw
                    else:
                        buf.append(sent)
                        buf_words += sw
                if buf:
                    chunk_txt = " ".join(buf)
                    est_dur = max(4.0, round(buf_words / 2.5, 1))
                    segments.append(
                        {
                            "start": round(synthetic_sec, 1),
                            "duration": est_dur,
                            "timestamp": format_timestamp(synthetic_sec),
                            "text": chunk_txt,
                        }
                    )
                    synthetic_sec += est_dur

    full_text = " ".join(s["text"] for s in segments)
    last = segments[-1]
    duration_seconds = int(round(last["start"] + max(last["duration"], 4.0)))
    word_count = len(full_text.split())

    return {
        "metadata": {
            "video_id": None,
            "title": title.strip() or "Custom Pasted Podcast Transcript",
            "author": "Pasted Transcript",
            "thumbnail_url": None,
            "url": None,
        },
        "transcript": {
            "segments": segments,
            "full_text": full_text,
            "duration_seconds": duration_seconds,
            "duration_formatted": format_timestamp(duration_seconds),
            "word_count": word_count,
            "language": "Custom Input",
            "language_code": "en",
            "is_generated": False,
        },
    }


def get_sample_podcast() -> dict:
    """Return a rich built-in demo podcast so users can test every feature in one click."""
    sample_lines = [
        (0, "Welcome back to Builders of AI, the podcast where we unpack how real engineering teams move generative AI from weekend prototypes into reliable production systems."),
        (24, "Today we are joined by Maya Lin, Principal AI Architect, to talk about why most early LLM demos fail in production and the exact architectural habits that make them succeed."),
        (55, "Maya, thanks for coming on. You often say that prompting is only ten percent of building a great AI product. What makes up the other ninety percent?"),
        (82, "Great to be here. The other ninety percent is evaluation, retrieval quality, latency engineering, and graceful failure handling. When teams launch their first wrapper around a model, they test five happy-path prompts and assume it works."),
        (118, "Once real users arrive, inputs get messy, transcripts get two hours long, APIs hit rate limits, and hallucinations erode trust immediately. Your architecture has to anticipate every one of those failure modes."),
        (156, "Let's dive into long-context versus retrieval augmented generation. With modern models supporting huge context windows, is RAG still necessary for podcasts, docs, and knowledge bases?"),
        (190, "Absolutely yes, and here is why. Even when a model accepts a hundred thousand tokens, stuffing everything into one prompt increases cost, slows time to first token, and causes the model to miss fine details buried in the middle."),
        (232, "For long audio and podcasts, the winning pattern is hybrid: use map-reduce chunking to synthesize structured chapters and global themes, and pair it with lightweight retrieval for interactive question answering with exact timestamp citations."),
        (274, "Citations are huge. One of the best ways to build user trust in generative AI is verifiability—never ask the user to blindly believe a summary when you can link every insight directly to the exact second in the recording."),
        (315, "That brings us to evaluation. How should a small student team or startup evaluate their AI summaries without spending thousands of dollars on human annotators?"),
        (348, "Start with a golden dataset of fifteen to twenty diverse episodes—short explainers, rambling two-hour interviews, noisy auto-captions, and technical lectures. Score faithfulness, coverage of core ideas, and conciseness."),
        (392, "You should also track practical product metrics: compression ratio, reading time saved, and how often users click into cited timestamps or ask follow-up questions."),
        (430, "What about latency and cost optimization? Many college projects start with a single blocking API call and a spinner."),
        (462, "First, pick the right model tier. Small frontier models like GPT-4o-mini deliver dramatically better structured JSON output at a fraction of the cost and latency of older models like GPT-3.5."),
        (504, "Second, cache parsed transcripts and save summary history locally so users never pay twice for the same podcast. Third, always design a resilient fallback—if an external API key expires or hits quota, degrade gracefully rather than showing a blank error alert."),
        (548, "Before we wrap up, what is your single best piece of advice for computer science students upgrading their first AI project for their portfolio?"),
        (580, "Think like a product engineer, not just a script writer. Solve the full user workflow: handle messy real-world URLs, structure the output so it is scannable in thirty seconds, let users interact with the content through Q&A and audio playback, and make it effortless to export their notes."),
        (625, "When a recruiter or teammate opens your app and sees thoughtful UX, clean modular backend services, real error handling, and measurable value like reading time saved, it immediately stands out from generic tutorials."),
        (662, "Maya, thank you so much for sharing such actionable insights. Listeners, check the show notes for the architecture checklist, and we will see you next week."),
    ]
    segments = []
    for idx, (start, text) in enumerate(sample_lines):
        next_start = sample_lines[idx + 1][0] if idx + 1 < len(sample_lines) else start + 30
        segments.append(
            {
                "start": float(start),
                "duration": float(max(10, next_start - start)),
                "timestamp": format_timestamp(start),
                "text": text,
            }
        )
    full_text = " ".join(s["text"] for s in segments)
    duration_seconds = 692
    return {
        "metadata": {
            "video_id": None,
            "title": "Builders of AI #42: Taking Generative AI from College Prototype to Production",
            "author": "Builders of AI Podcast (Demo Episode)",
            "thumbnail_url": None,
            "url": None,
        },
        "transcript": {
            "segments": segments,
            "full_text": full_text,
            "duration_seconds": duration_seconds,
            "duration_formatted": format_timestamp(duration_seconds),
            "word_count": len(full_text.split()),
            "language": "English (Built-in Demo)",
            "language_code": "en",
            "is_generated": False,
        },
    }
