/* Line One — Verse Study Toolbar & Margin Notes Event Wiring */

function wireVerseStudyEvents(versesEl) {
  if (!versesEl) return;

  versesEl.addEventListener("click", (ev) => {
    const bmBtn = ev.target.closest("[data-toggle-bm]");
    if (bmBtn) {
      toggleBookmark(bmBtn.dataset.toggleBm);
      return;
    }

    const palBtn = ev.target.closest("[data-toggle-hl-palette]");
    if (palBtn) {
      const vid = palBtn.dataset.toggleHlPalette;
      studyStore.openPaletteVerse = studyStore.openPaletteVerse === vid ? null : vid;
      _notifyChange();
      return;
    }

    const hlBtn = ev.target.closest("[data-set-hl-verse]");
    if (hlBtn) {
      applyHighlight(hlBtn.dataset.setHlVerse, hlBtn.dataset.setHlColor);
      return;
    }

    const noteBtn = ev.target.closest("[data-open-note-composer]");
    if (noteBtn) {
      const vid = noteBtn.dataset.openNoteComposer;
      if (studyStore.openComposerVerse === vid && !studyStore.openComposerAtom) {
        closeVerseNoteComposer();
      } else {
        openVerseNoteComposer(vid, "", "");
      }
      return;
    }

    const cancelComp = ev.target.closest("[data-cancel-note-composer]");
    if (cancelComp) {
      closeVerseNoteComposer();
      return;
    }

    const editStart = ev.target.closest("[data-start-edit-note]");
    if (editStart) {
      studyStore.editingNoteId = editStart.dataset.startEditNote;
      _notifyChange();
      return;
    }

    const editCancel = ev.target.closest("[data-cancel-edit-note]");
    if (editCancel) {
      studyStore.editingNoteId = null;
      _notifyChange();
      return;
    }

    const editSave = ev.target.closest("[data-save-edit-note]");
    if (editSave) {
      const nid = editSave.dataset.saveEditNote;
      const ta = versesEl.querySelector(`[data-edit-note-input="${nid}"]`);
      if (ta) saveEditedNote(nid, ta.value);
      return;
    }

    const delNote = ev.target.closest("[data-delete-note]");
    if (delNote) {
      removeNote(delNote.dataset.deleteNote);
      return;
    }

    const noteAtom = ev.target.closest("[data-inspect-note-atom]");
    if (noteAtom) {
      if (typeof studyStore.hooks.onInspectAtom === "function") {
        studyStore.hooks.onInspectAtom(noteAtom.dataset.inspectNoteVerse, noteAtom.dataset.inspectNoteAtom);
      }
    }
  });

  versesEl.addEventListener("submit", (ev) => {
    const form = ev.target.closest("[data-note-form]");
    if (!form) return;
    ev.preventDefault();
    const vid = form.dataset.noteForm;
    const aid = form.dataset.noteAtom || "";
    const ta = form.querySelector("textarea");
    if (ta && ta.value.trim()) {
      saveNewNote(vid, ta.value, aid);
    }
  });

  versesEl.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter") {
      const form = ev.target.closest("[data-note-form]");
      if (form) {
        ev.preventDefault();
        const vid = form.dataset.noteForm;
        const aid = form.dataset.noteAtom || "";
        const ta = form.querySelector("textarea");
        if (ta && ta.value.trim()) saveNewNote(vid, ta.value, aid);
      }
    }
  });
}
