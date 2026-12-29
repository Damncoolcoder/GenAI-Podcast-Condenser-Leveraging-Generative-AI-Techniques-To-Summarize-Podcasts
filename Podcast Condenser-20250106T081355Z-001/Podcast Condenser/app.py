import os
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

from services import diagram_service, history_service, summarizer_service, youtube_service

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)
CORS(app)

# Ensure SQLite history database exists
history_service.init_db()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "version": "2.0.0",
            "has_env_key": bool((os.getenv("OPENAI_API_KEY") or "").strip()),
            "default_model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            "modes": {k: v["label"] for k, v in summarizer_service.MODE_META.items()},
        }
    )


@app.route("/api/condense", methods=["POST"])
@app.route("/summarize", methods=["POST"])
def condense():
    data = request.get_json(silent=True) or {}
    source_type = (data.get("source_type") or "youtube").strip().lower()
    mode = (data.get("mode") or "executive").strip().lower()
    length = (data.get("length") or "medium").strip().lower()
    language = (data.get("language") or "English").strip() or "English"
    llm_config = data.get("llm_config") or {}

    try:
        if source_type == "sample":
            bundle = youtube_service.get_sample_podcast()
            metadata = bundle["metadata"]
            transcript = bundle["transcript"]
        elif source_type == "paste":
            bundle = youtube_service.parse_pasted_transcript(
                raw_text=data.get("raw_text") or "",
                title=data.get("title") or "",
            )
            metadata = bundle["metadata"]
            transcript = bundle["transcript"]
        else:
            source_type = "youtube"
            video_url = (data.get("url") or "").strip()
            video_id = youtube_service.extract_video_id(video_url)
            if not video_id:
                return jsonify(
                    {
                        "error": (
                            "Invalid YouTube URL or video ID. Supported formats include "
                            "youtube.com/watch?v=..., youtu.be/..., shorts/..., live/..., or an 11-char ID."
                        )
                    }
                ), 400
            metadata = youtube_service.fetch_video_metadata(video_id)
            transcript = youtube_service.fetch_transcript(video_id)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as exc:
        return jsonify({"error": f"Could not fetch transcript: {exc}"}), 500

    try:
        condensed = summarizer_service.condense_podcast(
            transcript=transcript,
            metadata=metadata,
            mode=mode,
            length=length,
            language=language,
            llm_config=llm_config,
        )
    except Exception as exc:
        return jsonify({"error": f"Condensation failed: {exc}"}), 500

    diagrams = diagram_service.generate_diagrams(
        metadata=metadata,
        summary=condensed["summary"],
        llm_config=llm_config,
    )

    payload = {
        "source_type": source_type,
        "metadata": metadata,
        "transcript": transcript,
        "summary": condensed["summary"],
        "diagrams": diagrams,
        "stats": condensed["stats"],
        "mode": condensed["mode"],
        "mode_label": condensed["mode_label"],
        "length": condensed["length"],
        "language": condensed["language"],
        "engine_used": condensed["engine_used"],
        "fallback_notice": condensed["fallback_notice"],
    }

    try:
        payload["history_id"] = history_service.save_entry(payload)
    except Exception:
        payload["history_id"] = None

    return jsonify(payload)


@app.route("/api/diagrams", methods=["POST"])
def build_diagrams():
    data = request.get_json(silent=True) or {}
    metadata = data.get("metadata") or {}
    summary = data.get("summary") or {}
    llm_config = data.get("llm_config") or {}
    try:
        diagrams = diagram_service.generate_diagrams(
            metadata=metadata,
            summary=summary,
            llm_config=llm_config,
        )
        return jsonify({"diagrams": diagrams})
    except Exception as exc:
        return jsonify({"error": f"Could not generate diagrams: {exc}"}), 500


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    try:
        result = summarizer_service.answer_podcast_question(
            question=data.get("question") or "",
            segments=data.get("segments") or [],
            metadata=data.get("metadata") or {},
            history=data.get("history") or [],
            llm_config=data.get("llm_config") or {},
        )
        return jsonify(result)
    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as exc:
        return jsonify({"error": f"Could not answer question: {exc}"}), 500


@app.route("/api/history", methods=["GET"])
def list_history():
    return jsonify({"items": history_service.list_entries(limit=30)})


@app.route("/api/history/<int:entry_id>", methods=["GET"])
def get_history_item(entry_id: int):
    entry = history_service.get_entry(entry_id)
    if not entry:
        return jsonify({"error": "History entry not found."}), 404
    return jsonify(entry)


@app.route("/api/history/<int:entry_id>", methods=["DELETE"])
def delete_history_item(entry_id: int):
    deleted = history_service.delete_entry(entry_id)
    if not deleted:
        return jsonify({"error": "History entry not found."}), 404
    return jsonify({"deleted": True, "id": entry_id})


@app.route("/api/history", methods=["DELETE"])
def clear_history():
    removed = history_service.clear_all()
    return jsonify({"cleared": True, "removed": removed})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5050)),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
