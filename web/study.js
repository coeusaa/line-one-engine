/* Line One — Local-First + Cloud-Synced Study Store & CRUD */

const LOCAL_BM_KEY = "lineone_study_bookmarks_v1";
const LOCAL_HL_KEY = "lineone_study_highlights_v1";
const LOCAL_NOTES_KEY = "lineone_study_notes_v1";

const HIGHLIGHT_COLORS = [
  { id: "gold", label: "Warm Gold" },
  { id: "sage", label: "Sage" },
  { id: "sky", label: "Sky" },
  { id: "rose", label: "Rose" },
];

const studyStore = {
  user: null,
  ready: false,
  bookmarks: {},
  highlights: {},
  notes: [],
  openPaletteVerse: null,
  openComposerVerse: null,
  openComposerAtom: "",
  openComposerLabel: "",
  editingNoteId: null,
  activeStudyTab: "bookmarks",
  authMode: "login",
  syncTimer: null,
  hooks: {
    onChanged: null,
    onJump: null,
    onInspectAtom: null,
    getReaderState: null,
    applySyncedState: null,
  },
};

function apiJsonRequest(method, url, payload = null) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, url, true);
    xhr.withCredentials = true;
    if (payload !== null) {
      xhr.setRequestHeader("Content-Type", "application/json; charset=utf-8");
    }
    xhr.onreadystatechange = () => {
      if (xhr.readyState !== 4) return;
      let parsed = null;
      try {
        parsed = xhr.responseText ? JSON.parse(xhr.responseText) : {};
      } catch (_) {
        parsed = {};
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(parsed);
      } else {
        reject(new Error(parsed?.error || `HTTP ${xhr.status}`));
      }
    };
    xhr.onerror = () => reject(new Error("Network error reaching Line One."));
    xhr.send(payload !== null ? JSON.stringify(payload) : null);
  });
}

function _parseVerseParts(verseId) {
  const parts = String(verseId || "").split(".");
  return {
    book_code: parts[0] || "Gen",
    chapter: Number(parts[1]) || 1,
    verse: Number(parts[2]) || 1,
  };
}

function _versePreviewText(verseId) {
  const st = studyStore.hooks.getReaderState ? studyStore.hooks.getReaderState() : null;
  const v = (st?.payload?.verses || []).find((x) => x.id === verseId);
  if (!v) return "";
  return v.deterministic_amarline_marked || v.amarline || v.readable || "";
}

function _loadLocalStudy() {
  try {
    const bms = JSON.parse(window.localStorage.getItem(LOCAL_BM_KEY) || "[]");
    studyStore.bookmarks = {};
    for (const b of Array.isArray(bms) ? bms : []) {
      if (b?.verse_id) studyStore.bookmarks[b.verse_id] = b;
    }
  } catch (_) {
    studyStore.bookmarks = {};
  }
  try {
    const hls = JSON.parse(window.localStorage.getItem(LOCAL_HL_KEY) || "[]");
    studyStore.highlights = {};
    for (const h of Array.isArray(hls) ? hls : []) {
      if (h?.verse_id) studyStore.highlights[h.verse_id] = h;
    }
  } catch (_) {
    studyStore.highlights = {};
  }
  try {
    const nts = JSON.parse(window.localStorage.getItem(LOCAL_NOTES_KEY) || "[]");
    studyStore.notes = Array.isArray(nts) ? nts : [];
  } catch (_) {
    studyStore.notes = [];
  }
}

function _saveLocalStudy() {
  if (studyStore.user) return;
  try {
    window.localStorage.setItem(LOCAL_BM_KEY, JSON.stringify(Object.values(studyStore.bookmarks)));
    window.localStorage.setItem(LOCAL_HL_KEY, JSON.stringify(Object.values(studyStore.highlights)));
    window.localStorage.setItem(LOCAL_NOTES_KEY, JSON.stringify(studyStore.notes));
  } catch (_) {}
}

function _hydrateSnapshot(snap) {
  studyStore.bookmarks = {};
  for (const b of snap?.bookmarks || []) {
    if (b?.verse_id) studyStore.bookmarks[b.verse_id] = b;
  }
  studyStore.highlights = {};
  for (const h of snap?.highlights || []) {
    if (h?.verse_id) studyStore.highlights[h.verse_id] = h;
  }
  studyStore.notes = Array.isArray(snap?.notes) ? snap.notes : [];
}

function _collectLocalSyncPayload() {
  const readerState = studyStore.hooks.getReaderState ? studyStore.hooks.getReaderState() : null;
  const choices = typeof getAllChosenSenses === "function" ? getAllChosenSenses() : {};
  return {
    state: readerState
      ? {
          book_code: readerState.book,
          chapter: readerState.chapter,
          verse_id: readerState.selectedVerseId || null,
          mode: readerState.mode,
          lens: readerState.lens,
          reading_order: readerState.order,
          elohim_style: readerState.elohimStyle,
          show_markers: readerState.showMarkers,
          show_brackets: readerState.showBrackets,
          skip_cover: typeof shouldSkipCover === "function" ? shouldSkipCover() : false,
        }
      : null,
    sense_choices: choices,
    bookmarks: Object.values(studyStore.bookmarks).map((b) => ({
      verse_id: b.verse_id,
      label: b.label || "",
    })),
    highlights: Object.values(studyStore.highlights).map((h) => ({
      verse_id: h.verse_id,
      color: h.color || "gold",
    })),
    notes: studyStore.notes.map((n) => ({
      verse_id: n.verse_id,
      atom_id: n.atom_id || "",
      body: n.body || "",
    })),
  };
}

function getStudyUser() {
  return studyStore.user;
}

function getStudyCounts() {
  const bookmarks = Object.keys(studyStore.bookmarks).length;
  const highlights = Object.keys(studyStore.highlights).length;
  const notes = studyStore.notes.length;
  const choices = typeof countChosenSenses === "function" ? countChosenSenses() : 0;
  return { bookmarks, highlights, notes, choices, total: bookmarks + highlights + notes + choices };
}

function getVerseHighlightColor(verseId) {
  return studyStore.highlights[verseId]?.color || "";
}

function isVerseBookmarked(verseId) {
  return Boolean(studyStore.bookmarks[verseId]);
}

function getNotesForVerse(verseId) {
  return studyStore.notes.filter((n) => n.verse_id === verseId);
}

function updateStudyHeaderControls() {
  const studyBtn = document.getElementById("open-study");
  const authBtn = document.getElementById("open-auth");
  const counts = getStudyCounts();
  if (studyBtn) {
    studyBtn.textContent = counts.total > 0 ? `My Study (${counts.total})` : "My Study";
    studyBtn.classList.toggle("has-items", counts.total > 0);
  }
  if (authBtn) {
    if (studyStore.user) {
      const label = (studyStore.user.display_name || studyStore.user.email || "Account").split(" ")[0].slice(0, 16);
      authBtn.textContent = label;
      authBtn.classList.add("signed-in-btn");
      authBtn.title = `Signed in as ${studyStore.user.email}`;
    } else {
      authBtn.textContent = "Sign In";
      authBtn.classList.remove("signed-in-btn");
      authBtn.title = "Sign in or create a free account to sync notes across devices";
    }
  }
}

function _notifyChange() {
  updateStudyHeaderControls();
  if (typeof studyStore.hooks.onChanged === "function") {
    studyStore.hooks.onChanged();
  }
}

function scheduleStudyStateSync() {
  if (!studyStore.user) return;
  clearTimeout(studyStore.syncTimer);
  studyStore.syncTimer = setTimeout(() => {
    const st = studyStore.hooks.getReaderState ? studyStore.hooks.getReaderState() : null;
    if (!st || !studyStore.user) return;
    const payload = {
      book_code: st.book,
      chapter: st.chapter,
      verse_id: st.selectedVerseId || null,
      mode: st.mode,
      lens: st.lens,
      reading_order: st.order,
      elohim_style: st.elohimStyle,
      show_markers: st.showMarkers,
      show_brackets: st.showBrackets,
      skip_cover: typeof shouldSkipCover === "function" ? shouldSkipCover() : false,
      sense_choices: typeof getAllChosenSenses === "function" ? getAllChosenSenses() : {},
    };
    apiJsonRequest("PUT", "/api/study/state", payload).catch(() => {});
  }, 650);
}

async function initStudySession(hooks = {}) {
  studyStore.hooks = { ...studyStore.hooks, ...hooks };
  _loadLocalStudy();
  updateStudyHeaderControls();

  try {
    const me = await apiJsonRequest("GET", "/api/auth/me");
    if (me?.authenticated && me.user) {
      studyStore.user = me.user;
      const snap = await apiJsonRequest("GET", "/api/study/snapshot");
      _hydrateSnapshot(snap);
      if (snap?.state?.sense_choices && typeof replaceAllChosenSenses === "function") {
        replaceAllChosenSenses(snap.state.sense_choices);
      }
      studyStore.ready = true;
      updateStudyHeaderControls();
      return { authenticated: true, user: me.user, syncedState: snap?.state || null };
    }
  } catch (_) {}

  studyStore.ready = true;
  updateStudyHeaderControls();
  return { authenticated: false, user: null, syncedState: null };
}

async function toggleBookmark(verseId) {
  if (!verseId) return;
  const exists = Boolean(studyStore.bookmarks[verseId]);
  if (exists) {
    delete studyStore.bookmarks[verseId];
    _saveLocalStudy();
    _notifyChange();
    if (studyStore.user) {
      apiJsonRequest("DELETE", `/api/study/bookmarks/${encodeURIComponent(verseId)}`).catch(() => {});
    }
  } else {
    const p = _parseVerseParts(verseId);
    studyStore.bookmarks[verseId] = {
      verse_id: verseId,
      book_code: p.book_code,
      chapter: p.chapter,
      label: "",
      preview: _versePreviewText(verseId),
      created_at: new Date().toISOString(),
    };
    _saveLocalStudy();
    _notifyChange();
    if (studyStore.user) {
      try {
        const res = await apiJsonRequest("POST", "/api/study/bookmarks", { verse_id: verseId, label: "" });
        studyStore.bookmarks[verseId] = { ...studyStore.bookmarks[verseId], ...res };
      } catch (_) {}
    }
  }
}

async function applyHighlight(verseId, color) {
  if (!verseId) return;
  studyStore.openPaletteVerse = null;
  if (!color || color === "clear") {
    delete studyStore.highlights[verseId];
    _saveLocalStudy();
    _notifyChange();
    if (studyStore.user) {
      apiJsonRequest("DELETE", `/api/study/highlights/${encodeURIComponent(verseId)}`).catch(() => {});
    }
    return;
  }
  const p = _parseVerseParts(verseId);
  studyStore.highlights[verseId] = {
    verse_id: verseId,
    book_code: p.book_code,
    chapter: p.chapter,
    color,
    preview: _versePreviewText(verseId),
    created_at: new Date().toISOString(),
  };
  _saveLocalStudy();
  _notifyChange();
  if (studyStore.user) {
    try {
      const res = await apiJsonRequest("PUT", "/api/study/highlights", { verse_id: verseId, color });
      studyStore.highlights[verseId] = { ...studyStore.highlights[verseId], ...res };
    } catch (_) {}
  }
}

function openVerseNoteComposer(verseId, atomId = "", atomLabel = "") {
  studyStore.openPaletteVerse = null;
  studyStore.editingNoteId = null;
  studyStore.openComposerVerse = verseId;
  studyStore.openComposerAtom = atomId || "";
  studyStore.openComposerLabel = atomLabel || "";
  _notifyChange();
  setTimeout(() => {
    const ta = document.querySelector(`[data-note-input="${verseId}"]`);
    if (ta) {
      ta.focus();
      ta.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, 30);
}

function closeVerseNoteComposer() {
  studyStore.openComposerVerse = null;
  studyStore.openComposerAtom = "";
  studyStore.openComposerLabel = "";
  studyStore.editingNoteId = null;
  _notifyChange();
}

async function saveNewNote(verseId, body, atomId = "") {
  const clean = String(body || "").trim();
  if (!clean) return;
  const p = _parseVerseParts(verseId);
  const preview = _versePreviewText(verseId);
  studyStore.openComposerVerse = null;
  studyStore.openComposerAtom = "";
  studyStore.openComposerLabel = "";

  if (studyStore.user) {
    const res = await apiJsonRequest("POST", "/api/study/notes", {
      verse_id: verseId,
      atom_id: atomId || "",
      body: clean,
    });
    studyStore.notes.unshift({ ...res, preview });
  } else {
    studyStore.notes.unshift({
      id: `local_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      verse_id: verseId,
      atom_id: atomId || "",
      book_code: p.book_code,
      chapter: p.chapter,
      body: clean,
      preview,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });
    _saveLocalStudy();
  }
  _notifyChange();
}

async function saveEditedNote(noteId, body) {
  const clean = String(body || "").trim();
  if (!clean) return;
  const item = studyStore.notes.find((n) => String(n.id) === String(noteId));
  if (!item) return;
  item.body = clean;
  item.updated_at = new Date().toISOString();
  studyStore.editingNoteId = null;
  _saveLocalStudy();
  _notifyChange();
  if (studyStore.user && !String(noteId).startsWith("local_")) {
    await apiJsonRequest("PUT", `/api/study/notes/${encodeURIComponent(noteId)}`, { body: clean }).catch(() => {});
  }
}

async function removeNote(noteId) {
  studyStore.notes = studyStore.notes.filter((n) => String(n.id) !== String(noteId));
  if (String(studyStore.editingNoteId) === String(noteId)) studyStore.editingNoteId = null;
  _saveLocalStudy();
  _notifyChange();
  if (studyStore.user && !String(noteId).startsWith("local_")) {
    apiJsonRequest("DELETE", `/api/study/notes/${encodeURIComponent(noteId)}`).catch(() => {});
  }
}
