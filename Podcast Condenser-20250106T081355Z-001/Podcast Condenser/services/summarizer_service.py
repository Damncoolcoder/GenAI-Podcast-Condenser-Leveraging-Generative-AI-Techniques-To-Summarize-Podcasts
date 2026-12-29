import json
import math
import os
import re
from collections import Counter
from openai import OpenAI
from services.youtube_service import format_timestamp


STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing",
    "down", "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "itself", "just", "know", "like",
    "make", "me", "more", "most", "my", "myself", "no", "nor", "not", "now", "of",
    "off", "on", "once", "only", "or", "other", "our", "ours", "ourselves", "out",
    "over", "own", "really", "right", "same", "say", "see", "she", "should", "so",
    "some", "such", "than", "that", "the", "their", "theirs", "them", "themselves",
    "then", "there", "these", "they", "thing", "things", "think", "this", "those",
    "through", "to", "too", "um", "uh", "under", "until", "up", "very", "want",
    "was", "we", "well", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "would", "yeah", "you", "your", "yours", "yourself",
    "actually", "basically", "going", "got", "kind", "lot", "mean", "one", "people",
    "something", "sort", "talk", "talking", "time", "way", "also", "get", "much",
    "first", "second", "third", "real", "exact", "start", "often", "today", "every",
    "never", "always", "many", "best", "great", "good", "make", "makes", "take",
    "back", "here", "there", "come", "coming", "around", "without", "into", "thank",
    "thanks", "maya", "welcome", "it's", "that's", "don't", "didn't", "doesn't",
    "can't", "won't", "you're", "we're", "they're", "i'm", "i've", "you've",
    "let's", "there's", "here's", "what's", "isn't", "aren't", "wasn't",
}

MODE_META = {
    "executive": {
        "label": "Executive Brief",
        "instruction": (
            "Write a crisp executive brief with a punchy TL;DR, high-signal key takeaways, "
            "timestamped chapters, notable quotes, and practical action items."
        ),
    },
    "study": {
        "label": "Study Notes",
        "instruction": (
            "Write structured study notes ideal for students: clear conceptual TL;DR, "
            "key concepts and definitions as takeaways, chronological timestamped chapters, "
            "memorable quotes, and self-test revision questions/tasks in action_items."
        ),
    },
    "bullets": {
        "label": "Bullet Digest",
        "instruction": (
            "Write an ultra-scannable rapid bullet digest focusing on facts, numbers, "
            "frameworks, and crisp one-line takeaways with timestamped chapters."
        ),
    },
    "deep": {
        "label": "Deep Dive",
        "instruction": (
            "Write a thorough, nuanced deep-dive analysis exploring arguments, trade-offs, "
            "examples, detailed timestamped chapters, key quotes, and concrete recommendations."
        ),
    },
    "social": {
        "label": "Social Thread",
        "instruction": (
            "Craft a LinkedIn/X-ready content breakdown: a scroll-stopping hook as TL;DR, "
            "punchy shareable thread points as key_takeaways, timestamped highlight chapters, "
            "quotable soundbites, and call-to-action prompts in action_items."
        ),
    },
}

LENGTH_COUNTS = {
    "short": {"takeaways": 4, "chapters": 4, "quotes": 2, "actions": 3},
    "medium": {"takeaways": 6, "chapters": 6, "quotes": 3, "actions": 4},
    "detailed": {"takeaways": 9, "chapters": 8, "quotes": 5, "actions": 5},
}


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9'-]{1,}", (text or "").lower())
    return [w for w in words if w not in STOPWORDS and not w.isdigit() and len(w) > 2]


def _build_timestamped_text(segments: list[dict], max_chars: int | None = None) -> str:
    lines = [f"[{s['timestamp']}] {s['text']}" for s in segments]
    joined = "\n".join(lines)
    if max_chars and len(joined) > max_chars:
        return joined[:max_chars]
    return joined


def _chunk_segments(segments: list[dict], chunk_char_limit: int = 10000) -> list[list[dict]]:
    chunks = []
    current = []
    current_len = 0
    for seg in segments:
        line_len = len(seg["text"]) + 12
        if current and current_len + line_len > chunk_char_limit:
            chunks.append(current)
            current = [seg]
            current_len = line_len
        else:
            current.append(seg)
            current_len += line_len
    if current:
        chunks.append(current)
    return chunks


def _extract_json_object(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _parse_ts_to_seconds(ts: str) -> float:
    if not ts:
        return 0.0
    parts = re.findall(r"\d+", str(ts))
    if len(parts) == 3:
        return float(int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2]))
    if len(parts) == 2:
        return float(int(parts[0]) * 60 + int(parts[1]))
    return 0.0


def _resolve_llm_client(llm_config: dict | None):
    """Return (OpenAI client, model_name, provider_label) or (None, None, None)."""
    cfg = llm_config or {}
    engine = (cfg.get("engine") or "auto").strip().lower()
    if engine == "local":
        return None, None, "local-extractive"

    custom_key = (cfg.get("api_key") or "").strip()
    custom_base = (cfg.get("base_url") or "").strip()
    custom_model = (cfg.get("model") or "").strip()

    env_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    api_key = custom_key or env_key
    if not api_key:
        return None, None, None

    model = custom_model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    kwargs = {"api_key": api_key, "timeout": 45.0}
    provider_label = f"OpenAI ({model})"
    if custom_base:
        kwargs["base_url"] = custom_base
        provider_label = f"Custom LLM ({model})"

    return OpenAI(**kwargs), model, provider_label


def _summarize_with_llm(
    segments: list[dict],
    metadata: dict,
    mode: str,
    length: str,
    language: str,
    client: OpenAI,
    model: str,
) -> dict:
    mode_info = MODE_META.get(mode, MODE_META["executive"])
    counts = LENGTH_COUNTS.get(length, LENGTH_COUNTS["medium"])
    chunks = _chunk_segments(segments, chunk_char_limit=11000)

    # Map-Reduce when transcript is long
    if len(chunks) > 1:
        chunk_notes = []
        for idx, ch in enumerate(chunks[:10], start=1):
            start_ts = ch[0]["timestamp"]
            end_ts = ch[-1]["timestamp"]
            ch_text = _build_timestamped_text(ch)
            map_resp = client.chat.completions.create(
                model=model,
                temperature=0.3,
                max_tokens=700,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an expert podcast analyst. Condense this transcript segment "
                            "into crisp bullet points preserving exact [MM:SS] timestamps and standout quotes."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Episode: {metadata.get('title', 'Podcast')}\n"
                            f"Part {idx}/{len(chunks)} ({start_ts} - {end_ts}):\n\n{ch_text}"
                        ),
                    },
                ],
            )
            note = map_resp.choices[0].message.content.strip()
            chunk_notes.append(f"### Part {idx} ({start_ts} - {end_ts})\n{note}")
        source_material = "\n\n".join(chunk_notes)
    else:
        source_material = _build_timestamped_text(segments)

    schema_prompt = f"""
You are GenAI Podcast Condenser, an expert audio intelligence engine.
Mode: {mode_info['label']} — {mode_info['instruction']}
Target detail level: {length} (aim for ~{counts['takeaways']} key takeaways, ~{counts['chapters']} chapters, ~{counts['quotes']} quotes, ~{counts['actions']} action items).
Output language: {language}. Write all headings, summaries, takeaways, and action items in {language} (keep JSON keys in English).

Return ONLY a valid JSON object matching this exact schema:
{{
  "tldr": "A crisp 2-4 sentence executive hook summarizing the entire episode.",
  "key_takeaways": ["Insight 1", "Insight 2"],
  "chapters": [
    {{
      "timestamp": "MM:SS",
      "title": "Short Chapter Title",
      "summary": "2-3 sentence summary of what is discussed in this segment."
    }}
  ],
  "notable_quotes": [
    {{
      "timestamp": "MM:SS",
      "quote": "Memorable verbatim or lightly cleaned quote from the transcript."
    }}
  ],
  "action_items": ["Practical takeaway, next step, or study prompt."],
  "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4", "Topic 5"]
}}
Use accurate timestamps from the transcript. Never invent timestamps beyond the episode length.
""".strip()

    user_prompt = (
        f"Podcast Title: {metadata.get('title', 'Podcast')}\n"
        f"Creator/Host: {metadata.get('author', 'Unknown')}\n\n"
        f"Transcript:\n{source_material}"
    )

    kwargs = {
        "model": model,
        "temperature": 0.4,
        "max_tokens": 2200,
        "messages": [
            {"role": "system", "content": schema_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        resp = client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
    except Exception:
        resp = client.chat.completions.create(**kwargs)

    parsed = _extract_json_object(resp.choices[0].message.content)

    # Normalize timestamps & start_seconds on chapters & quotes
    chapters = []
    for ch in parsed.get("chapters") or []:
        ts = str(ch.get("timestamp") or "00:00").strip("[] ")
        chapters.append(
            {
                "timestamp": ts,
                "start": _parse_ts_to_seconds(ts),
                "title": str(ch.get("title") or "Episode Segment").strip(),
                "summary": str(ch.get("summary") or "").strip(),
            }
        )

    quotes = []
    for q in parsed.get("notable_quotes") or []:
        if isinstance(q, str):
            quotes.append({"timestamp": "00:00", "start": 0.0, "quote": q.strip()})
        else:
            ts = str(q.get("timestamp") or "00:00").strip("[] ")
            quotes.append(
                {
                    "timestamp": ts,
                    "start": _parse_ts_to_seconds(ts),
                    "quote": str(q.get("quote") or "").strip(),
                }
            )

    return {
        "tldr": str(parsed.get("tldr") or "").strip(),
        "key_takeaways": [str(x).strip() for x in (parsed.get("key_takeaways") or []) if str(x).strip()],
        "chapters": chapters,
        "notable_quotes": [q for q in quotes if q["quote"]],
        "action_items": [str(x).strip() for x in (parsed.get("action_items") or []) if str(x).strip()],
        "topics": [str(x).strip() for x in (parsed.get("topics") or []) if str(x).strip()][:8],
    }


def _build_sentences_with_timestamps(segments: list[dict]) -> list[dict]:
    """Merge short caption fragments into clean timestamped sentences."""
    sentences = []
    buf_text = []
    buf_start = segments[0]["start"] if segments else 0.0

    for seg in segments:
        txt = seg["text"].strip()
        if not txt:
            continue
        if not buf_text:
            buf_start = seg["start"]
        buf_text.append(txt)
        joined = " ".join(buf_text)

        # Flush when sentence-ending punctuation appears or buffer grows long
        if re.search(r"[.!?][\"']?$", txt) or len(joined.split()) >= 36:
            # Split cleanly if multiple sentences were packed in one segment
            parts = re.split(r"(?<=[.!?])\s+", joined)
            for p in parts:
                p = p.strip()
                if len(p.split()) >= 5:
                    sentences.append(
                        {
                            "start": buf_start,
                            "timestamp": format_timestamp(buf_start),
                            "text": p,
                        }
                    )
            buf_text = []

    if buf_text:
        rem = " ".join(buf_text).strip()
        if len(rem.split()) >= 4:
            sentences.append(
                {
                    "start": buf_start,
                    "timestamp": format_timestamp(buf_start),
                    "text": rem,
                }
            )

    # If auto-captions lacked punctuation and produced very few sentences, fall back to segments
    if len(sentences) < 4:
        return [
            {"start": s["start"], "timestamp": s["timestamp"], "text": s["text"]}
            for s in segments
            if len(s["text"].split()) >= 4
        ]
    return sentences


def _summarize_locally(
    segments: list[dict],
    metadata: dict,
    mode: str,
    length: str,
) -> dict:
    """Pure-Python TF-IDF extractive condenser that works 100% offline with zero API keys."""
    counts = LENGTH_COUNTS.get(length, LENGTH_COUNTS["medium"])
    sentences = _build_sentences_with_timestamps(segments)
    if not sentences:
        return {
            "tldr": "Transcript was too short to condense.",
            "key_takeaways": [],
            "chapters": [],
            "notable_quotes": [],
            "action_items": [],
            "topics": [],
        }

    # Build TF-IDF scores across sentences
    doc_tokens = [_tokenize(s["text"]) for s in sentences]
    tf_global = Counter()
    df = Counter()
    for toks in doc_tokens:
        tf_global.update(toks)
        df.update(set(toks))

    n_docs = max(len(sentences), 1)
    idf = {w: math.log((n_docs + 1) / (freq + 1)) + 1.0 for w, freq in df.items()}

    scored = []
    for idx, (sent, toks) in enumerate(zip(sentences, doc_tokens)):
        if not toks:
            continue
        score = sum(idf.get(w, 1.0) * (1.0 + math.log(1 + tf_global[w])) for w in set(toks))
        score /= max(len(toks) ** 0.55, 1.0)

        # Boost insight / signal phrases
        low = sent["text"].lower()
        if any(
            cue in low
            for cue in (
                "important", "key ", "reason", "advice", "best way", "first,", "second,",
                "winning pattern", "actually", "must", "should", "because", "means", "takeaway",
            )
        ):
            score *= 1.28

        # Slight positional bonus for opening/closing framing
        if idx < 2 or idx >= n_docs - 2:
            score *= 1.12

        scored.append((score, idx, sent))

    scored.sort(key=lambda x: x[0], reverse=True)

    # Top topics (clean title-cased keywords, excluding contractions)
    top_words = [w for w, _ in tf_global.most_common(16) if len(w) >= 4 and "'" not in w][:6]
    topics = [w.upper() if w in ("ai", "llm", "rag", "api", "sql", "nlp", "gpu") else w.capitalize() for w in top_words]

    # TL;DR: pick top 2-3 non-overlapping sentences in chronological order
    tldr_picks = sorted(scored[: min(3, len(scored))], key=lambda x: x[1])
    tldr = " ".join(item[2]["text"] for item in tldr_picks)
    if mode == "social":
        tldr = f"Just condensed \"{metadata.get('title', 'this podcast')}\" — here is the core signal: {tldr}"

    # Key takeaways: pick distinct high-scoring sentences spread across episode
    takeaways = []
    seen_idx = set()
    target_k = counts["takeaways"]
    for _, idx, sent in scored:
        if len(takeaways) >= target_k:
            break
        if any(abs(idx - prev) <= 1 for prev in seen_idx) and len(sentences) > target_k * 2:
            continue
        seen_idx.add(idx)
        prefix = ""
        if mode == "study":
            prefix = f"[{sent['timestamp']}] Concept: "
        elif mode == "social":
            prefix = f"{len(takeaways) + 1}/ "
        takeaways.append(f"{prefix}{sent['text']}")

    # Chapters: partition timeline into N balanced chronological windows
    n_chapters = min(counts["chapters"], max(1, len(sentences) // 2))
    total_dur = max(segments[-1]["start"] + segments[-1]["duration"], 1.0)
    win_size = total_dur / n_chapters
    chapters = []

    for ci in range(n_chapters):
        w_start = ci * win_size
        w_end = (ci + 1) * win_size + (5.0 if ci == n_chapters - 1 else 0.0)
        bucket = [s for s in sentences if w_start <= s["start"] < w_end]
        if not bucket:
            continue
        bucket_tokens = Counter()
        for b in bucket:
            bucket_tokens.update(_tokenize(b["text"]))
        ch_keywords = [w.capitalize() for w, _ in bucket_tokens.most_common(3)]
        ch_title = " & ".join(ch_keywords[:2]) if ch_keywords else f"Part {ci + 1}"

        # Pick top 1-2 sentences inside this chapter
        bucket_scored = []
        for b in bucket:
            bt = _tokenize(b["text"])
            bs = sum(idf.get(w, 1.0) for w in set(bt)) / max(len(bt) ** 0.5, 1.0) if bt else 0.0
            bucket_scored.append((bs, b))
        bucket_scored.sort(key=lambda x: x[0], reverse=True)
        top_b = bucket_scored[:2] if length == "detailed" else bucket_scored[:1]
        top_b.sort(key=lambda x: x[1]["start"])
        ch_summary = " ".join(x[1]["text"] for x in top_b)

        chapters.append(
            {
                "timestamp": bucket[0]["timestamp"],
                "start": bucket[0]["start"],
                "title": ch_title,
                "summary": ch_summary,
            }
        )

    # Notable quotes: crisp punchy sentences between 12 and 34 words
    quote_candidates = [
        (sc, sent)
        for sc, _, sent in scored
        if 12 <= len(sent["text"].split()) <= 36
    ]
    notable_quotes = []
    used_quotes = set()
    for _, sent in quote_candidates:
        if len(notable_quotes) >= counts["quotes"]:
            break
        if sent["text"] in used_quotes:
            continue
        used_quotes.add(sent["text"])
        notable_quotes.append(
            {
                "timestamp": sent["timestamp"],
                "start": sent["start"],
                "quote": sent["text"],
            }
        )

    # Action items / study prompts
    action_cues = ("should", "start with", "make sure", "try", "build", "track", "use ", "pick ", "cache", "always", "never", "think like")
    action_sents = [
        sent["text"]
        for _, _, sent in scored
        if any(c in sent["text"].lower() for c in action_cues)
    ]
    action_items = action_sents[: counts["actions"]]
    if len(action_items) < counts["actions"]:
        for topic in topics:
            if len(action_items) >= counts["actions"]:
                break
            if mode == "study":
                action_items.append(f"Review and explain the role of {topic} discussed in this episode in your own words.")
            else:
                action_items.append(f"Apply the podcast's insights around {topic} to your current workflow or project.")

    return {
        "tldr": tldr,
        "key_takeaways": takeaways,
        "chapters": chapters,
        "notable_quotes": notable_quotes,
        "action_items": action_items,
        "topics": topics,
    }


def _compute_stats(transcript: dict, summary: dict) -> dict:
    orig_words = max(1, int(transcript.get("word_count") or 1))
    # Measure the core executive brief (TL;DR + unique takeaways) so read time & compression stay accurate
    seen = set()
    brief_parts = []
    for text in [summary.get("tldr", ""), *(summary.get("key_takeaways") or [])]:
        norm = text.strip()
        if norm and norm not in seen:
            seen.add(norm)
            brief_parts.append(norm)
    summary_words = max(1, len(" ".join(brief_parts).split()))

    compression_ratio = round(max(0.0, min(99.5, (1.0 - summary_words / orig_words) * 100.0)), 1)
    duration_sec = int(transcript.get("duration_seconds") or 0)
    listen_minutes = max(1, round(duration_sec / 60.0))
    read_minutes = max(1, round(summary_words / 220.0))
    minutes_saved = max(0, listen_minutes - read_minutes)

    return {
        "original_words": orig_words,
        "summary_words": summary_words,
        "compression_ratio": compression_ratio,
        "duration_seconds": duration_sec,
        "duration_formatted": transcript.get("duration_formatted") or format_timestamp(duration_sec),
        "listen_minutes": listen_minutes,
        "read_minutes": read_minutes,
        "minutes_saved": minutes_saved,
    }


def _friendly_llm_error(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()
    if "401" in msg or "invalid_api_key" in low or "incorrect api key" in low:
        return "API key rejected (401 Unauthorized)"
    if "429" in msg or "quota" in low or "rate limit" in low:
        return "API rate limit or quota exceeded (429)"
    if "timeout" in low or "connection" in low:
        return "Could not reach LLM endpoint"
    # Strip any API key-like tokens before showing a concise reason
    cleaned = re.sub(r"sk-[A-Za-z0-9_*-]+", "[redacted-key]", msg.split("\n")[0])
    return cleaned[:120]


def condense_podcast(
    transcript: dict,
    metadata: dict,
    mode: str = "executive",
    length: str = "medium",
    language: str = "English",
    llm_config: dict | None = None,
) -> dict:
    """Run AI condenser with automatic Map-Reduce chunking and smart local fallback."""
    mode = mode if mode in MODE_META else "executive"
    length = length if length in LENGTH_COUNTS else "medium"
    language = (language or "English").strip() or "English"
    segments = transcript["segments"]

    client, model, provider_label = _resolve_llm_client(llm_config)
    fallback_notice = None
    summary = None
    engine_used = "local-extractive"

    if client is not None:
        try:
            summary = _summarize_with_llm(
                segments=segments,
                metadata=metadata,
                mode=mode,
                length=length,
                language=language,
                client=client,
                model=model,
            )
            engine_used = provider_label
        except Exception as exc:
            short_err = _friendly_llm_error(exc)
            fallback_notice = (
                f"{short_err}. Automatically condensed using the built-in Local Smart Engine. "
                "Add a valid API key in AI Settings anytime for generative LLM output."
            )

    if summary is None:
        summary = _summarize_locally(
            segments=segments,
            metadata=metadata,
            mode=mode,
            length=length,
        )
        engine_used = "Local Smart Engine (Extractive)"
        if not fallback_notice and (llm_config or {}).get("engine") != "local":
            fallback_notice = (
                "Running in Local Smart Engine mode (no active API key). Add an OpenAI or "
                "OpenAI-compatible key in AI Settings to unlock generative LLM synthesis."
            )

    stats = _compute_stats(transcript, summary)
    return {
        "summary": summary,
        "stats": stats,
        "mode": mode,
        "mode_label": MODE_META[mode]["label"],
        "length": length,
        "language": language,
        "engine_used": engine_used,
        "fallback_notice": fallback_notice,
    }


def answer_podcast_question(
    question: str,
    segments: list[dict],
    metadata: dict,
    history: list[dict] | None = None,
    llm_config: dict | None = None,
) -> dict:
    """Grounded Q&A over a podcast transcript using TF-IDF passage retrieval + LLM or local fallback."""
    question = (question or "").strip()
    if not question:
        raise ValueError("Please enter a question about the podcast.")
    if not segments:
        raise ValueError("No transcript loaded to answer from.")

    # Build overlapping 3-segment passage windows for retrieval
    windows = []
    step = 2
    for i in range(0, len(segments), step):
        grp = segments[i : i + 4]
        if not grp:
            continue
        text = " ".join(s["text"] for s in grp)
        windows.append(
            {
                "start": grp[0]["start"],
                "timestamp": grp[0]["timestamp"],
                "text": text,
                "tokens": Counter(_tokenize(text)),
            }
        )

    q_tokens = _tokenize(question)
    n_win = max(len(windows), 1)
    df = Counter()
    for w in windows:
        df.update(w["tokens"].keys())

    ranked = []
    for w in windows:
        score = 0.0
        for qt in q_tokens:
            if qt in w["tokens"]:
                idf = math.log((n_win + 1) / (df[qt] + 1)) + 1.0
                score += idf * (1.0 + math.log(w["tokens"][qt]))
        # Substring bonus for exact short phrases
        if len(question) >= 4 and question.lower() in w["text"].lower():
            score += 4.0
        ranked.append((score, w))

    ranked.sort(key=lambda x: x[0], reverse=True)
    top_passages = [w for sc, w in ranked[:5] if sc > 0] or [w for _, w in ranked[:3]]
    top_passages.sort(key=lambda x: x["start"])

    citations = [
        {"timestamp": p["timestamp"], "start": p["start"], "excerpt": p["text"][:220]}
        for p in top_passages[:3]
    ]

    client, model, provider_label = _resolve_llm_client(llm_config)
    if client is not None:
        try:
            context_block = "\n".join(f"[{p['timestamp']}] {p['text']}" for p in top_passages)
            msgs = [
                {
                    "role": "system",
                    "content": (
                        f"You are answering questions about the podcast \"{metadata.get('title', 'Podcast')}\". "
                        "Answer concisely and accurately using ONLY the provided transcript excerpts. "
                        "Cite timestamps like [MM:SS] when referencing specific points. If the transcript "
                        "does not cover the question, clearly say so."
                    ),
                }
            ]
            for turn in (history or [])[-4:]:
                role = turn.get("role")
                content = turn.get("content")
                if role in ("user", "assistant") and content:
                    msgs.append({"role": role, "content": str(content)[:600]})
            msgs.append(
                {
                    "role": "user",
                    "content": f"Relevant transcript excerpts:\n{context_block}\n\nQuestion: {question}",
                }
            )
            resp = client.chat.completions.create(
                model=model,
                temperature=0.3,
                max_tokens=500,
                messages=msgs,
            )
            return {
                "answer": resp.choices[0].message.content.strip(),
                "citations": citations,
                "engine_used": provider_label,
            }
        except Exception:
            pass

    # Local grounded extractive response
    best_snippets = "\n".join(f"• [{p['timestamp']}] {p['text']}" for p in top_passages[:2])
    answer = (
        f"Based on the most relevant moments in the transcript:\n\n{best_snippets}"
    )
    return {
        "answer": answer,
        "citations": citations,
        "engine_used": "Local Smart Engine (Retrieval)",
    }
