import json
import re
from services.summarizer_service import _extract_json_object, _resolve_llm_client


def _clean_label(text: str, max_len: int = 44) -> str:
    """Sanitize a string so it is 100% safe inside Mermaid labels."""
    s = re.sub(r"[\r\n\t]+", " ", str(text or ""))
    # Convert MM:SS timestamps into readable MMmSSs before stripping colons
    s = re.sub(r"\b(\d{1,2}):(\d{2})\b", r"\1m\2s", s)
    # Remove characters that break Mermaid mindmap / flowchart parsers
    s = re.sub(r'["`{}[\]()<>|#;:]', "", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip(" ,.-") + "…"
    return s or "Concept"


def _clean_er_entity(text: str, fallback: str = "CONCEPT") -> str:
    """Strictly valid Mermaid erDiagram entity identifier (UPPER_SNAKE_CASE)."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", str(text or "").upper()).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}" if cleaned else fallback
    return cleaned[:24]


def _clean_er_attr(text: str, fallback: str = "detail") -> str:
    """Strictly valid Mermaid erDiagram attribute identifier (snake_case)."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", str(text or "").lower()).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}" if cleaned else fallback
    return cleaned[:26]


def _build_local_blueprint(metadata: dict, summary: dict) -> dict:
    """Build structured diagram data deterministically from summary fields."""
    title = metadata.get("title") or "Podcast Episode"
    chapters = summary.get("chapters") or []
    takeaways = summary.get("key_takeaways") or []
    topics = summary.get("topics") or []
    actions = summary.get("action_items") or []
    quotes = summary.get("notable_quotes") or []

    # 1. Mind Map branches
    branches = []
    if topics:
        branches.append(
            {
                "name": "Core Themes",
                "items": [t for t in topics[:6]],
            }
        )
    if chapters:
        branches.append(
            {
                "name": "Episode Chapters",
                "items": [f"{c.get('timestamp', '00:00')} {c.get('title', 'Segment')}" for c in chapters[:6]],
            }
        )
    if takeaways:
        branches.append(
            {
                "name": "Key Insights",
                "items": [t for t in takeaways[:5]],
            }
        )
    if actions:
        branches.append(
            {
                "name": "Action Plan",
                "items": [a for a in actions[:4]],
            }
        )

    # 2. Flowchart stages (Chronological episode flow -> synthesis -> outcomes)
    flow_steps = []
    for idx, ch in enumerate(chapters[:6], start=1):
        flow_steps.append(
            {
                "id": f"CH{idx}",
                "label": f"{ch.get('timestamp', '00:00')} - {ch.get('title', f'Part {idx}')}",
                "detail": ch.get("summary", ""),
            }
        )
    if not flow_steps:
        for idx, tk in enumerate(takeaways[:5], start=1):
            flow_steps.append({"id": f"CH{idx}", "label": tk, "detail": ""})

    flow_outcomes = actions[:3] if actions else takeaways[:3]

    # 3. ERD Entities & Relationships (Domain + Podcast Knowledge Model)
    top_topics = topics[:4] or ["AI_SYSTEM", "WORKFLOW", "EVALUATION"]
    domain_entities = []
    seen_names = {"PODCAST_EPISODE", "CHAPTER", "KEY_INSIGHT", "ACTION_ITEM"}

    for idx, topic in enumerate(top_topics[:3]):
        ename = _clean_er_entity(topic, fallback=f"TOPIC_{idx + 1}")
        if ename in seen_names:
            ename = f"{ename}_CONCEPT"
        seen_names.add(ename)
        domain_entities.append(
            {
                "name": ename,
                "attributes": [
                    ("string", "concept_id PK"),
                    ("string", "theme_label"),
                    ("string", "key_evidence"),
                    ("string", "applied_outcome"),
                ],
                "relation_to": "CHAPTER" if idx == 0 else ("KEY_INSIGHT" if idx == 1 else "ACTION_ITEM"),
                "relation_label": "explored_in" if idx == 0 else ("shapes" if idx == 1 else "drives"),
            }
        )

    er_entities = [
        {
            "name": "PODCAST_EPISODE",
            "attributes": [
                ("string", "episode_id PK"),
                ("string", "title"),
                ("string", "creator"),
                ("int", "duration_sec"),
            ],
        },
        {
            "name": "CHAPTER",
            "attributes": [
                ("int", "chapter_id PK"),
                ("string", "timestamp"),
                ("string", "topic_title"),
                ("string", "summary"),
            ],
        },
        {
            "name": "KEY_INSIGHT",
            "attributes": [
                ("int", "insight_id PK"),
                ("string", "takeaway_text"),
                ("string", "quote_ref"),
            ],
        },
        {
            "name": "ACTION_ITEM",
            "attributes": [
                ("int", "action_id PK"),
                ("string", "next_step"),
                ("string", "priority"),
            ],
        },
    ]

    er_relations = [
        ("PODCAST_EPISODE", "||--|{", "CHAPTER", "contains"),
        ("CHAPTER", "||--o{", "KEY_INSIGHT", "yields"),
        ("KEY_INSIGHT", "}o--o{", "ACTION_ITEM", "inspires"),
    ]

    for de in domain_entities:
        er_entities.append({"name": de["name"], "attributes": de["attributes"]})
        er_relations.append((de["name"], "}o--o{", de["relation_to"], de["relation_label"]))

    if quotes:
        er_entities.append(
            {
                "name": "NOTABLE_QUOTE",
                "attributes": [
                    ("int", "quote_id PK"),
                    ("string", "timestamp"),
                    ("string", "quote_excerpt"),
                ],
            }
        )
        er_relations.append(("CHAPTER", "||--o{", "NOTABLE_QUOTE", "highlights"))

    return {
        "root_title": title,
        "mindmap_branches": branches,
        "flow_steps": flow_steps,
        "flow_outcomes": flow_outcomes,
        "er_entities": er_entities,
        "er_relations": er_relations,
    }


def _enrich_blueprint_with_llm(metadata: dict, summary: dict, llm_config: dict | None) -> dict | None:
    """Optionally ask the configured LLM for domain-specific concept entities & flow labels."""
    client, model, _ = _resolve_llm_client(llm_config)
    if client is None:
        return None

    prompt = f"""
Given this podcast summary, extract a clean visual diagram blueprint in strict JSON:
{{
  "root_title": "Short 3-6 word episode theme",
  "mindmap_branches": [
    {{"name": "Branch Title", "items": ["Short item 1", "Short item 2", "Short item 3"]}}
  ],
  "flow_steps": [
    {{"label": "Short stage title", "detail": "One concise phrase"}}
  ],
  "flow_outcomes": ["Outcome 1", "Outcome 2"],
  "er_entities": [
    {{"name": "ENTITY_NAME", "attributes": [["string", "attr_one"], ["string", "attr_two"]]}}
  ],
  "er_relations": [
    ["ENTITY_A", "||--o{{", "ENTITY_B", "verb_phrase"]
  ]
}}
Keep 4 mindmap branches (3-4 short items each), 4-6 sequential flow_steps, 4-6 domain er_entities modeling the concepts discussed in the podcast, and 4-6 er_relations using valid Mermaid cardinality (||--||, ||--o{{, ||--|{{, }}o--o{{). Return ONLY JSON.
""".strip()

    user_content = json.dumps(
        {
            "title": metadata.get("title", ""),
            "tldr": summary.get("tldr", ""),
            "topics": summary.get("topics", []),
            "chapters": summary.get("chapters", [])[:6],
            "key_takeaways": summary.get("key_takeaways", [])[:6],
            "action_items": summary.get("action_items", [])[:4],
        },
        ensure_ascii=False,
    )

    try:
        kwargs = {
            "model": model,
            "temperature": 0.3,
            "max_tokens": 1200,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_content},
            ],
        }
        try:
            resp = client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
        except Exception:
            resp = client.chat.completions.create(**kwargs)
        parsed = _extract_json_object(resp.choices[0].message.content)
        if parsed.get("mindmap_branches") and parsed.get("flow_steps") and parsed.get("er_entities"):
            return parsed
    except Exception:
        pass
    return None


def _compile_mindmap(bp: dict) -> str:
    root = _clean_label(bp.get("root_title", "Podcast Summary"), max_len=36)
    lines = [
        "mindmap",
        f"  root(({root}))",
    ]
    for branch in (bp.get("mindmap_branches") or [])[:5]:
        bname = _clean_label(branch.get("name", "Theme"), max_len=28)
        lines.append(f"    {bname}")
        for item in (branch.get("items") or [])[:5]:
            item_clean = _clean_label(item, max_len=42)
            lines.append(f"      {item_clean}")
    return "\n".join(lines)


def _compile_flowchart(bp: dict) -> str:
    root = _clean_label(bp.get("root_title", "Podcast Episode"), max_len=38)
    steps = (bp.get("flow_steps") or [])[:6]
    outcomes = (bp.get("flow_outcomes") or [])[:3]

    lines = [
        "flowchart TD",
        f'    START(["🎙️ {root}"])',
    ]

    prev = "START"
    for idx, st in enumerate(steps, start=1):
        nid = f"S{idx}"
        label = _clean_label(st.get("label", f"Stage {idx}"), max_len=40)
        lines.append(f'    {nid}["{idx}. {label}"]')
        lines.append(f"    {prev} --> {nid}")
        prev = nid

    lines.append('    SYNTH{"✦ Core Synthesis"}')
    lines.append(f"    {prev} --> SYNTH")

    if outcomes:
        for idx, out in enumerate(outcomes, start=1):
            oid = f"OUT{idx}"
            olabel = _clean_label(out, max_len=38)
            lines.append(f'    {oid}(["✅ {olabel}"])')
            lines.append(f"    SYNTH --> {oid}")
    else:
        lines.append('    OUT1(["✅ Condensed Brief Ready"])')
        lines.append("    SYNTH --> OUT1")

    lines.extend(
        [
            "    classDef startNode fill:#ff5e62,stroke:#ff9966,color:#ffffff,stroke-width:2px",
            "    classDef stepNode fill:#1e293b,stroke:#ff9966,color:#f8fafc,stroke-width:1.5px",
            "    classDef synthNode fill:#312e81,stroke:#818cf8,color:#ffffff,stroke-width:2px",
            "    classDef outNode fill:#065f46,stroke:#34d399,color:#ecfdf5,stroke-width:1.5px",
            "    class START startNode",
            "    class SYNTH synthNode",
        ]
    )
    if steps:
        lines.append("    class " + ",".join(f"S{i}" for i in range(1, len(steps) + 1)) + " stepNode")
    out_count = len(outcomes) if outcomes else 1
    lines.append("    class " + ",".join(f"OUT{i}" for i in range(1, out_count + 1)) + " outNode")
    return "\n".join(lines)


def _compile_erd(bp: dict) -> str:
    valid_cards = {"||--||", "||--o{", "||--|{", "}o--o{", "}|--|{", "}o--||", "}|--||"}
    lines = ["erDiagram"]
    defined_entities = set()

    for ent in (bp.get("er_entities") or [])[:7]:
        ename = _clean_er_entity(ent.get("name", "CONCEPT"))
        if ename in defined_entities:
            continue
        defined_entities.add(ename)
        lines.append(f"    {ename} {{")
        attrs = ent.get("attributes") or [("string", "name"), ("string", "summary")]
        seen_attrs = set()
        for pair in attrs[:5]:
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                atype = re.sub(r"[^a-zA-Z]", "", str(pair[0])).lower() or "string"
                if atype not in ("string", "int", "float", "boolean", "date"):
                    atype = "string"
                raw_name = str(pair[1]).strip()
                parts = raw_name.split()
                aname = _clean_er_attr(parts[0])
                key_flag = " PK" if len(parts) > 1 and parts[1].upper() in ("PK", "FK") else ""
                if aname not in seen_attrs:
                    seen_attrs.add(aname)
                    lines.append(f"        {atype} {aname}{key_flag}")
        if not seen_attrs:
            lines.append("        string title")
        lines.append("    }")

    added_rels = 0
    for rel in (bp.get("er_relations") or [])[:8]:
        if not isinstance(rel, (list, tuple)) or len(rel) < 4:
            continue
        left = _clean_er_entity(rel[0])
        card = str(rel[1]).strip()
        right = _clean_er_entity(rel[2])
        verb = _clean_label(rel[3], max_len=24) or "relates_to"
        if card not in valid_cards:
            card = "}o--o{"
        if left in defined_entities and right in defined_entities and left != right:
            lines.append(f'    {left} {card} {right} : "{verb}"')
            added_rels += 1

    # Guarantee at least a chain of relationships if none matched
    if added_rels == 0 and len(defined_entities) >= 2:
        ordered = list(defined_entities)
        for i in range(len(ordered) - 1):
            lines.append(f'    {ordered[i]} ||--o{{ {ordered[i + 1]} : "relates_to"')

    return "\n".join(lines)


def generate_diagrams(metadata: dict, summary: dict, llm_config: dict | None = None) -> dict:
    """Generate validated Mermaid Mind Map, Flow Chart, and ERD diagrams from a podcast summary."""
    bp = _enrich_blueprint_with_llm(metadata, summary, llm_config) or _build_local_blueprint(metadata, summary)
    return {
        "mindmap": _compile_mindmap(bp),
        "flowchart": _compile_flowchart(bp),
        "erd": _compile_erd(bp),
    }
