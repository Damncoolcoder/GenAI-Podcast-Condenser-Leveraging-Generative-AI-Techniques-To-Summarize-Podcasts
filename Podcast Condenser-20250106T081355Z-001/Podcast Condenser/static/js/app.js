const state = {
    sourceType: "youtube",
    mode: "executive",
    currentResult: null,
    chatHistory: [],
    loadingTimer: null,
    activeDiagram: "mindmap",
    diagramZoom: 1,
    diagramRenderSeq: 0,
};

const DIAGRAM_CAPTIONS = {
    mindmap: "Visual hierarchy of the podcast's core themes, chapters, insights, and action plan.",
    flowchart: "Chronological flow from episode opening through key stages and synthesis to actionable outcomes.",
    erd: "Entity-Relationship model mapping the episode's key concepts, chapters, insights, quotes, and actions.",
};

const SETTINGS_KEY = "genai_podcast_condenser_settings_v2";
const THEME_KEY = "genai_podcast_condenser_theme_v2";

// ---------- Initialization ----------
document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initSourceTabs();
    initModePills();
    initResultTabs();
    initControls();
    initVisualMaps();
    initSettingsModal();
    initHistoryDrawer();
    initTts();
    refreshHistory();
});

function initTheme() {
    const saved = localStorage.getItem(THEME_KEY) || "dark";
    applyTheme(saved);
    document.getElementById("btnTheme").addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
        localStorage.setItem(THEME_KEY, next);
    });
}

function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    document.getElementById("themeIcon").textContent = theme === "dark" ? "☀️" : "🌙";
    // Re-render active Mermaid diagram to match the new theme
    if (state.currentResult && document.getElementById("tab-visuals")?.classList.contains("active")) {
        renderActiveDiagram();
    }
}

function initSourceTabs() {
    document.querySelectorAll(".source-tab").forEach((btn) => {
        btn.addEventListener("click", () => {
            const src = btn.dataset.source;
            state.sourceType = src;
            document.querySelectorAll(".source-tab").forEach((b) => {
                b.classList.toggle("active", b === btn);
                b.setAttribute("aria-selected", b === btn ? "true" : "false");
            });
            document.querySelectorAll(".source-panel").forEach((p) => {
                p.classList.toggle("active", p.id === `panel-${src}`);
            });
        });
    });
}

function initModePills() {
    document.querySelectorAll(".mode-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
            state.mode = btn.dataset.mode;
            document.querySelectorAll(".mode-pill").forEach((b) => b.classList.toggle("active", b === btn));
        });
    });
}

function initResultTabs() {
    document.querySelectorAll(".result-tab").forEach((btn) => {
        btn.addEventListener("click", () => switchResultTab(btn.dataset.tab));
    });
}

function switchResultTab(tabName) {
    document.querySelectorAll(".result-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    if (tabName === "visuals" && state.currentResult) {
        renderActiveDiagram();
    }
}

function initControls() {
    document.getElementById("btnCondense").addEventListener("click", () => runCondense("youtube"));
    document.getElementById("btnCondensePaste").addEventListener("click", () => runCondense("paste"));
    document.getElementById("btnCondenseSample").addEventListener("click", () => runCondense("sample"));
    document.getElementById("btnQuickDemo").addEventListener("click", () => runCondense("sample"));

    document.getElementById("videoUrl").addEventListener("keydown", (e) => {
        if (e.key === "Enter") runCondense("youtube");
    });

    document.querySelectorAll(".quick-yt").forEach((btn) => {
        btn.addEventListener("click", () => {
            document.getElementById("videoUrl").value = btn.dataset.url;
            runCondense("youtube");
        });
    });

    // Transcript search & copy
    document.getElementById("transcriptSearch").addEventListener("input", (e) => {
        renderTranscript(e.target.value);
    });
    document.getElementById("btnCopyTranscript").addEventListener("click", () => {
        if (!state.currentResult) return;
        const lines = (state.currentResult.transcript.segments || []).map((s) => `[${s.timestamp}] ${s.text}`);
        copyToClipboard(lines.join("\n"), "Full transcript copied!");
    });

    // Exports
    document.getElementById("btnCopyMd").addEventListener("click", () => {
        if (!state.currentResult) return;
        copyToClipboard(buildMarkdownExport(state.currentResult), "Markdown brief copied!");
    });
    document.getElementById("btnDownloadMd").addEventListener("click", () => {
        if (!state.currentResult) return;
        downloadFile(buildMarkdownExport(state.currentResult), `${slugify(state.currentResult.metadata.title)}.md`, "text/markdown");
    });
    document.getElementById("btnDownloadTxt").addEventListener("click", () => {
        if (!state.currentResult) return;
        downloadFile(buildPlainTextExport(state.currentResult), `${slugify(state.currentResult.metadata.title)}.txt`, "text/plain");
    });
    document.getElementById("btnDownloadJson").addEventListener("click", () => {
        if (!state.currentResult) return;
        downloadFile(JSON.stringify(state.currentResult, null, 2), `${slugify(state.currentResult.metadata.title)}.json`, "application/json");
    });

    // Chat Q&A
    document.getElementById("chatForm").addEventListener("submit", (e) => {
        e.preventDefault();
        sendChatQuestion();
    });
    document.querySelectorAll(".chat-starter").forEach((btn) => {
        btn.addEventListener("click", () => {
            document.getElementById("chatInput").value = btn.textContent;
            sendChatQuestion();
        });
    });
}

// ---------- Settings ----------
function loadSettings() {
    try {
        return JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
    } catch {
        return {};
    }
}

function initSettingsModal() {
    const modal = document.getElementById("settingsModal");
    const open = () => {
        const cfg = loadSettings();
        document.getElementById("cfgEngine").value = cfg.engine || "auto";
        document.getElementById("cfgApiKey").value = cfg.api_key || "";
        document.getElementById("cfgModel").value = cfg.model || "gpt-4o-mini";
        document.getElementById("cfgBaseUrl").value = cfg.base_url || "";
        modal.classList.remove("hidden");
    };
    const close = () => modal.classList.add("hidden");

    document.getElementById("btnSettings").addEventListener("click", open);
    document.getElementById("btnOpenSettingsFromNotice").addEventListener("click", open);
    document.getElementById("btnCloseSettings").addEventListener("click", close);
    modal.addEventListener("click", (e) => {
        if (e.target === modal) close();
    });

    document.getElementById("btnSaveSettings").addEventListener("click", () => {
        const cfg = {
            engine: document.getElementById("cfgEngine").value,
            api_key: document.getElementById("cfgApiKey").value.trim(),
            model: document.getElementById("cfgModel").value.trim(),
            base_url: document.getElementById("cfgBaseUrl").value.trim(),
        };
        localStorage.setItem(SETTINGS_KEY, JSON.stringify(cfg));
        close();
        showToast("AI Settings saved!");
    });

    document.getElementById("btnResetSettings").addEventListener("click", () => {
        localStorage.removeItem(SETTINGS_KEY);
        document.getElementById("cfgEngine").value = "auto";
        document.getElementById("cfgApiKey").value = "";
        document.getElementById("cfgModel").value = "gpt-4o-mini";
        document.getElementById("cfgBaseUrl").value = "";
        showToast("Settings reset to defaults");
    });
}

// ---------- Condense Flow ----------
async function runCondense(sourceType) {
    hideError();
    stopTts();

    const body = {
        source_type: sourceType,
        mode: state.mode,
        length: document.getElementById("lengthSelect").value,
        language: document.getElementById("langSelect").value,
        llm_config: loadSettings(),
    };

    if (sourceType === "youtube") {
        const url = document.getElementById("videoUrl").value.trim();
        if (!url) {
            showError("Please enter a YouTube podcast URL or 11-character video ID.");
            return;
        }
        body.url = url;
    } else if (sourceType === "paste") {
        const rawText = document.getElementById("pasteText").value.trim();
        if (rawText.length < 40) {
            showError("Please paste at least 40 characters of transcript text.");
            return;
        }
        body.raw_text = rawText;
        body.title = document.getElementById("pasteTitle").value.trim();
    }

    setLoading(true);
    try {
        const res = await fetch("/api/condense", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
            throw new Error(data.error || "Failed to condense podcast.");
        }
        renderResult(data);
        refreshHistory();
        showToast("Podcast condensed!");
    } catch (err) {
        showError(err.message || "Unexpected error while condensing.");
    } finally {
        setLoading(false);
    }
}

function setLoading(isLoading) {
    const loader = document.getElementById("loadingSection");
    const buttons = ["btnCondense", "btnCondensePaste", "btnCondenseSample"];
    buttons.forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.disabled = isLoading;
    });

    clearInterval(state.loadingTimer);
    if (!isLoading) {
        loader.classList.add("hidden");
        return;
    }

    loader.classList.remove("hidden");
    const steps = [document.getElementById("step1"), document.getElementById("step2"), document.getElementById("step3")];
    steps.forEach((s) => s.classList.remove("active", "done"));
    steps[0].classList.add("active");

    let stepIdx = 0;
    state.loadingTimer = setInterval(() => {
        if (stepIdx < steps.length - 1) {
            steps[stepIdx].classList.remove("active");
            steps[stepIdx].classList.add("done");
            stepIdx += 1;
            steps[stepIdx].classList.add("active");
        }
    }, 1100);
}

// ---------- Render Result ----------
function renderResult(data) {
    state.currentResult = data;
    state.chatHistory = [];

    const workspace = document.getElementById("resultsWorkspace");
    workspace.classList.remove("hidden");

    // Fallback notice
    const fbBanner = document.getElementById("fallbackBanner");
    if (data.fallback_notice) {
        document.getElementById("fallbackText").textContent = data.fallback_notice;
        fbBanner.classList.remove("hidden");
    } else {
        fbBanner.classList.add("hidden");
    }

    // Metrics
    const st = data.stats || {};
    document.getElementById("statDuration").textContent = st.duration_formatted || "--:--";
    document.getElementById("statWords").textContent = `${(st.original_words || 0).toLocaleString()} words`;
    document.getElementById("statReadTime").textContent = `${st.read_minutes || 1} min`;
    document.getElementById("statSummaryWords").textContent = `${(st.summary_words || 0).toLocaleString()} words`;
    document.getElementById("statSaved").textContent = st.minutes_saved > 0 ? `~${st.minutes_saved} min` : "<1 min";
    document.getElementById("statCompression").textContent = `${st.compression_ratio || 0}%`;
    document.getElementById("statEngine").textContent = data.engine_used || "AI Engine";

    // Episode Card & Player
    const meta = data.metadata || {};
    document.getElementById("badgeMode").textContent = data.mode_label || data.mode || "Brief";
    document.getElementById("badgeLang").textContent = data.language || "English";
    document.getElementById("episodeTitle").textContent = meta.title || "Untitled Podcast";
    document.getElementById("episodeAuthor").textContent = meta.author || "Podcast Creator";
    renderPlayer(meta.video_id, 0);

    // Topics
    const topicsWrap = document.getElementById("topicsContainer");
    topicsWrap.innerHTML = "";
    const topics = (data.summary && data.summary.topics) || [];
    if (topics.length === 0) {
        topicsWrap.innerHTML = `<span class="muted-small">No topics extracted.</span>`;
    } else {
        topics.forEach((topic) => {
            const btn = document.createElement("button");
            btn.className = "chip-btn";
            btn.textContent = `#${topic}`;
            btn.addEventListener("click", () => {
                document.getElementById("transcriptSearch").value = topic;
                renderTranscript(topic);
                switchResultTab("transcript");
            });
            topicsWrap.appendChild(btn);
        });
    }

    // Brief tab
    const sum = data.summary || {};
    document.getElementById("tldrText").textContent = sum.tldr || "";

    const takeawaysEl = document.getElementById("takeawaysList");
    takeawaysEl.innerHTML = "";
    (sum.key_takeaways || []).forEach((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        takeawaysEl.appendChild(li);
    });

    // Quotes
    const quotesEl = document.getElementById("quotesList");
    quotesEl.innerHTML = "";
    const quotes = sum.notable_quotes || [];
    document.getElementById("quotesSection").classList.toggle("hidden", quotes.length === 0);
    quotes.forEach((q) => {
        const card = document.createElement("div");
        card.className = "quote-card";
        card.innerHTML = `<blockquote>“${escapeHtml(q.quote)}”</blockquote>`;
        const tsBtn = createTimestampBtn(q.timestamp, q.start);
        card.appendChild(tsBtn);
        quotesEl.appendChild(card);
    });

    // Action Items
    const actionsEl = document.getElementById("actionsList");
    actionsEl.innerHTML = "";
    const actions = sum.action_items || [];
    document.getElementById("actionsHeading").textContent = data.mode === "study" ? "📚 Revision Prompts & Self-Check" : "✅ Action Items";
    document.getElementById("actionsSection").classList.toggle("hidden", actions.length === 0);
    actions.forEach((act) => {
        const label = document.createElement("label");
        label.className = "action-item";
        label.innerHTML = `<input type="checkbox"><span>${escapeHtml(act)}</span>`;
        const cb = label.querySelector("input");
        cb.addEventListener("change", () => label.classList.toggle("checked", cb.checked));
        actionsEl.appendChild(label);
    });

    // Chapters Tab
    const chapters = sum.chapters || [];
    document.getElementById("chaptersCount").textContent = chapters.length;
    const chaptersEl = document.getElementById("chaptersList");
    chaptersEl.innerHTML = "";
    chapters.forEach((ch) => {
        const card = document.createElement("div");
        card.className = "chapter-card";
        const head = document.createElement("div");
        head.className = "chapter-head";
        head.appendChild(createTimestampBtn(ch.timestamp, ch.start));
        const h4 = document.createElement("h4");
        h4.className = "chapter-title";
        h4.textContent = ch.title;
        head.appendChild(h4);
        const p = document.createElement("p");
        p.className = "chapter-summary";
        p.textContent = ch.summary;
        card.appendChild(head);
        card.appendChild(p);
        chaptersEl.appendChild(card);
    });

    // Reset Chat Tab
    const chatBox = document.getElementById("chatMessages");
    chatBox.innerHTML = `
        <div class="chat-bubble assistant">
            <strong>Podcast Assistant</strong>
            <p>Loaded “${escapeHtml(meta.title || "this episode")}”. Ask me anything and I'll cite exact timestamps from the transcript.</p>
        </div>
    `;

    // Transcript Tab
    document.getElementById("transcriptSearch").value = "";
    document.getElementById("transcriptCount").textContent = (data.transcript.segments || []).length;
    renderTranscript("");

    switchResultTab("brief");
    workspace.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderPlayer(videoId, startSec = 0) {
    const container = document.getElementById("playerContainer");
    if (videoId) {
        const sec = Math.max(0, Math.floor(startSec || 0));
        const autoplay = sec > 0 ? 1 : 0;
        container.innerHTML = `
            <iframe
                src="https://www.youtube.com/embed/${encodeURIComponent(videoId)}?start=${sec}&autoplay=${autoplay}&rel=0"
                title="YouTube podcast player"
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowfullscreen
            ></iframe>
        `;
    } else {
        const dur = state.currentResult?.stats?.duration_formatted || "00:00";
        container.innerHTML = `
            <div class="player-placeholder">
                <div class="wave-icon">🎙️</div>
                <strong>Transcript Studio Mode</strong>
                <span class="muted-small">Duration: ${escapeHtml(dur)} • Click timestamps to jump in Transcript</span>
            </div>
        `;
    }
}

function seekToTimestamp(seconds, timestampLabel) {
    const vid = state.currentResult?.metadata?.video_id;
    if (vid) {
        renderPlayer(vid, seconds);
        showToast(`Jumped video to ${timestampLabel}`);
    } else {
        // Highlight matching transcript row for non-YouTube sources
        switchResultTab("transcript");
        const rows = document.querySelectorAll(".transcript-row");
        let best = null;
        let minDiff = Infinity;
        rows.forEach((r) => {
            const diff = Math.abs(parseFloat(r.dataset.start || "0") - (seconds || 0));
            if (diff < minDiff) {
                minDiff = diff;
                best = r;
            }
        });
        if (best) {
            best.scrollIntoView({ behavior: "smooth", block: "center" });
            best.style.borderColor = "var(--coral)";
            setTimeout(() => { best.style.borderColor = ""; }, 1800);
        }
    }
}

function createTimestampBtn(timestamp, startSec) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ts-btn";
    btn.textContent = timestamp || "00:00";
    btn.title = `Jump to ${timestamp || "00:00"}`;
    btn.addEventListener("click", () => seekToTimestamp(startSec || 0, timestamp || "00:00"));
    return btn;
}

function renderTranscript(query) {
    const list = document.getElementById("transcriptList");
    const countEl = document.getElementById("transcriptMatchCount");
    list.innerHTML = "";
    if (!state.currentResult) return;

    const segments = state.currentResult.transcript.segments || [];
    const q = (query || "").trim().toLowerCase();
    const filtered = q ? segments.filter((s) => s.text.toLowerCase().includes(q)) : segments;

    countEl.textContent = q ? `${filtered.length} matches` : `${segments.length} segments`;

    filtered.forEach((seg) => {
        const row = document.createElement("div");
        row.className = "transcript-row";
        row.dataset.start = seg.start;
        row.appendChild(createTimestampBtn(seg.timestamp, seg.start));

        const span = document.createElement("span");
        if (q) {
            const escaped = escapeHtml(seg.text);
            const re = new RegExp(`(${escapeRegex(escapeHtml(q))})`, "gi");
            span.innerHTML = escaped.replace(re, "<mark>$1</mark>");
        } else {
            span.textContent = seg.text;
        }
        row.appendChild(span);
        list.appendChild(row);
    });
}

// ---------- Chat Q&A ----------
async function sendChatQuestion() {
    if (!state.currentResult) return;
    const input = document.getElementById("chatInput");
    const question = input.value.trim();
    if (!question) return;

    input.value = "";
    appendChatBubble("user", question);
    const thinking = appendChatBubble("assistant", "Searching transcript & synthesizing answer...");

    const btn = document.getElementById("btnChatSend");
    btn.disabled = true;

    try {
        const res = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                question,
                segments: state.currentResult.transcript.segments,
                metadata: state.currentResult.metadata,
                history: state.chatHistory,
                llm_config: loadSettings(),
            }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Could not answer question.");

        thinking.remove();
        appendChatBubble("assistant", data.answer, data.citations || []);
        state.chatHistory.push({ role: "user", content: question });
        state.chatHistory.push({ role: "assistant", content: data.answer });
    } catch (err) {
        thinking.remove();
        appendChatBubble("assistant", `Error: ${err.message}`);
    } finally {
        btn.disabled = false;
    }
}

function appendChatBubble(role, text, citations = []) {
    const box = document.getElementById("chatMessages");
    const div = document.createElement("div");
    div.className = `chat-bubble ${role}`;
    const label = role === "user" ? "You" : "Podcast Assistant";
    div.innerHTML = `<strong>${label}</strong><p>${escapeHtml(text)}</p>`;

    if (citations.length > 0) {
        const citeWrap = document.createElement("div");
        citeWrap.className = "chat-citations";
        citations.forEach((c) => {
            citeWrap.appendChild(createTimestampBtn(c.timestamp, c.start));
        });
        div.appendChild(citeWrap);
    }

    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
}

// ---------- Audio Summary Recap (Web Speech API) ----------
function initTts() {
    document.getElementById("btnTtsPlay").addEventListener("click", playTts);
    document.getElementById("btnTtsStop").addEventListener("click", stopTts);
}

function playTts() {
    if (!state.currentResult) return;
    if (!("speechSynthesis" in window)) {
        showToast("Speech playback is not supported in this browser.");
        return;
    }
    window.speechSynthesis.cancel();
    const sum = state.currentResult.summary || {};
    const text = [
        `Summary of ${state.currentResult.metadata.title}.`,
        sum.tldr || "",
        "Key takeaways.",
        ...(sum.key_takeaways || []),
    ].join(" ");

    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = parseFloat(document.getElementById("ttsSpeed").value || "1");
    utter.onend = () => {
        document.getElementById("btnTtsPlay").textContent = "▶ Play Recap";
        document.getElementById("btnTtsStop").disabled = true;
    };

    document.getElementById("btnTtsPlay").textContent = "🔊 Playing...";
    document.getElementById("btnTtsStop").disabled = false;
    window.speechSynthesis.speak(utter);
}

function stopTts() {
    if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
    }
    document.getElementById("btnTtsPlay").textContent = "▶ Play Recap";
    document.getElementById("btnTtsStop").disabled = true;
}

// ---------- History Drawer ----------
function initHistoryDrawer() {
    const drawer = document.getElementById("historyDrawer");
    const backdrop = document.getElementById("drawerBackdrop");
    const open = () => {
        drawer.classList.remove("hidden");
        backdrop.classList.remove("hidden");
        refreshHistory();
    };
    const close = () => {
        drawer.classList.add("hidden");
        backdrop.classList.add("hidden");
    };

    document.getElementById("btnHistory").addEventListener("click", open);
    document.getElementById("btnCloseHistory").addEventListener("click", close);
    backdrop.addEventListener("click", close);

    document.getElementById("btnClearHistory").addEventListener("click", async () => {
        await fetch("/api/history", { method: "DELETE" });
        refreshHistory();
        showToast("History cleared");
    });
}

async function refreshHistory() {
    try {
        const res = await fetch("/api/history");
        const data = await res.json();
        const items = data.items || [];
        document.getElementById("historyCount").textContent = items.length;
        const list = document.getElementById("historyList");
        list.innerHTML = "";

        if (items.length === 0) {
            list.innerHTML = `<p class="muted-small">No condensed podcasts yet. Condense a YouTube video or run the demo!</p>`;
            return;
        }

        items.forEach((item) => {
            const card = document.createElement("div");
            card.className = "history-item";
            card.innerHTML = `
                <div class="history-item-top">
                    <h4>${escapeHtml(item.title)}</h4>
                    <button class="history-del" title="Delete">✕</button>
                </div>
                <div class="history-meta">
                    <span>${escapeHtml(item.mode)}</span>
                    <span>• ${escapeHtml(item.duration_formatted || "00:00")}</span>
                    <span>• ${Math.round(item.compression_ratio || 0)}% condensed</span>
                </div>
            `;

            card.querySelector(".history-del").addEventListener("click", async (e) => {
                e.stopPropagation();
                await fetch(`/api/history/${item.id}`, { method: "DELETE" });
                refreshHistory();
            });

            card.addEventListener("click", async () => {
                const detailRes = await fetch(`/api/history/${item.id}`);
                if (detailRes.ok) {
                    const entry = await detailRes.json();
                    renderResult(entry);
                    document.getElementById("historyDrawer").classList.add("hidden");
                    document.getElementById("drawerBackdrop").classList.add("hidden");
                }
            });

            list.appendChild(card);
        });
    } catch {
        // Ignore transient history fetch errors
    }
}

// ---------- Visual Maps (Mind Map, Flow Chart, ERD) ----------
function initVisualMaps() {
    document.querySelectorAll(".diagram-pill").forEach((btn) => {
        btn.addEventListener("click", () => {
            state.activeDiagram = btn.dataset.diagram;
            state.diagramZoom = 1;
            updateZoomUI();
            document.querySelectorAll(".diagram-pill").forEach((b) => b.classList.toggle("active", b === btn));
            renderActiveDiagram();
        });
    });

    document.getElementById("btnZoomIn").addEventListener("click", () => {
        state.diagramZoom = Math.min(2.2, +(state.diagramZoom + 0.15).toFixed(2));
        updateZoomUI();
    });
    document.getElementById("btnZoomOut").addEventListener("click", () => {
        state.diagramZoom = Math.max(0.5, +(state.diagramZoom - 0.15).toFixed(2));
        updateZoomUI();
    });
    document.getElementById("btnZoomReset").addEventListener("click", () => {
        state.diagramZoom = 1;
        updateZoomUI();
    });

    document.getElementById("btnToggleCode").addEventListener("click", () => {
        document.getElementById("diagramCodeWrap").classList.toggle("hidden");
    });

    document.getElementById("btnCopyMermaid").addEventListener("click", () => {
        const code = getActiveDiagramCode();
        if (!code) return;
        copyToClipboard(code, "Mermaid diagram code copied!");
    });

    document.getElementById("btnDownloadSvg").addEventListener("click", downloadActiveSvg);
    document.getElementById("btnDownloadPng").addEventListener("click", downloadActivePng);
}

function updateZoomUI() {
    const canvas = document.getElementById("diagramCanvas");
    const label = document.getElementById("zoomLabel");
    if (canvas) canvas.style.transform = `scale(${state.diagramZoom})`;
    if (label) label.textContent = `${Math.round(state.diagramZoom * 100)}%`;
}

function getActiveDiagramCode() {
    return state.currentResult?.diagrams?.[state.activeDiagram] || "";
}

async function ensureDiagramsLoaded() {
    if (!state.currentResult) return;
    if (state.currentResult.diagrams && state.currentResult.diagrams.mindmap) return;

    const res = await fetch("/api/diagrams", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            metadata: state.currentResult.metadata,
            summary: state.currentResult.summary,
            llm_config: loadSettings(),
        }),
    });
    if (res.ok) {
        const d = await res.json();
        state.currentResult.diagrams = d.diagrams;
    }
}

async function renderActiveDiagram() {
    const canvas = document.getElementById("diagramCanvas");
    const codeEl = document.getElementById("diagramCode");
    const captionEl = document.getElementById("diagramCaption");
    if (!canvas || !state.currentResult) return;

    captionEl.textContent = DIAGRAM_CAPTIONS[state.activeDiagram] || "";
    canvas.innerHTML = `<p class="muted-small">Rendering diagram...</p>`;

    try {
        await ensureDiagramsLoaded();
    } catch {
        canvas.innerHTML = `<p class="muted-small">Could not load diagram data.</p>`;
        return;
    }

    const code = getActiveDiagramCode();
    codeEl.textContent = code;

    if (!code) {
        canvas.innerHTML = `<p class="muted-small">No diagram available for this episode.</p>`;
        return;
    }

    if (typeof window.mermaid === "undefined") {
        canvas.innerHTML = `<p class="muted-small">Mermaid renderer could not load (offline?). Click "Code" to view or copy the diagram source.</p>`;
        document.getElementById("diagramCodeWrap").classList.remove("hidden");
        return;
    }

    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    window.mermaid.initialize({
        startOnLoad: false,
        securityLevel: "loose",
        theme: isDark ? "dark" : "default",
        flowchart: { htmlLabels: false },
        themeVariables: isDark
            ? {
                  primaryColor: "#ff5e62",
                  primaryTextColor: "#ffffff",
                  primaryBorderColor: "#ff9966",
                  lineColor: "#94a3b8",
                  secondaryColor: "#1e293b",
                  tertiaryColor: "#161c2a",
                  fontFamily: "Inter, sans-serif",
              }
            : {
                  primaryColor: "#fff1f2",
                  primaryTextColor: "#111827",
                  primaryBorderColor: "#ff5e62",
                  lineColor: "#475569",
                  secondaryColor: "#f8fafc",
                  tertiaryColor: "#ffffff",
                  attributeBackgroundColorOdd: "#ffffff",
                  attributeBackgroundColorEven: "#f8fafc",
                  fontFamily: "Inter, sans-serif",
              },
    });

    try {
        state.diagramRenderSeq += 1;
        const renderId = `mmd_${state.activeDiagram}_${state.diagramRenderSeq}`;
        const { svg } = await window.mermaid.render(renderId, code);
        canvas.innerHTML = svg;
        updateZoomUI();
    } catch (err) {
        console.error("Mermaid render error:", err);
        canvas.innerHTML = `<p class="muted-small">Diagram render error: ${escapeHtml(err.message || String(err))}. Click "Code" to inspect.</p>`;
    }
}

function downloadActiveSvg() {
    const svgEl = document.querySelector("#diagramCanvas svg");
    if (!svgEl) {
        showToast("No rendered diagram to export yet.");
        return;
    }
    const serializer = new XMLSerializer();
    const svgStr = serializer.serializeToString(svgEl);
    const base = slugify(state.currentResult?.metadata?.title || "podcast");
    downloadFile(svgStr, `${base}-${state.activeDiagram}.svg`, "image/svg+xml;charset=utf-8");
}

function downloadActivePng() {
    const svgEl = document.querySelector("#diagramCanvas svg");
    if (!svgEl) {
        showToast("No rendered diagram to export yet.");
        return;
    }
    const rect = svgEl.getBoundingClientRect();
    const width = Math.max(600, Math.round(rect.width / (state.diagramZoom || 1)));
    const height = Math.max(400, Math.round(rect.height / (state.diagramZoom || 1)));
    const scale = 2;

    const cloned = svgEl.cloneNode(true);
    cloned.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    cloned.setAttribute("width", width);
    cloned.setAttribute("height", height);
    const svgStr = new XMLSerializer().serializeToString(cloned);
    const dataUrl = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgStr);

    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
        try {
            const c = document.createElement("canvas");
            c.width = width * scale;
            c.height = height * scale;
            const ctx = c.getContext("2d");
            const isDark = document.documentElement.getAttribute("data-theme") === "dark";
            ctx.fillStyle = isDark ? "#161c2a" : "#ffffff";
            ctx.fillRect(0, 0, c.width, c.height);
            ctx.scale(scale, scale);
            ctx.drawImage(img, 0, 0, width, height);

            const pngData = c.toDataURL("image/png");
            const a = document.createElement("a");
            const base = slugify(state.currentResult?.metadata?.title || "podcast");
            a.href = pngData;
            a.download = `${base}-${state.activeDiagram}.png`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            showToast(`Downloaded ${base}-${state.activeDiagram}.png`);
        } catch {
            // Fallback cleanly to SVG if a browser taints foreignObject canvas
            downloadActiveSvg();
            showToast("Browser blocked PNG canvas export — downloaded lossless SVG instead.");
        }
    };
    img.onerror = () => {
        downloadActiveSvg();
        showToast("Downloaded lossless SVG diagram instead.");
    };
    img.src = dataUrl;
}

// ---------- Export Builders ----------
function buildMarkdownExport(data) {
    const meta = data.metadata || {};
    const sum = data.summary || {};
    const st = data.stats || {};
    const lines = [
        `# ${meta.title || "Podcast Summary"}`,
        meta.author ? `**Creator:** ${meta.author}` : "",
        meta.url ? `**Source:** ${meta.url}` : "",
        `**Mode:** ${data.mode_label || data.mode} | **Duration:** ${st.duration_formatted || "--:--"} | **Compression:** ${st.compression_ratio || 0}%`,
        "",
        "## TL;DR",
        sum.tldr || "",
        "",
        "## Key Takeaways",
        ...(sum.key_takeaways || []).map((t) => `- ${t}`),
        "",
        "## Timestamped Chapters",
        ...(sum.chapters || []).map((c) => `- **[${c.timestamp}] ${c.title}** — ${c.summary}`),
        "",
        "## Notable Quotes",
        ...(sum.notable_quotes || []).map((q) => `> "${q.quote}" (${q.timestamp})`),
        "",
        "## Action Items",
        ...(sum.action_items || []).map((a) => `- [ ] ${a}`),
    ];
    const diagrams = data.diagrams || {};
    if (diagrams.mindmap) {
        lines.push("", "## Visual Mind Map", "```mermaid", diagrams.mindmap, "```");
    }
    if (diagrams.flowchart) {
        lines.push("", "## Visual Flow Chart", "```mermaid", diagrams.flowchart, "```");
    }
    if (diagrams.erd) {
        lines.push("", "## Visual ERD / Concept Diagram", "```mermaid", diagrams.erd, "```");
    }
    return lines.filter((l) => l !== null && l !== undefined).join("\n");
}

function buildPlainTextExport(data) {
    return buildMarkdownExport(data).replace(/^#+\s*/gm, "").replace(/\*\*/g, "");
}

function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Downloaded ${filename}`);
}

async function copyToClipboard(text, message) {
    try {
        await navigator.clipboard.writeText(text);
        showToast(message);
    } catch {
        showToast("Could not copy automatically — please copy manually.");
    }
}

// ---------- Helpers ----------
function showError(msg) {
    document.getElementById("errorText").textContent = msg;
    document.getElementById("errorBanner").classList.remove("hidden");
}

function hideError() {
    document.getElementById("errorBanner").classList.add("hidden");
}

function showToast(msg) {
    const toast = document.getElementById("toast");
    toast.textContent = msg;
    toast.classList.remove("hidden");
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toast.classList.add("hidden"), 2600);
}

function escapeHtml(str) {
    return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function slugify(str) {
    return (str || "podcast-summary").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "podcast-summary";
}
