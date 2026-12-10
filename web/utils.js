/* Line One Hebrew Bible — Atom Lookup & Display Helpers */

function applyElohimDisplay(text, strongNum, style) {
  const raw = String(text || "");
  if (String(strongNum || "") !== "430" || style === "Gods") return raw;
  const label = style === "Elohim" ? "Elohim" : "God";
  return raw.replace(/\bGods\b/g, label).replace(/\bgods\b/g, label);
}

function capFirst(text) {
  const s = String(text || "");
  if (!s) return s;
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function findAtomInVerse(verse, atomId) {
  for (const word of verse.tokens || []) {
    for (const part of word.parts || []) {
      if (part.atom_id === atomId) return { word, part };
    }
  }
  return null;
}

function buildAtomIndex(verse) {
  const map = new Map();
  for (const word of verse.tokens || []) {
    for (const part of word.parts || []) {
      if (part.atom_id) map.set(part.atom_id, { word, part });
    }
  }
  return map;
}

function escapeHtml(value) {
  const el = document.createElement("span");
  el.textContent = String(value ?? "");
  return el.innerHTML.replaceAll('"', "&quot;");
}

function lemmaNum(lemma) {
  const digits = String(lemma || "").replace(/[^0-9]+/g, " ").trim().split(" ")[0] || "";
  return digits ? String(Number(digits)) : "";
}
