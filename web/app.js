/* Line One Hebrew Bible — Reader State, Navigation, Personal Study, Search & Provenance Controller */

const state = {
  books: [],
  book: "Gen",
  chapter: 1,
  mode: "rootatoms",
  order: "ltr",
  showMarkers: true,
  showHebrew: false,
  showParallelRootline: false,
  showBrackets: false,
  showHoverChoices: true,
  lens: "scholarly",
  showRootEchoes: false,
  activeRootId: "",
  activeRootHeb: "",
  elohimStyle: "Gods",
  useCuratedOverlay: false,
  payload: null,
  selectedVerseId: null,
  selectedAtomId: null,
  backStack: [],
};

const els = {
  scopeLabel: document.getElementById("scope-label"),
  bookSelect: document.getElementById("book-select"),
  chapterSelect: document.getElementById("chapter-select"),
  prevChapter: document.getElementById("prev-chapter"),
  nextChapter: document.getElementById("next-chapter"),
  footerPrev: document.getElementById("footer-prev"),
  footerNext: document.getElementById("footer-next"),
  footerStatus: document.getElementById("footer-status"),
  backJumpBtn: document.getElementById("back-jump-btn"),
  toggleMarkers: document.getElementById("toggle-markers"),
  toggleMarkersWrap: document.getElementById("toggle-markers-wrap"),
  toggleHebrew: document.getElementById("toggle-hebrew"),
  toggleHebrewWrap: document.getElementById("toggle-hebrew-wrap"),
  toggleRootline: document.getElementById("toggle-rootline"),
  toggleRootlineWrap: document.getElementById("toggle-rootline-wrap"),
  toggleBrackets: document.getElementById("toggle-brackets"),
  toggleHover: document.getElementById("toggle-hover"),
  resetChoicesBtn: document.getElementById("reset-choices-btn"),
  toggleRoots: document.getElementById("toggle-roots"),
  activeRootPill: document.getElementById("active-root-pill"),
  elohimSelect: document.getElementById("elohim-select"),
  toggleOverlay: document.getElementById("toggle-overlay"),
  verses: document.getElementById("verses"),
  termPanel: document.getElementById("term-panel"),
  detailModal: document.getElementById("detail-modal"),
  detailContent: document.getElementById("detail-content"),
  searchModal: document.getElementById("search-modal"),
  searchForm: document.getElementById("search-form"),
  searchInput: document.getElementById("search-input"),
  searchScope: document.getElementById("search-scope"),
  searchResults: document.getElementById("search-results"),
  sourcesModal: document.getElementById("sources-modal"),
  sourcesContent: document.getElementById("sources-content"),
  guideModal: document.getElementById("guide-modal"),
  quickLegend: document.getElementById("quick-legend"),
  entryCover: document.getElementById("entry-cover"),
  goHomeBtn: document.getElementById("go-home"),
  readerMain: document.querySelector("main.reader-layout"),
  modeBar: document.querySelector(".topbar-row.mode-bar"),
};

function apiGetJson(url) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("GET", url, true);
    xhr.onreadystatechange = () => {
      if (xhr.readyState !== 4) return;
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText));
        } catch (err) {
          reject(err);
        }
      } else {
        reject(new Error(`HTTP ${xhr.status} for ${url}`));
      }
    };
    xhr.onerror = () => reject(new Error(`Network error loading ${url}`));
    xhr.send();
  });
}

function isMobileViewport() {
  return window.matchMedia("(max-width: 960px)").matches;
}

function bookMeta(code) {
  return state.books.find((b) => b.code === code) || null;
}

function syncContextualControls() {
  if (els.toggleMarkersWrap) els.toggleMarkersWrap.hidden = !(state.mode === "lineone" || state.mode === "parallel");
  if (els.toggleHebrewWrap) els.toggleHebrewWrap.hidden = state.mode !== "lineone";
  if (els.toggleRootlineWrap) els.toggleRootlineWrap.hidden = state.mode !== "parallel";
}

function syncToolbarUiFromState() {
  syncContextualControls();
  document.querySelectorAll("[data-mode]").forEach((b) => b.classList.toggle("active", b.dataset.mode === state.mode));
  document.querySelectorAll("[data-lens]").forEach((b) => b.classList.toggle("active", b.dataset.lens === state.lens));
  document.querySelectorAll("[data-order]").forEach((b) => b.classList.toggle("active", b.dataset.order === state.order));
  if (els.toggleMarkers) els.toggleMarkers.checked = state.showMarkers;
  if (els.toggleBrackets) els.toggleBrackets.checked = state.showBrackets;
  if (els.toggleHebrew) els.toggleHebrew.checked = state.showHebrew;
  if (els.toggleRootline) els.toggleRootline.checked = state.showParallelRootline;
  if (els.elohimSelect) els.elohimSelect.value = state.elohimStyle;
  updateResetChoicesBtn();
}

function applySyncedReaderState(st, shouldApplyPosition = true) {
  if (!st || typeof st !== "object") return;
  if (st.mode) state.mode = st.mode;
  if (st.lens) state.lens = st.lens;
  if (st.reading_order) state.order = st.reading_order;
  if (st.elohim_style) state.elohimStyle = st.elohim_style;
  if (typeof st.show_markers === "boolean") state.showMarkers = st.show_markers;
  if (typeof st.show_brackets === "boolean") state.showBrackets = st.show_brackets;
  if (typeof st.skip_cover === "boolean" && typeof setSkipCoverPref === "function") {
    setSkipCoverPref(st.skip_cover);
  }
  if (shouldApplyPosition && st.book_code && bookMeta(st.book_code)) {
    state.book = st.book_code;
    state.chapter = Number(st.chapter) || 1;
    const title = bookMeta(state.book)?.title || state.book;
    if (typeof saveReadingPosition === "function") saveReadingPosition(state.book, state.chapter, title);
  }
  syncToolbarUiFromState();
}

function updateUrlHash(verseId = null) {
  if (els.entryCover && !els.entryCover.hidden) return;
  const hash = verseId ? `#${verseId}` : `#${state.book}.${state.chapter}`;
  if (window.location.hash !== hash) history.replaceState(null, "", hash);
}

function parseStartHash() {
  const raw = (window.location.hash || "").replace(/^#/, "").trim();
  if (!raw) return null;
  const parts = raw.split(".");
  if (parts.length >= 2) {
    return { book: parts[0], chapter: Number(parts[1]) || 1, verseId: parts.length >= 3 ? raw : null };
  }
  return null;
}

function renderCoverNow() {
  if (!els.entryCover || typeof renderEntryCover !== "function") return;
  renderEntryCover(
    state.books,
    async (bk, ch, verseId) => {
      hideCover();
      state.book = bk;
      els.bookSelect.value = bk;
      populateChapters();
      await loadChapter(ch, verseId);
    },
    openGuideModal,
    openSourcesModal,
    () => (typeof openAuthModal === "function" ? openAuthModal("login") : null),
    () => (typeof openStudyModal === "function" ? openStudyModal() : null),
  );
}

function showCover() {
  if (!els.entryCover) return;
  renderCoverNow();
  els.entryCover.hidden = false;
  if (els.readerMain) els.readerMain.hidden = true;
  if (els.quickLegend) els.quickLegend.hidden = true;
  if (els.modeBar) els.modeBar.hidden = true;
  els.scopeLabel.textContent = "HEBREW BIBLE · OLD TESTAMENT";
  window.scrollTo({ top: 0, behavior: "instant" });
}

function hideCover() {
  if (els.entryCover) els.entryCover.hidden = true;
  if (els.readerMain) els.readerMain.hidden = false;
  if (els.modeBar) els.modeBar.hidden = false;
  const title = bookMeta(state.book)?.title || state.book;
  els.scopeLabel.textContent = `${title.toUpperCase()} ${state.chapter}`;
  try {
    if (els.quickLegend) els.quickLegend.hidden = window.localStorage.getItem("lineone_legend_hidden_v1") === "1";
  } catch (_) {}
}

async function startReader() {
  const [meta, studyInit] = await Promise.all([
    apiGetJson("/api/metadata"),
    typeof initStudySession === "function"
      ? initStudySession({
          onChanged: () => {
            updateResetChoicesBtn();
            render();
            if (els.entryCover && !els.entryCover.hidden) renderCoverNow();
          },
          onJump: (bk, ch, vid) => jumpToPassage(bk, ch, vid),
          onInspectAtom: (vid, aid) => inspectAtom(vid, aid, false),
          getReaderState: () => state,
          applySyncedState: (st, applyPos) => applySyncedReaderState(st, applyPos),
        })
      : Promise.resolve({ authenticated: false, syncedState: null }),
  ]);

  state.books = meta.books || [];

  els.bookSelect.innerHTML = state.books
    .map((b) => `<option value="${escapeHtml(b.code)}">${escapeHtml(b.title)}</option>`)
    .join("");

  const hashTarget = parseStartHash();
  if (studyInit?.syncedState) {
    applySyncedReaderState(studyInit.syncedState, !hashTarget);
  }

  if (hashTarget && bookMeta(hashTarget.book)) {
    state.book = hashTarget.book;
    state.chapter = hashTarget.chapter;
  } else if (!studyInit?.syncedState?.book_code) {
    state.book = "Gen";
    state.chapter = 1;
  }
  els.bookSelect.value = state.book;
  populateChapters();
  syncToolbarUiFromState();

  const hasExplicitHash = Boolean(hashTarget);
  if (!hasExplicitHash && typeof shouldSkipCover === "function" && !shouldSkipCover()) {
    showCover();
    loadChapter(state.chapter, null, true).catch(() => {});
  } else {
    if (!hasExplicitHash && !studyInit?.syncedState?.book_code && typeof getSavedPosition === "function") {
      const saved = getSavedPosition();
      if (saved && bookMeta(saved.book)) {
        state.book = saved.book;
        state.chapter = saved.chapter;
        els.bookSelect.value = state.book;
        populateChapters();
      }
    }
    hideCover();
    await loadChapter(state.chapter, hashTarget?.verseId || studyInit?.syncedState?.verse_id || null);
  }
}

function populateChapters() {
  const meta = bookMeta(state.book);
  const chapters = meta ? meta.chapters : [1];
  els.chapterSelect.innerHTML = chapters.map((ch) => `<option value="${ch}">Ch. ${ch}</option>`).join("");
  if (!chapters.includes(state.chapter)) state.chapter = chapters[0] || 1;
  els.chapterSelect.value = String(state.chapter);
}

let chapterReqSeq = 0;
async function loadChapter(chapter, focusVerseId = null, silentPrefetch = false) {
  const reqSeq = ++chapterReqSeq;
  state.chapter = Number(chapter) || 1;
  const reqBook = state.book;
  const reqCh = state.chapter;
  els.chapterSelect.value = String(reqCh);
  els.verses.innerHTML = `<article class="verse"><p class="muted">Loading ${escapeHtml(bookMeta(reqBook)?.title || reqBook)} ${reqCh}…</p></article>`;

  try {
    const data = await apiGetJson(`/api/chapters/${encodeURIComponent(reqBook)}/${reqCh}`);
    if (reqSeq !== chapterReqSeq) return;
    state.payload = data;
  } catch (err) {
    els.verses.innerHTML = `<article class="verse"><p class="muted">Failed to load chapter: ${escapeHtml(err.message)}</p></article>`;
    return;
  }

  const title = state.payload.book || state.book;
  const totalCh = bookMeta(state.book)?.chapters?.length || "";
  if (!els.entryCover || els.entryCover.hidden) {
    els.scopeLabel.textContent = `${title.toUpperCase()} ${state.chapter}`;
    if (typeof saveReadingPosition === "function") saveReadingPosition(state.book, state.chapter, title);
    if (!silentPrefetch && typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
  }
  els.footerStatus.textContent = `${title} ${state.chapter}${totalCh ? ` of ${totalCh}` : ""} · WLC + MACULA Westminster Syntax + Tyndale TAHOT + BDB + SDBH (0% LLM)`;

  if (els.toggleOverlay) els.toggleOverlay.hidden = true;

  updateNavButtons();
  render();
  updateUrlHash(focusVerseId);

  if (focusVerseId && (!els.entryCover || els.entryCover.hidden)) {
    const target = document.getElementById(`v-${focusVerseId}`);
    if (target) {
      state.selectedVerseId = focusVerseId;
      target.classList.add("selected-verse");
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  } else if (!silentPrefetch) {
    window.scrollTo({ top: 0, behavior: "auto" });
  }
}

function updateNavButtons() {
  const meta = bookMeta(state.book);
  const chapters = meta ? meta.chapters : [1];
  const idx = chapters.indexOf(state.chapter);
  const hasPrev = idx > 0;
  const hasNext = idx >= 0 && idx < chapters.length - 1;
  els.prevChapter.disabled = !hasPrev;
  els.footerPrev.disabled = !hasPrev;
  els.nextChapter.disabled = !hasNext;
  els.footerNext.disabled = !hasNext;
  els.backJumpBtn.hidden = state.backStack.length === 0;
  if (state.backStack.length) {
    const top = state.backStack[state.backStack.length - 1];
    els.backJumpBtn.textContent = `← Back to ${top.label}`;
  }
}

function stepChapter(delta) {
  const meta = bookMeta(state.book);
  const chapters = meta ? meta.chapters : [1];
  const idx = chapters.indexOf(state.chapter);
  const next = chapters[idx + delta];
  if (next) loadChapter(next);
}

function render() {
  const verses = state.payload?.verses || [];
  if (!verses.length) {
    els.verses.innerHTML = `<article class="verse"><p class="muted">No verses loaded.</p></article>`;
    return;
  }

  els.verses.innerHTML = verses.map((v) => {
    const engNote = v.english_ref ? `<span class="vers-diff-pill">Heb ${v.chapter}:${v.verse} · Eng ${escapeHtml(v.english_ref.replace(/^[A-Za-z]+\./, "").replace(".", ":"))}</span>` : "";
    let bodyHtml = "";

    if (state.mode === "lineone") {
      const hebBlock = state.showHebrew ? renderHebrewRow(v, state) : "";
      if (state.useCuratedOverlay && v.translation_status === "curated-overlay") {
        bodyHtml = `${hebBlock}<div class="reading-prose"><button type="button" class="word-span" data-verse="${escapeHtml(v.id)}" data-atom="${escapeHtml(v.tokens?.[0]?.parts?.[0]?.atom_id || "")}">${escapeHtml(v.amarline || v.readable)}</button></div>`;
      } else {
        bodyHtml = `${hebBlock}<div class="reading-prose order-${state.order}">${renderInlineEnglish(v, state)}</div>`;
      }
    } else if (state.mode === "rootatoms") {
      bodyHtml = renderRootAtoms(v, state);
    } else if (state.mode === "parallel") {
      bodyHtml = `
        <div class="parallel-stack">
          <div class="parallel-row">
            <div class="parallel-label">Masoretic Hebrew (Leningrad Codex)</div>
            ${renderHebrewRow(v, state)}
            <div class="xlit-line">${escapeHtml(v.transliteration || "")}</div>
          </div>
          ${state.showParallelRootline ? `<div class="parallel-row">
            <div class="parallel-label">Rootline (Strict Hebrew Word Order)</div>
            ${renderRootAtoms(v, state)}
          </div>` : ""}
          <div class="parallel-row english-row">
            <div class="parallel-label">Structural English (Westminster Syntax Order)</div>
            <div class="reading-prose order-${state.order}">${renderInlineEnglish(v, state)}</div>
          </div>
        </div>`;
    } else if (state.mode === "hebrew") {
      bodyHtml = `${renderHebrewRow(v, state)}<div class="xlit-line">${escapeHtml(v.transliteration || "")}</div>`;
    } else if (state.mode === "trace") {
      bodyHtml = renderTraceView(v, state);
    }

    const selClass = v.id === state.selectedVerseId ? " selected-verse" : "";
    const hlColor = typeof getVerseHighlightColor === "function" ? getVerseHighlightColor(v.id) : "";
    const hlClass = hlColor ? ` hl-${escapeHtml(hlColor)}` : "";
    const studyToolsHtml = typeof renderVerseStudyTools === "function" ? renderVerseStudyTools(v) : "";
    const marginNotesHtml = typeof renderVerseMarginNotes === "function" ? renderVerseMarginNotes(v) : "";

    return `
      <article class="verse${selClass}${hlClass}" id="v-${escapeHtml(v.id)}">
        <div class="verse-head">
          <div class="verse-head-left">
            <button type="button" class="ref-button" data-inspect-verse="${escapeHtml(v.id)}">${escapeHtml(v.book_title || state.book)} ${v.chapter}:${v.verse}</button>
            ${engNote}
            ${studyToolsHtml}
          </div>
          <div class="verse-badges">${renderBadges(v, state)}</div>
        </div>
        ${bodyHtml}
        ${marginNotesHtml}
        ${renderVariantsBox(v)}
      </article>`;
  }).join("");
}

function wireInspectorTabs(container) {
  const tabs = container.querySelectorAll("[data-study-tab]");
  const panels = container.querySelectorAll("[data-study-panel]");
  tabs.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.studyTab;
      tabs.forEach((b) => b.classList.toggle("active", b === btn));
      panels.forEach((p) => { p.hidden = p.dataset.studyPanel !== target; });
    });
  });
  container.querySelectorAll("[data-jump-book]").forEach((btn) => {
    btn.addEventListener("click", () => {
      jumpToPassage(btn.dataset.jumpBook, Number(btn.dataset.jumpChapter), btn.dataset.jumpVerse);
    });
  });
  container.querySelectorAll("[data-choose-atom]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applySenseSelection(btn.dataset.chooseVerse, btn.dataset.chooseAtom, btn.dataset.chooseLabel);
    });
  });
  container.querySelectorAll("[data-highlight-root]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = btn.dataset.highlightRoot || "";
      const rheb = btn.dataset.highlightHeb || "";
      if (state.activeRootId === rid) {
        setActiveRoot("", "");
      } else {
        setActiveRoot(rid, rheb);
      }
    });
  });
  container.querySelectorAll("[data-add-word-note]").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeDetailModal();
      const vid = btn.dataset.addWordNote || "";
      const aid = btn.dataset.wordNoteAtom || "";
      const lbl = btn.dataset.wordNoteLabel || "";
      if (typeof openVerseNoteComposer === "function") {
        openVerseNoteComposer(vid, aid, lbl);
      }
    });
  });
  container.querySelectorAll("[data-reset-atom]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applySenseSelection(btn.dataset.resetVerse, btn.dataset.resetAtom, "");
    });
  });
}

function updateResetChoicesBtn() {
  if (!els.resetChoicesBtn || typeof countChosenSenses !== "function") return;
  const n = countChosenSenses();
  els.resetChoicesBtn.hidden = n === 0;
  els.resetChoicesBtn.textContent = `Reset (${n})`;
}

function setActiveRoot(rootId, rootHeb) {
  state.activeRootId = rootId || "";
  state.activeRootHeb = rootHeb || "";
  if (els.activeRootPill) {
    if (!state.activeRootId) {
      els.activeRootPill.hidden = true;
    } else {
      const cnt = (state.payload?.verses || []).reduce((acc, v) => {
        const sps = v.trace?.amar_spans || [];
        return acc + sps.filter((s) => s.root_id === state.activeRootId).length;
      }, 0);
      els.activeRootPill.hidden = false;
      els.activeRootPill.textContent = `Root ${state.activeRootHeb || state.activeRootId} (${cnt}) ×`;
    }
  }
  render();
  if (state.selectedVerseId && state.selectedAtomId) {
    const v = (state.payload?.verses || []).find((x) => x.id === state.selectedVerseId);
    const h = v ? findAtomInVerse(v, state.selectedAtomId) : null;
    if (v && h) {
      const html = buildInspectorHtml(v, h.word, h.part, state);
      els.termPanel.innerHTML = html;
      wireInspectorTabs(els.termPanel);
    }
  }
}

function applyLensPreset(lens) {
  state.lens = lens;
  document.querySelectorAll("[data-lens]").forEach((b) => b.classList.toggle("active", b.dataset.lens === lens));
  if (lens === "book") {
    state.showMarkers = false;
    state.showBrackets = false;
    els.toggleMarkers.checked = false;
    els.toggleBrackets.checked = false;
  } else if (lens === "scholarly") {
    state.showMarkers = true;
    state.showBrackets = false;
    els.toggleMarkers.checked = true;
    els.toggleBrackets.checked = false;
  } else if (lens === "pmi") {
    state.showMarkers = false;
    state.showBrackets = false;
    els.toggleMarkers.checked = false;
    els.toggleBrackets.checked = false;
  }
  render();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
}

function applySenseSelection(verseId, atomId, label) {
  if (typeof setChosenSense === "function") setChosenSense(atomId, label);
  updateResetChoicesBtn();
  if (typeof updateStudyHeaderControls === "function") updateStudyHeaderControls();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
  render();
  if (state.selectedVerseId === verseId && state.selectedAtomId === atomId) {
    inspectAtom(verseId, atomId, false);
  }
}

function inspectAtom(verseId, atomId, forceModal = false) {
  const verse = (state.payload?.verses || []).find((v) => v.id === verseId);
  if (!verse) return;
  let hit = atomId ? findAtomInVerse(verse, atomId) : null;
  if (!hit && verse.tokens?.[0]?.parts?.[0]) {
    hit = { word: verse.tokens[0], part: verse.tokens[0].parts[0] };
  }
  if (!hit) return;

  state.selectedVerseId = verseId;
  state.selectedAtomId = hit.part.atom_id;

  const html = buildInspectorHtml(verse, hit.word, hit.part, state);
  els.termPanel.innerHTML = html;
  wireInspectorTabs(els.termPanel);

  if (forceModal || isMobileViewport()) {
    els.detailContent.innerHTML = html;
    wireInspectorTabs(els.detailContent);
    els.detailModal.setAttribute("aria-hidden", "false");
  }
  render();
}

function closeDetailModal() {
  els.detailModal.setAttribute("aria-hidden", "true");
}

async function jumpToPassage(bookCode, chapter, verseId) {
  if (!els.entryCover || els.entryCover.hidden) {
    state.backStack.push({
      book: state.book,
      chapter: state.chapter,
      verseId: state.selectedVerseId,
      label: `${bookMeta(state.book)?.title || state.book} ${state.chapter}`,
    });
  }
  closeDetailModal();
  els.searchModal.setAttribute("aria-hidden", "true");
  hideCover();
  state.book = bookCode;
  els.bookSelect.value = bookCode;
  populateChapters();
  await loadChapter(chapter, verseId);
}

async function runSearch(query = "", tag = "") {
  const scope = els.searchScope.value || "all";
  els.searchResults.innerHTML = `<p class="muted">Searching…</p>`;
  const params = new URLSearchParams({ book: scope, limit: "40" });
  if (query) params.set("q", query);
  if (tag) params.set("tag", tag);
  const data = await apiGetJson(`/api/search?${params.toString()}`);
  const rows = data.results || [];
  if (!rows.length) {
    els.searchResults.innerHTML = `<p class="muted">No matching verses found.</p>`;
    return;
  }
  els.searchResults.innerHTML = `<div class="muted" style="font-size:12px">${rows.length} match(es)</div>` + rows.map((r) => `
    <button type="button" class="occ-card" data-jump-book="${escapeHtml(r.book_code)}" data-jump-chapter="${r.chapter}" data-jump-verse="${escapeHtml(r.id)}">
      <div class="occ-ref">${escapeHtml(r.book_title)} ${r.chapter}:${r.verse}${r.english_ref ? ` (Eng ${escapeHtml(r.english_ref.replace(/^[A-Za-z]+\./, "").replace(".", ":"))})` : ""}</div>
      <div class="occ-text">${escapeHtml(r.det_amar || r.amarline || r.readable || r.rootline)}</div>
    </button>`).join("");
  els.searchResults.querySelectorAll("[data-jump-book]").forEach((btn) => {
    btn.addEventListener("click", () => jumpToPassage(btn.dataset.jumpBook, Number(btn.dataset.jumpChapter), btn.dataset.jumpVerse));
  });
}

async function openSourcesModal() {
  els.sourcesModal.setAttribute("aria-hidden", "false");
  const data = await apiGetJson("/api/provenance");
  const sources = data.manifest?.sources || {};
  const policy = data.lexical_policy || {};
  const notes = data.notes || [];

  const srcCards = Object.values(sources).map((s) => `
    <div class="source-card">
      <strong>${escapeHtml(s.name)}</strong>
      <div class="muted" style="font-size:12px">${escapeHtml(s.license || "")}${s.commit ? ` · commit ${escapeHtml(s.commit.slice(0, 12))}` : ""}${s.sha256 ? ` · sha256 ${escapeHtml(s.sha256.slice(0, 12))}` : ""}</div>
      <div style="margin-top:4px">${escapeHtml(s.role || "")}</div>
    </div>`).join("");

  const polCards = Object.entries(policy).map(([num, pol]) => `
    <div class="source-card">
      <strong>H${escapeHtml(num)} → “${escapeHtml(pol.display)}”</strong> (${escapeHtml(pol.gloss)})
      <div class="muted" style="margin-top:3px">${escapeHtml(pol.reason)}</div>
    </div>`).join("");

  els.sourcesContent.innerHTML = `
    <div class="signal-card explicit">
      <strong>Verified Deterministic Pipeline (${data.manifest?.checked_files || 0} SHA-256 Pinned Source Files)</strong>
      ${notes.map((n) => `<div>• ${escapeHtml(n)}</div>`).join("")}
      <div style="margin-top:8px"><a class="link-btn" href="/methodology/">Methodology &amp; Source Specification</a> · <a class="link-btn" href="/methodology/Line-One-Technical-Exposition.pdf?v=4" target="_blank" rel="noopener">Technical Exposition (PDF)</a></div>
    </div>
    <h3 style="margin:6px 0 0;font-size:14px">Admitted Scholarly Authorities</h3>
    ${srcCards}
    <h3 style="margin:6px 0 0;font-size:14px">Explicit Line One Lexical Policy (Zero Silent Smoothing)</h3>
    ${polCards}
  `;
}

function openGuideModal() {
  if (els.guideModal) els.guideModal.setAttribute("aria-hidden", "false");
}

/* ── Top-level UI event bindings ─────────────────────────────────────────────── */
document.querySelectorAll("[data-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.mode = btn.dataset.mode;
    document.querySelectorAll("[data-mode]").forEach((b) => b.classList.toggle("active", b === btn));
    syncContextualControls();
    render();
    if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
  });
});

document.querySelectorAll("[data-lens]").forEach((btn) => {
  btn.addEventListener("click", () => applyLensPreset(btn.dataset.lens));
});

document.querySelectorAll("[data-order]").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.order = btn.dataset.order;
    document.querySelectorAll("[data-order]").forEach((b) => b.classList.toggle("active", b === btn));
    render();
    if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
  });
});

if (els.toggleRoots) {
  els.toggleRoots.addEventListener("change", () => {
    state.showRootEchoes = els.toggleRoots.checked;
    if (!state.showRootEchoes) setActiveRoot("", "");
  });
}
if (els.activeRootPill) {
  els.activeRootPill.addEventListener("click", () => setActiveRoot("", ""));
}
els.verses.addEventListener("mouseover", (ev) => {
  if (!state.showRootEchoes) return;
  const span = ev.target.closest("[data-root-id]");
  if (span && span.dataset.rootId && span.dataset.rootId !== state.activeRootId) {
    setActiveRoot(span.dataset.rootId, span.dataset.rootHeb || "");
  }
});

els.bookSelect.addEventListener("change", () => {
  hideCover();
  state.book = els.bookSelect.value;
  state.chapter = 1;
  populateChapters();
  loadChapter(1);
});

els.chapterSelect.addEventListener("change", () => { hideCover(); loadChapter(Number(els.chapterSelect.value)); });
els.prevChapter.addEventListener("click", () => stepChapter(-1));
els.nextChapter.addEventListener("click", () => stepChapter(1));
els.footerPrev.addEventListener("click", () => stepChapter(-1));
els.footerNext.addEventListener("click", () => stepChapter(1));

els.backJumpBtn.addEventListener("click", async () => {
  const prev = state.backStack.pop();
  if (!prev) return;
  state.book = prev.book;
  els.bookSelect.value = prev.book;
  populateChapters();
  await loadChapter(prev.chapter, prev.verseId);
});

if (els.toggleMarkers) els.toggleMarkers.addEventListener("change", () => {
  state.showMarkers = els.toggleMarkers.checked;
  render();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
});
if (els.toggleHebrew) els.toggleHebrew.addEventListener("change", () => { state.showHebrew = els.toggleHebrew.checked; render(); });
if (els.toggleRootline) els.toggleRootline.addEventListener("change", () => { state.showParallelRootline = els.toggleRootline.checked; render(); });
if (els.toggleBrackets) els.toggleBrackets.addEventListener("change", () => {
  state.showBrackets = els.toggleBrackets.checked;
  render();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
});
if (els.toggleHover) els.toggleHover.addEventListener("change", () => { state.showHoverChoices = els.toggleHover.checked; render(); });
if (els.resetChoicesBtn) els.resetChoicesBtn.addEventListener("click", () => {
  if (typeof clearAllChosenSenses === "function") clearAllChosenSenses();
  updateResetChoicesBtn();
  if (typeof updateStudyHeaderControls === "function") updateStudyHeaderControls();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
  render();
  if (state.selectedVerseId && state.selectedAtomId) inspectAtom(state.selectedVerseId, state.selectedAtomId, false);
});
if (typeof attachHoverChoices === "function") {
  attachHoverChoices(els.verses, () => state, (vId, aId, lbl) => applySenseSelection(vId, aId, lbl), (vId, aId) => applySenseSelection(vId, aId, ""));
}
if (typeof wireVerseStudyEvents === "function") {
  wireVerseStudyEvents(els.verses);
}
updateResetChoicesBtn();
els.elohimSelect.addEventListener("change", () => {
  state.elohimStyle = els.elohimSelect.value;
  render();
  if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
});
if (els.toggleOverlay) els.toggleOverlay.addEventListener("click", () => {
  state.useCuratedOverlay = !state.useCuratedOverlay;
  els.toggleOverlay.textContent = state.useCuratedOverlay ? "View: Curated" : "View: Deterministic";
  els.toggleOverlay.classList.toggle("active", state.useCuratedOverlay);
  render();
});

els.verses.addEventListener("click", (ev) => {
  if (ev.target.closest(".verse-study-tools, .verse-margin-notes")) return;
  const atomBtn = ev.target.closest("[data-atom]");
  if (atomBtn) {
    inspectAtom(atomBtn.dataset.verse, atomBtn.dataset.atom, false);
    return;
  }
  const refBtn = ev.target.closest("[data-inspect-verse]");
  if (refBtn) {
    inspectAtom(refBtn.dataset.inspectVerse, "", true);
  }
});

document.querySelectorAll("[data-close-detail]").forEach((el) => el.addEventListener("click", closeDetailModal));
document.getElementById("open-search").addEventListener("click", () => {
  els.searchModal.setAttribute("aria-hidden", "false");
  els.searchInput.focus();
});
document.querySelectorAll("[data-close-search]").forEach((el) => el.addEventListener("click", () => els.searchModal.setAttribute("aria-hidden", "true")));
document.getElementById("open-sources").addEventListener("click", openSourcesModal);
document.getElementById("open-guide")?.addEventListener("click", openGuideModal);
document.getElementById("open-study")?.addEventListener("click", () => {
  if (typeof openStudyModal === "function") openStudyModal();
});
document.querySelectorAll("[data-close-study]").forEach((el) => el.addEventListener("click", () => {
  if (typeof closeStudyModal === "function") closeStudyModal();
}));
document.getElementById("open-auth")?.addEventListener("click", () => {
  if (typeof openAuthModal === "function") openAuthModal();
});
document.querySelectorAll("[data-close-auth]").forEach((el) => el.addEventListener("click", () => {
  if (typeof closeAuthModal === "function") closeAuthModal();
}));

if (els.goHomeBtn) els.goHomeBtn.addEventListener("click", () => {
  if (els.entryCover && !els.entryCover.hidden) { hideCover(); } else { showCover(); }
});
document.getElementById("legend-open-guide")?.addEventListener("click", openGuideModal);
document.querySelectorAll("[data-close-guide]").forEach((el) => el.addEventListener("click", () => { if (els.guideModal) els.guideModal.setAttribute("aria-hidden", "true"); }));
try {
  if (els.quickLegend && window.localStorage.getItem("lineone_legend_hidden_v1") === "1") els.quickLegend.hidden = true;
  const dismissBtn = document.getElementById("dismiss-legend");
  if (dismissBtn) dismissBtn.addEventListener("click", () => {
    if (els.quickLegend) els.quickLegend.hidden = true;
    window.localStorage.setItem("lineone_legend_hidden_v1", "1");
  });
} catch (_) {}
document.querySelectorAll("[data-close-sources]").forEach((el) => el.addEventListener("click", () => els.sourcesModal.setAttribute("aria-hidden", "true")));

els.searchForm.addEventListener("submit", (ev) => {
  ev.preventDefault();
  runSearch(els.searchInput.value.trim(), "");
});
document.querySelectorAll("[data-tag-filter]").forEach((btn) => {
  btn.addEventListener("click", () => runSearch("", btn.dataset.tagFilter));
});

document.addEventListener("keydown", (ev) => {
  if (ev.key === "Escape") {
    closeDetailModal();
    els.searchModal.setAttribute("aria-hidden", "true");
    els.sourcesModal.setAttribute("aria-hidden", "true");
    if (els.guideModal) els.guideModal.setAttribute("aria-hidden", "true");
    if (typeof closeStudyModal === "function") closeStudyModal();
    if (typeof closeAuthModal === "function") closeAuthModal();
    if (typeof closeVerseNoteComposer === "function" && studyStore.openComposerVerse) closeVerseNoteComposer();
    return;
  }

  const tag = (ev.target?.tagName || "").toLowerCase();
  if (tag === "input" || tag === "textarea" || tag === "select" || ev.target?.isContentEditable) return;
  if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
  const anyModalOpen = document.querySelector('.detail-modal[aria-hidden="false"]');
  if (anyModalOpen) return;

  if (ev.key === "/") {
    ev.preventDefault();
    els.searchModal.setAttribute("aria-hidden", "false");
    els.searchInput.focus();
  } else if (ev.key === "[" && (!els.entryCover || els.entryCover.hidden)) {
    stepChapter(-1);
  } else if (ev.key === "]" && (!els.entryCover || els.entryCover.hidden)) {
    stepChapter(1);
  } else if (ev.key === "b" && (!els.entryCover || els.entryCover.hidden)) {
    const vid = state.selectedVerseId || state.payload?.verses?.[0]?.id;
    if (vid && typeof toggleBookmark === "function") toggleBookmark(vid);
  } else if (ev.key === "n" && (!els.entryCover || els.entryCover.hidden)) {
    const vid = state.selectedVerseId || state.payload?.verses?.[0]?.id;
    if (vid && typeof openVerseNoteComposer === "function") {
      ev.preventDefault();
      openVerseNoteComposer(vid, "", "");
    }
  }
});

startReader().catch((err) => {
  els.verses.innerHTML = `<article class="verse"><p class="muted">Error loading reader: ${escapeHtml(err.message)}</p></article>`;
});
