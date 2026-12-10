/* Line One Hebrew Bible — Rootline, Hebrew RTL/LTR, and Trace Views */

function renderRootAtoms(verse, st) {
  const flat = [];
  let seq = 0;
  for (const word of verse.tokens || []) {
    for (const part of word.parts || []) {
      seq += 1;
      flat.push({ word, part, idx: part.root_index || seq });
    }
  }
  const ordered = flat;
  const chips = ordered.map(({ word, part, idx }) => {
    const strong = part.strong_num || lemmaNum(part.lemma);
    const userChoice = part.atom_id && typeof getChosenSense === "function" ? getChosenSense(part.atom_id) : "";
    const topPmi = (st.lens === "pmi" && !userChoice && part.has_choices && part.sense_choices?.[0]?.label) ? part.sense_choices[0].label : "";
    const dual = (!userChoice && typeof getCloseDualChoice === "function") ? getCloseDualChoice(part, strong, st) : null;
    let disp = userChoice || topPmi || applyElohimDisplay(part.display || part.atom_label || word.literal || "", strong, st.elohimStyle);
    if (!userChoice && !topPmi && dual && disp.includes("/")) {
      disp = dual.primary;
    }

    const hasChoices = Boolean(part.has_choices && (part.sense_choices || []).length >= 2);
    const classes = ["literal-token"];
    if (disp === "→") classes.push("marker-chip");
    if (hasChoices || (part.sdbh_senses || []).length > 1) classes.push("ambig-chip");
    if (hasChoices) classes.push("has-choices");
    if (userChoice) classes.push("user-choice");
    const rootId = part.root_id || "";
    const rootHeb = part.root_hebrew || "";
    if (rootId && st.activeRootId && st.activeRootId === rootId) classes.push("root-match");
    if (st.selectedAtomId === part.atom_id) classes.push("selected");

    const altLine = (dual && st.lens !== "book")
      ? `<span class="literal-alt">or ${escapeHtml(dual.alt)} · ${dual.altProb}%</span>`
      : "";
    const heb = part.text || word.hebrew || "";
    const meta = [
      `#${idx}`,
      part.transliteration || "",
      part.morph_hint || "",
    ].filter(Boolean).join(" · ");
    const rootAttrs = rootId ? ` data-root-id="${escapeHtml(rootId)}" data-root-heb="${escapeHtml(rootHeb)}"` : "";
    return `
      <button type="button" class="${classes.join(" ")}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(part.atom_id)}"${rootAttrs}>
        <span class="literal-english">${escapeHtml(disp)}</span>
        ${altLine}
        <span class="literal-hebrew">${escapeHtml(heb)}</span>
        <span class="literal-meta">${escapeHtml(meta)}</span>
      </button>`;
  }).join("");
  return `<div class="literal-token-line order-${escapeHtml(st.order)}">${chips}</div>`;
}

function renderHebrewRow(verse, st) {
  const words = verse.tokens || [];
  const dirClass = st.order === "ltr" ? "order-ltr" : "order-rtl";
  const btns = words.map((w) => {
    const firstAtom = w.parts?.[0]?.atom_id || "";
    const isSel = (w.parts || []).some((p) => p.atom_id === st.selectedAtomId);
    const sel = isSel ? " selected" : "";
    return `<button type="button" class="hebrew-word-btn${sel}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(firstAtom)}" title="${escapeHtml(w.transliteration || "")}">${escapeHtml(w.hebrew || "")}</button>`;
  }).join("");
  return `<div class="hebrew-line ${dirClass}">${btns}</div>`;
}

function renderTraceView(verse, st) {
  const spans = verse.trace?.amar_spans || [];
  const absorbed = verse.trace?.absorbed_atoms || [];

  if (!spans.length) {
    const units = (verse.tokens || []).flatMap((w) => (w.parts || []).map((p) => `
      <button type="button" class="trace-unit" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(p.atom_id)}">
        <strong>${escapeHtml(p.display || w.literal || "")}</strong>
        <span class="trace-heb">${escapeHtml(p.text || w.hebrew || "")}</span>
        <span class="trace-rule">Hebrew source order</span>
      </button>`));
    return `<div class="trace-grid">${units.join("")}</div>`;
  }

  const cards = spans.map((sp, i) => {
    const strong = sp.strong_num || "";
    const disp = applyElohimDisplay(sp.text || "", strong, st.elohimStyle);
    const atomId = sp.atom_ids?.[0] || "";
    const cls = ["trace-unit"];
    if (sp.status === "moved") cls.push("moved");
    if (sp.status === "supplied") cls.push("supplied");
    const roots = (sp.root_indices || []).map((n) => `R${n}`).join("+") || "supplied";
    const ruleText = sp.rule || (sp.status === "supplied" ? "Construct bridge" : "Direct Hebrew order");
    return `
      <button type="button" class="${cls.join(" ")}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(atomId)}">
        <strong>E${i + 1}: ${escapeHtml(disp)}</strong>
        <span class="trace-heb">${escapeHtml(sp.hebrew || "—")} (${escapeHtml(roots)})</span>
        <span class="trace-rule">${escapeHtml(ruleText)}</span>
      </button>`;
  });

  for (const ab of absorbed) {
    cards.push(`
      <button type="button" class="trace-unit absorbed" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(ab.atom_id || "")}">
        <strong>Absorbed: ${escapeHtml(ab.display || "∅")}</strong>
        <span class="trace-heb">${escapeHtml(ab.hebrew || "")} (R${ab.root_index})</span>
        <span class="trace-rule">${escapeHtml(ab.reason || "Absorbed in syntax")}</span>
      </button>`);
  }
  return `<div class="trace-grid">${cards.join("")}</div>`;
}
