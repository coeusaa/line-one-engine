/* Line One Hebrew Bible — Badges, Variant Callout & Linked Atom Inspector */

function renderBadges(verse, st) {
  const tags = verse.tags || [];
  const out = [];
  if (tags.includes("VARIANT")) out.push(`<span class="badge variant">Manuscript Variant</span>`);
  if (tags.includes("ELO-PL-VERB")) out.push(`<span class="badge elo-pl">Elohim + Plural Verb</span>`);
  else if (tags.includes("ELO-MIXED")) out.push(`<span class="badge">Elohim pl. + sg. verb</span>`);
  if (tags.includes("INF-ABS")) out.push(`<span class="badge sdbh">Inf. Absolute</span>`);
  if (tags.includes("SDBH-AMBIG")) out.push(`<span class="badge sdbh">SDBH Multi-Sense</span>`);
  if (tags.includes("ROOT-ECHO")) out.push(`<span class="badge">Root Echo</span>`);
  if (verse.translation_status === "curated-overlay" && st.useCuratedOverlay) {
    out.push(`<span class="badge curated">Curated Overlay</span>`);
  }
  return out.join("");
}

function renderVariantsBox(verse) {
  const vars = verse.variants || [];
  if (!vars.length) return "";
  const items = vars.map((v) => {
    const detail = v.meaning_variant || v.note || v.spelling_variant || "";
    return `<div class="variant-item"><strong>${escapeHtml(v.code)}</strong> · <span style="font-family:var(--hebrew);font-size:16px">${escapeHtml(v.hebrew || "")}</span> “${escapeHtml(v.translation || "")}” — ${escapeHtml(detail)}</div>`;
  }).join("");
  return `
    <details class="variant-box">
      <summary>Manuscript / Witness Note (${vars.length}) — tap to compare Leningrad MT vs ancient witnesses</summary>
      ${items}
    </details>`;
}

function buildInspectorHtml(verse, word, part, st) {
  const lemId = lemmaNum(part.lemma);
  const lexEntry = st.payload?.lexicon?.[lemId];
  const occurrences = lexEntry?.global_occurrences || [];
  const totalCount = lexEntry?.global_occurrence_count || occurrences.length;

  const userChoice = typeof getChosenSense === "function" ? getChosenSense(part.atom_id) : "";
  const disp = userChoice || applyElohimDisplay(part.display || word.literal, part.strong_num || lemId, st.elohimStyle);
  const choicesHtml = typeof renderSenseChoicesPanel === "function" ? renderSenseChoicesPanel(verse, part, st) : "";
  const signals = part.selection_signals || [];
  const senses = part.senses || part.alternates || [];

  const frameHtml = (part.frame_links && part.frame_links.length)
    ? `<div class="signal-card"><strong>Westminster Verb Frame</strong>${part.frame_links.map((f) => escapeHtml(f.role)).join(" · ")}</div>`
    : "";

  const lxxHtml = part.lxx_greek
    ? `<div class="signal-card"><strong>Septuagint (LXX) Greek Witness</strong>${escapeHtml(part.lxx_greek)} ${part.lxx_strong ? `(G${escapeHtml(part.lxx_strong)})` : ""}</div>`
    : "";

  const evidenceCards = [
    ...signals.map((s) => `<div class="signal-card ${s.weight === "explicit" ? "explicit" : ""}"><strong>${escapeHtml(s.signal)}</strong>${escapeHtml(s.assessment)}</div>`),
    frameHtml,
    !signals.some((s) => s.signal.includes("Septuagint")) ? lxxHtml : "",
  ].filter(Boolean).join("");

  const lexiconCards = [
    part.macula_english ? `<div class="sense-card"><span class="sense-source">MACULA Hebrew (Clear Bible)</span><strong>${escapeHtml(part.macula_english)}</strong>Gloss: ${escapeHtml(part.macula_gloss || "—")}</div>` : "",
    part.tahot_gloss ? `<div class="sense-card"><span class="sense-source">Tyndale House TAHOT</span><strong>${escapeHtml(part.tahot_gloss)}</strong></div>` : "",
    ...senses.map((s) => `<div class="sense-card"><span class="sense-source">${escapeHtml(s.source || "Scholarly Lexicon")}</span><strong>${escapeHtml(s.label)}</strong>${escapeHtml(s.fit || "")}</div>`),
  ].filter(Boolean).join("") || `<p class="muted">No additional alternates recorded for this morpheme.</p>`;

  const occCards = occurrences.slice(0, 24).map((o) => `
    <button type="button" class="occ-card" data-jump-book="${escapeHtml(o.book_code)}" data-jump-chapter="${o.chapter}" data-jump-verse="${escapeHtml(o.verse)}">
      <div class="occ-ref">${escapeHtml(o.book_title || o.book_code)} ${o.chapter}:${o.verse_number} · <span style="font-family:var(--hebrew);font-size:15px">${escapeHtml(o.token_hebrew || o.hebrew)}</span></div>
      <div class="occ-text">${escapeHtml(o.readable || o.verse_context || o.context_window || "")}</div>
    </button>`).join("") || `<p class="muted">No indexed occurrences available.</p>`;

  const verseTraceHtml = renderTraceView(verse, st);
  const rootBtn = part.root_id
    ? `<button type="button" class="root-echo-btn${st.activeRootId === part.root_id ? " active" : ""}" data-highlight-root="${escapeHtml(part.root_id)}" data-highlight-heb="${escapeHtml(part.root_hebrew || "")}">${st.activeRootId === part.root_id ? "Clear" : "Highlight"} root ${escapeHtml(part.root_hebrew || part.root_id)}</button>`
    : "";
  const noteBtn = part.atom_id
    ? `<button type="button" class="word-note-btn" data-add-word-note="${escapeHtml(verse.id)}" data-word-note-atom="${escapeHtml(part.atom_id)}" data-word-note-label="${escapeHtml(disp)} (${escapeHtml(part.text || word.hebrew || "")})">+ Margin note on word</button>`
    : "";

  return `
    <div class="atom-focus">
      <div class="atom-focus-top">
        <div class="atom-focus-eng">${escapeHtml(disp)}</div>
        <div class="atom-focus-heb">${escapeHtml(part.text || word.hebrew)}</div>
      </div>
      <div class="atom-focus-sub">
        ${escapeHtml(verse.id)} · ${escapeHtml(part.transliteration || word.transliteration || "")}
        ${lemId ? ` · Strong H${escapeHtml(lemId)}` : ""}
        ${part.bdb_id ? ` · BDB ${escapeHtml(part.bdb_id)}` : ""}
        ${part.root_hebrew ? ` · Root ${escapeHtml(part.root_hebrew)}` : ""}
      </div>
      <div class="morph-banner">${escapeHtml(part.morph_full || part.morph_hint || part.morph || "")}${part.clause_role_plain ? ` — ${escapeHtml(part.clause_role_plain)}` : ""}</div>
      ${(rootBtn || noteBtn) ? `<div class="root-echo-bar">${rootBtn}${noteBtn}</div>` : ""}
    </div>

    ${choicesHtml}
    <div class="study-tabs" role="tablist">
      <button type="button" class="active" data-study-tab="evidence">Evidence</button>
      <button type="button" data-study-tab="lexicon">Lexicon (${senses.length})</button>
      <button type="button" data-study-tab="usage">Usage (${totalCount})</button>
      <button type="button" data-study-tab="trace">Verse Trace</button>
    </div>

    <div class="study-panel" data-study-panel="evidence">${evidenceCards}</div>
    <div class="study-panel" data-study-panel="lexicon" hidden>${lexiconCards}</div>
    <div class="study-panel" data-study-panel="usage" hidden>${occCards}</div>
    <div class="study-panel" data-study-panel="trace" hidden>${verseTraceHtml}</div>
  `;
}
