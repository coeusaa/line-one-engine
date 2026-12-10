/* Line One Hebrew Bible — Deterministic Neighbor-Ranked Multiple-Choice UI (Hover Peek + Tap Picker) */

const SENSE_STORAGE_NAME = "lineone_sense_lens_v1";

function loadSenseOverrides() {
  try {
    const raw = window.localStorage.getItem(SENSE_STORAGE_NAME);
    return raw ? JSON.parse(raw) : {};
  } catch (_) {
    return {};
  }
}

const senseOverrides = loadSenseOverrides();

function saveSenseOverrides() {
  try {
    window.localStorage.setItem(SENSE_STORAGE_NAME, JSON.stringify(senseOverrides));
  } catch (_) {}
}

function getChosenSense(atomId) {
  return atomId ? (senseOverrides[atomId] || "") : "";
}

function getAllChosenSenses() {
  return { ...senseOverrides };
}

function replaceAllChosenSenses(nextMap) {
  for (const id of Object.keys(senseOverrides)) {
    delete senseOverrides[id];
  }
  if (nextMap && typeof nextMap === "object") {
    for (const [k, v] of Object.entries(nextMap)) {
      if (k && v) senseOverrides[k] = String(v);
    }
  }
  saveSenseOverrides();
}

function setChosenSense(atomId, label) {
  if (!atomId) return;
  if (!label) {
    delete senseOverrides[atomId];
  } else {
    senseOverrides[atomId] = label;
  }
  saveSenseOverrides();
}

function clearAllChosenSenses() {
  for (const id of Object.keys(senseOverrides)) {
    delete senseOverrides[id];
  }
  saveSenseOverrides();
}

function countChosenSenses() {
  return Object.keys(senseOverrides).length;
}

function _normWordStem(w) {
  const s = String(w || "").trim().toLowerCase();
  if (s.endsWith("ies") && s.length > 4) return s.slice(0, -3) + "y";
  if (s.endsWith("ing") && s.length > 5) return s.slice(0, -3);
  if (s.endsWith("ness") && s.length > 5) {
    const base = s.slice(0, -4);
    return base.endsWith("i") ? (base.slice(0, -1) + "y") : base;
  }
  if (s.endsWith("es") && s.length > 4) return s.slice(0, -2);
  if (s.endsWith("s") && s.length > 3 && !s.endsWith("ss")) return s.slice(0, -1);
  return s;
}

function _isSameWordFamily(aRaw, bRaw) {
  const a = String(aRaw || "").trim().toLowerCase();
  const b = String(bRaw || "").trim().toLowerCase();
  if (!a || !b) return true;
  if (a === b || a.includes(b) || b.includes(a)) return true;
  const sa = _normWordStem(a);
  const sb = _normWordStem(b);
  if (sa === sb || sa.includes(sb) || sb.includes(sa)) return true;
  const wa = a.split(/\s+/)[0] || "";
  const wb = b.split(/\s+/)[0] || "";
  if (wa.length >= 5 && wb.length >= 5 && wa.slice(0, 5) === wb.slice(0, 5)) return true;
  return false;
}

function getCloseDualChoice(part, strongNum, st) {
  const choices = part?.sense_choices || [];
  if (choices.length < 2) return null;
  if (String(strongNum || "") === "430") return null;
  if (getChosenSense(part.atom_id)) return null;
  const c0 = choices[0];
  const c1 = choices[1];
  if (!c0 || !c1) return null;

  const dispRaw = String(part.amar_display || part.display || "").trim().replace(/[,.;:!?]+$/, "");

  // Slash-paired display (e.g. spirit/wind): display #1 primary with #2 alt when genuinely close
  if (dispRaw.includes("/")) {
    if (c0.prob <= 68 && c1.prob >= 28 && !_isSameWordFamily(c0.label, c1.label)) {
      return { primary: c0.label, primaryProb: c0.prob, alt: c1.label, altProb: c1.prob };
    }
    return null;
  }

  // Case 1: Displayed default differs from #1 corpus choice (e.g. land vs earth 60% in Gen 1:1)
  if (!_isSameWordFamily(dispRaw, c0.label)) {
    if (c0.prob >= 28) {
      return { primary: dispRaw, primaryProb: c1.prob, alt: c0.label, altProb: c0.prob };
    }
    return null;
  }

  // Case 2: Displayed default matches #1 corpus choice -> show next distinct sense if close call
  if (c0.prob <= 68) {
    for (const alt of choices.slice(1, 3)) {
      if (alt.prob >= 28 && !_isSameWordFamily(dispRaw, alt.label)) {
        return { primary: dispRaw, primaryProb: c0.prob, alt: alt.label, altProb: alt.prob };
      }
    }
  }
  return null;
}

function renderSenseChoicesPanel(verse, part, st) {
  const choices = part.sense_choices || [];
  if (choices.length < 2) return "";

  const atomId = part.atom_id || "";
  const chosen = getChosenSense(atomId);
  const currentDefault = applyElohimDisplay(
    part.amar_display || part.display || "",
    part.strong_num || lemmaNum(part.lemma),
    st.elohimStyle,
  ).replace(/[,.;:!?]+$/, "");

  const rows = choices.map((c, idx) => {
    const isSelected = chosen
      ? chosen.toLowerCase() === c.label.toLowerCase()
      : (currentDefault.toLowerCase() === c.label.toLowerCase() || (idx === 0 && !choices.some((x) => x.label.toLowerCase() === currentDefault.toLowerCase())));
    const nbrHtml = (c.neighbors && c.neighbors.length)
      ? `<div class="choice-nbrs">Paired w/ ${escapeHtml(c.neighbors.join(" · "))}</div>`
      : "";
    return `
      <button type="button" class="choice-row${isSelected ? " active" : ""}" data-choose-verse="${escapeHtml(verse.id)}" data-choose-atom="${escapeHtml(atomId)}" data-choose-label="${escapeHtml(c.label)}">
        <div class="choice-row-top">
          <span class="choice-radio" aria-hidden="true"></span>
          <span class="choice-label">${escapeHtml(c.label)}</span>
          <span class="choice-prob">${c.prob}%</span>
        </div>
        <div class="choice-bar-track"><div class="choice-bar-fill" style="width:${Math.max(4, Math.min(100, c.prob))}%"></div></div>
        <div class="choice-src">${escapeHtml(c.source || "")}${c.pmi > 0 ? ` · PMI +${c.pmi}` : ""}</div>
        ${nbrHtml}
      </button>`;
  }).join("");

  const resetBtn = chosen
    ? `<button type="button" class="choice-reset-btn" data-reset-verse="${escapeHtml(verse.id)}" data-reset-atom="${escapeHtml(atomId)}">Reset to default</button>`
    : "";

  return `
    <div class="choices-box">
      <div class="choices-head">
        <div>
          <strong>Ranked Meanings · Neighbor Co-occurrence</strong>
          <div class="choices-sub">0% LLM · 39-Book Tanakh ±4-word PMI · click any meaning to swap inline</div>
        </div>
        ${resetBtn}
      </div>
      <div class="choices-list">${rows}</div>
    </div>`;
}

function buildHoverPopoverHtml(verse, word, part, st) {
  const choices = (part.sense_choices || []).slice(0, 4);
  if (choices.length < 2) return "";
  const atomId = part.atom_id || "";
  const chosen = getChosenSense(atomId);
  const snum = part.strong_num || lemmaNum(part.lemma);

  const rows = choices.map((c) => {
    const isActive = chosen && chosen.toLowerCase() === c.label.toLowerCase();
    return `
      <button type="button" class="pop-choice${isActive ? " active" : ""}" data-choose-verse="${escapeHtml(verse.id)}" data-choose-atom="${escapeHtml(atomId)}" data-choose-label="${escapeHtml(c.label)}">
        <span class="pop-choice-name">${escapeHtml(c.label)}</span>
        <span class="pop-choice-bar"><span style="width:${Math.max(5, Math.min(100, c.prob))}%"></span></span>
        <span class="pop-choice-pct">${c.prob}%</span>
      </button>`;
  }).join("");

  const resetBtn = chosen
    ? `<button type="button" class="pop-reset" data-reset-verse="${escapeHtml(verse.id)}" data-reset-atom="${escapeHtml(atomId)}">Reset</button>`
    : "";

  return `
    <div class="pop-head">
      <div>
        <span class="pop-heb">${escapeHtml(part.text || word.hebrew || "")}</span>
        <span class="pop-meta">${escapeHtml(part.transliteration || "")}${snum ? ` · H${escapeHtml(snum)}` : ""}</span>
      </div>
      ${resetBtn}
    </div>
    <div class="pop-sub">Pick meaning · 23,213-verse corpus PMI (0% LLM)</div>
    <div class="pop-choices">${rows}</div>`;
}

function attachHoverChoices(versesContainer, getState, onChoose, onReset) {
  const pop = document.getElementById("sense-popover");
  if (!pop || !versesContainer) return;

  const supportsHover = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  let showTimer = null;
  let hideTimer = null;
  let currentAnchor = null;

  function hidePopover() {
    clearTimeout(showTimer);
    clearTimeout(hideTimer);
    pop.setAttribute("aria-hidden", "true");
    currentAnchor = null;
  }

  function positionPopover(anchor) {
    const rect = anchor.getBoundingClientRect();
    const popRect = pop.getBoundingClientRect();
    const margin = 10;
    let top = rect.bottom + 8;
    if (top + popRect.height > window.innerHeight - margin) {
      top = Math.max(margin, rect.top - popRect.height - 8);
    }
    let left = rect.left + (rect.width / 2) - (popRect.width / 2);
    left = Math.max(margin, Math.min(window.innerWidth - popRect.width - margin, left));
    pop.style.top = `${Math.round(top)}px`;
    pop.style.left = `${Math.round(left)}px`;
  }

  function showForAnchor(btn) {
    const st = getState();
    if (!st.showHoverChoices) return;
    const verseId = btn.dataset.verse;
    const atomId = btn.dataset.atom;
    const verse = (st.payload?.verses || []).find((v) => v.id === verseId);
    if (!verse) return;
    const hit = findAtomInVerse(verse, atomId);
    if (!hit || !(hit.part.sense_choices || []).length) return;
    const html = buildHoverPopoverHtml(verse, hit.word, hit.part, st);
    if (!html) return;
    pop.innerHTML = html;
    pop.setAttribute("aria-hidden", "false");
    currentAnchor = btn;
    positionPopover(btn);
  }

  if (supportsHover) {
    versesContainer.addEventListener("mouseover", (ev) => {
      const btn = ev.target.closest(".word-span.has-choices, .literal-token.has-choices");
      if (!btn || btn === currentAnchor) return;
      clearTimeout(hideTimer);
      clearTimeout(showTimer);
      showTimer = setTimeout(() => showForAnchor(btn), 160);
    });

    versesContainer.addEventListener("mouseout", (ev) => {
      const btn = ev.target.closest(".word-span.has-choices, .literal-token.has-choices");
      if (!btn) return;
      clearTimeout(showTimer);
      clearTimeout(hideTimer);
      hideTimer = setTimeout(() => {
        if (!pop.matches(":hover")) hidePopover();
      }, 190);
    });

    pop.addEventListener("mouseenter", () => clearTimeout(hideTimer));
    pop.addEventListener("mouseleave", () => {
      clearTimeout(hideTimer);
      hideTimer = setTimeout(hidePopover, 160);
    });
  }

  pop.addEventListener("click", (ev) => {
    const cBtn = ev.target.closest("[data-choose-atom]");
    if (cBtn) {
      onChoose(cBtn.dataset.chooseVerse, cBtn.dataset.chooseAtom, cBtn.dataset.chooseLabel);
      hidePopover();
      return;
    }
    const rBtn = ev.target.closest("[data-reset-atom]");
    if (rBtn) {
      onReset(rBtn.dataset.resetVerse, rBtn.dataset.resetAtom);
      hidePopover();
    }
  });

  window.addEventListener("scroll", hidePopover, { passive: true });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") hidePopover();
  });
}
