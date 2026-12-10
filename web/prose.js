/* Line One Hebrew Bible — Inline English Prose View */

function renderInlineEnglish(verse, st) {
  const spans = verse.trace?.amar_spans || [];
  const absorbed = verse.trace?.absorbed_atoms || [];
  const atomMap = buildAtomIndex(verse);

  if (!spans.length) {
    const pieces = [];
    let lead = true;
    for (const word of verse.tokens || []) {
      for (const part of word.parts || []) {
        const strong = part.strong_num || lemmaNum(part.lemma);
        let label = applyElohimDisplay(part.amar_display || part.display || word.literal || "", strong, st.elohimStyle);
        if (!label) continue;
        if (label === "→") {
          if (st.showMarkers) {
            const sel = st.selectedAtomId === part.atom_id ? " selected" : "";
            pieces.push(`<button type="button" class="obj-arrow${sel}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(part.atom_id)}" title="Hebrew direct object marker">→</button>`);
          }
          continue;
        }
        if (lead) {
          label = capFirst(label);
          lead = false;
        }
        const sel = st.selectedAtomId === part.atom_id ? " selected" : "";
        pieces.push(`<button type="button" class="word-span${sel}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(part.atom_id)}">${escapeHtml(label)}</button>`);
      }
    }
    return pieces.join(" ");
  }

  const markerBeforeRoot = new Map();
  for (const ab of absorbed) {
    if (ab.display === "→" && typeof ab.root_index === "number") {
      markerBeforeRoot.set(ab.root_index + 1, ab);
    }
  }

  const items = spans;
  const out = [];
  let needCap = true;

  for (const sp of items) {
    const atomIds = sp.atom_ids || [];
    const primaryAtom = atomIds[0] || "";
    const hit = primaryAtom ? atomMap.get(primaryAtom) : null;
    const part = hit?.part || null;
    const strong = sp.strong_num || part?.strong_num || lemmaNum(part?.lemma);

    if (st.showMarkers && sp.root_indices?.length) {
      const markerAtom = markerBeforeRoot.get(sp.root_indices[0]);
      if (markerAtom) {
        const mSel = st.selectedAtomId === markerAtom.atom_id ? " selected" : "";
        out.push(`<button type="button" class="obj-arrow${mSel}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(markerAtom.atom_id)}" title="${escapeHtml(markerAtom.reason || "Hebrew direct object marker")}">→</button>`);
      }
    }

    const userChoice = primaryAtom && typeof getChosenSense === "function" ? getChosenSense(primaryAtom) : "";
    const topPmiLabel = (st.lens === "pmi" && !userChoice && part?.has_choices && part?.sense_choices?.[0]?.label) ? part.sense_choices[0].label : "";
    let text = userChoice || topPmiLabel || applyElohimDisplay(sp.text || "", strong, st.elohimStyle);
    if (!text) continue;

    const isSupplied = sp.status === "supplied";
    if (isSupplied) {
      text = text.replace(/^\[|\]$/g, "");
    } else if (needCap) {
      text = capFirst(text);
      needCap = false;
    }

    const hasChoices = Boolean(!isSupplied && part?.has_choices && (part?.sense_choices || []).length >= 2);
    const classes = ["word-span"];
    if (sp.status === "moved") classes.push("moved");
    if (isSupplied) classes.push("supplied");
    if ((part?.sdbh_senses || []).length > 1) classes.push("ambig");
    if (hasChoices) classes.push("has-choices");
    if (userChoice) classes.push("user-choice");
    else if (topPmiLabel && topPmiLabel.toLowerCase() !== (sp.text || "").toLowerCase()) classes.push("pmi-choice");
    const rootId = sp.root_id || part?.root_id || "";
    const rootHeb = sp.root_hebrew || part?.root_hebrew || "";
    if (rootId && st.activeRootId && st.activeRootId === rootId) classes.push("root-match");
    if (primaryAtom && st.selectedAtomId === primaryAtom) classes.push("selected");

    const titleParts = [];
    if (sp.hebrew) titleParts.push(sp.hebrew);
    if (sp.rule) titleParts.push(sp.rule);
    if (sp.punct_source) titleParts.push(sp.punct_source);
    if (part?.morph_full) titleParts.push(part.morph_full);

    const titleAttr = (hasChoices && st.showHoverChoices) ? "" : ` title="${escapeHtml(titleParts.join(" · "))}"`;
    const rootAttrs = rootId ? ` data-root-id="${escapeHtml(rootId)}" data-root-heb="${escapeHtml(rootHeb)}"` : "";
    const dual = (!isSupplied && !userChoice && st.showMarkers && part && typeof getCloseDualChoice === "function") ? getCloseDualChoice(part, strong, st) : null;
    let displayText = text;
    if (dual && displayText.includes("/")) {
      displayText = needCap ? capFirst(dual.primary) : dual.primary;
    }
    const dualHtml = (dual && displayText.toLowerCase() !== dual.alt.toLowerCase())
      ? `<span class="dual-alt">/${escapeHtml(dual.alt)}</span>`
      : "";
    const punct = sp.punct ? `<span class="cant-punct" title="${escapeHtml(sp.punct_source || "Masoretic cantillation")}">${escapeHtml(sp.punct)}</span>` : "";
    out.push(`<button type="button" class="${classes.join(" ")}" data-verse="${escapeHtml(verse.id)}" data-atom="${escapeHtml(primaryAtom)}"${rootAttrs}${titleAttr}>${escapeHtml(displayText)}${dualHtml}</button>${punct}`);
    if (verse.is_poetic && sp.poetic_break && st.order !== "rtl") {
      out.push(`<span class="poetic-br" aria-hidden="true"></span>`);
    }
  }
  if (verse.is_poetic && st.order !== "rtl") {
    const joined = out.join(" ");
    const stichs = joined.split(`<span class="poetic-br" aria-hidden="true"></span>`).map((seg) => seg.trim()).filter(Boolean);
    if (stichs.length > 1) {
      return `<div class="poetic-stanza">${stichs.map((seg, i) => `<div class="poetic-stich stich-${i % 2}">${seg}</div>`).join("")}</div>`;
    }
  }
  return out.join(" ");
}
