/* Line One — Per-Verse Study Toolbar, 4-Color Highlight Palette & Margin Notes Renderer */

function renderVerseStudyTools(verse) {
  const vid = escapeHtml(verse.id);
  const bm = isVerseBookmarked(verse.id);
  const hlColor = getVerseHighlightColor(verse.id);
  const notes = getNotesForVerse(verse.id);
  const paletteOpen = studyStore.openPaletteVerse === verse.id;

  let paletteHtml = "";
  if (paletteOpen) {
    const dots = HIGHLIGHT_COLORS.map((c) => {
      const act = hlColor === c.id ? " active" : "";
      return '<button type="button" class="hl-dot ' + c.id + act + '" data-set-hl-verse="' + vid + '" data-set-hl-color="' + c.id + '" title="Highlight ' + c.label + '" aria-label="Highlight ' + c.label + '"></button>';
    }).join("");
    const clearBtn = hlColor
      ? '<button type="button" class="hl-clear-btn" data-set-hl-verse="' + vid + '" data-set-hl-color="clear" title="Clear highlight" aria-label="Clear highlight">×</button>'
      : "";
    paletteHtml = '<div class="hl-palette" role="group" aria-label="Choose highlight color">' + dots + clearBtn + "</div>";
  }

  const bmCls = bm ? " active-bm" : "";
  const bmTitle = bm ? "Remove bookmark" : "Bookmark verse";
  const bmGlyph = bm ? "★" : "☆";
  const hlCls = hlColor ? (" has-hl hl-dot-btn-" + escapeHtml(hlColor)) : "";
  const hlSwatch = hlColor ? escapeHtml(hlColor) : "none";
  const noteCls = notes.length ? " has-notes" : "";
  const noteLabel = notes.length ? ("Note (" + notes.length + ")") : "Note";

  return (
    '<div class="verse-study-tools">' +
      '<button type="button" class="study-icon-btn' + bmCls + '" data-toggle-bm="' + vid + '" title="' + bmTitle + '" aria-label="' + bmTitle + '">' + bmGlyph + "</button>" +
      '<div class="hl-wrap">' +
        '<button type="button" class="study-icon-btn hl-trigger' + hlCls + '" data-toggle-hl-palette="' + vid + '" title="Highlight verse" aria-label="Highlight verse"><span class="hl-swatch ' + hlSwatch + '"></span></button>' +
        paletteHtml +
      "</div>" +
      '<button type="button" class="study-icon-btn note-trigger' + noteCls + '" data-open-note-composer="' + vid + '" title="Add margin note" aria-label="Add margin note">' + noteLabel + "</button>" +
    "</div>"
  );
}

function renderVerseMarginNotes(verse) {
  const vid = escapeHtml(verse.id);
  const notes = getNotesForVerse(verse.id);
  const composerOpen = studyStore.openComposerVerse === verse.id;
  if (!notes.length && !composerOpen) return "";

  const noteCards = notes.map((n) => {
    const nid = escapeHtml(String(n.id));
    const isEditing = String(studyStore.editingNoteId) === String(n.id);
    if (isEditing) {
      return (
        '<div class="margin-note-card editing">' +
          '<textarea class="margin-note-textarea" rows="3" data-edit-note-input="' + nid + '">' + escapeHtml(n.body) + "</textarea>" +
          '<div class="margin-note-form-actions">' +
            '<button type="button" class="pill-btn small active" data-save-edit-note="' + nid + '">Save</button>' +
            '<button type="button" class="pill-btn small" data-cancel-edit-note>Cancel</button>' +
          "</div>" +
        "</div>"
      );
    }
    const atomTag = n.atom_id
      ? '<button type="button" class="note-atom-tag" data-inspect-note-verse="' + vid + '" data-inspect-note-atom="' + escapeHtml(n.atom_id) + '" title="Inspect anchored Hebrew word">Word ' + escapeHtml(n.atom_id.split(".").slice(-2).join(".")) + "</button>"
      : "";
    return (
      '<div class="margin-note-card">' +
        '<div class="margin-note-head">' +
          '<span class="margin-note-label">Margin Note</span>' +
          atomTag +
          '<span class="margin-note-spacer"></span>' +
          '<button type="button" class="note-mini-btn" data-start-edit-note="' + nid + '">Edit</button>' +
          '<button type="button" class="note-mini-btn danger" data-delete-note="' + nid + '">Delete</button>' +
        "</div>" +
        '<div class="margin-note-body">' + escapeHtml(n.body) + "</div>" +
      "</div>"
    );
  }).join("");

  let composerHtml = "";
  if (composerOpen) {
    const atomPill = studyStore.openComposerLabel
      ? '<span class="note-atom-pill">Anchored to ' + escapeHtml(studyStore.openComposerLabel) + "</span>"
      : "";
    const syncHint = studyStore.user ? "Syncs automatically" : "Saved locally · Sign in anytime to sync";
    composerHtml = (
      '<form class="margin-note-composer" data-note-form="' + vid + '" data-note-atom="' + escapeHtml(studyStore.openComposerAtom || "") + '">' +
        '<div class="margin-note-composer-head">' +
          "<strong>New margin note · " + vid + "</strong>" +
          atomPill +
        "</div>" +
        '<textarea class="margin-note-textarea" rows="3" data-note-input="' + vid + '" placeholder="Write a personal observation, question, or cross-reference…"></textarea>' +
        '<div class="margin-note-form-actions">' +
          '<span class="muted" style="font-size:11.5px">' + syncHint + "</span>" +
          "<div>" +
            '<button type="button" class="pill-btn small" data-cancel-note-composer>Cancel</button>' +
            '<button type="submit" class="pill-btn small active">Save Note</button>' +
          "</div>" +
        "</div>" +
      "</form>"
    );
  }

  return '<div class="verse-margin-notes">' + noteCards + composerHtml + "</div>";
}
