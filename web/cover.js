/* Line One — Editorial Front Cover, Original Vision, How It Works & 39-Book Table of Contents */

const COVER_SKIP_PREF = "lineone_skip_cover_v1";
const LAST_POS_PREF = "lineone_last_pos_v1";
const CANON_ORDER_PREF = "lineone_canon_order_v1";

const TANAKH_SECTIONS = [
  {
    name: "Torah (Instruction)",
    books: ["Gen", "Exod", "Lev", "Num", "Deut"],
  },
  {
    name: "Nevi’im (Prophets)",
    books: ["Josh", "Judg", "1Sam", "2Sam", "1Kgs", "2Kgs", "Isa", "Jer", "Ezek", "Hos", "Joel", "Amos", "Obad", "Jonah", "Mic", "Nah", "Hab", "Zeph", "Hag", "Zech", "Mal"],
  },
  {
    name: "Ketuvim (Writings)",
    books: ["Ps", "Prov", "Job", "Song", "Ruth", "Lam", "Eccl", "Esth", "Dan", "Ezra", "Neh", "1Chr", "2Chr"],
  },
];

function getCanonOrderPref() {
  try {
    return window.localStorage.getItem(CANON_ORDER_PREF) === "tanakh" ? "tanakh" : "ot";
  } catch (_) {
    return "ot";
  }
}

function setCanonOrderPref(val) {
  try {
    window.localStorage.setItem(CANON_ORDER_PREF, val === "tanakh" ? "tanakh" : "ot");
  } catch (_) {}
}

const CANON_SECTIONS = [
  {
    name: "Torah (Pentateuch)",
    books: ["Gen", "Exod", "Lev", "Num", "Deut"],
  },
  {
    name: "Historical Books",
    books: ["Josh", "Judg", "Ruth", "1Sam", "2Sam", "1Kgs", "2Kgs", "1Chr", "2Chr", "Ezra", "Neh", "Esth"],
  },
  {
    name: "Poetry & Wisdom",
    books: ["Job", "Ps", "Prov", "Eccl", "Song"],
  },
  {
    name: "Prophets",
    books: ["Isa", "Jer", "Lam", "Ezek", "Dan", "Hos", "Joel", "Amos", "Obad", "Jonah", "Mic", "Nah", "Hab", "Zeph", "Hag", "Zech", "Mal"],
  },
];

const FEATURED_PASSAGES = [
  { book: "Gen", chapter: 1, verse: "Gen.1.2", ref: "Genesis 1:1–2", title: "Creation & wind / spirit", desc: "Start at line one: Gods (plural) + singular verb, direct object cues, and wind (52%) vs. spirit (39%)." },
  { book: "Exod", chapter: 3, verse: "Exod.3.14", ref: "Exodus 3:14", title: "The Burning Bush", desc: "“I am who I am” — traced atom by atom through Westminster syntax and Masoretic cantillation." },
  { book: "Ps", chapter: 23, verse: "Ps.23.1", ref: "Psalm 23", title: "Masoretic Poetry Stanzas", desc: "Parallel Hebrew verse lines split automatically by Leningrad Codex cantillation accents." },
  { book: "Dan", chapter: 2, verse: "Dan.2.4", ref: "Daniel 2:4", title: "Biblical Aramaic", desc: "Where Daniel switches from Hebrew into Aramaic—with automatic pre-nominal definite articles." },
];

function getSavedPosition() {
  try {
    const raw = window.localStorage.getItem(LAST_POS_PREF);
    const parsed = raw ? JSON.parse(raw) : null;
    if (parsed && parsed.book && parsed.chapter) return parsed;
  } catch (_) {}
  return null;
}

function saveReadingPosition(book, chapter, title) {
  try {
    window.localStorage.setItem(LAST_POS_PREF, JSON.stringify({ book, chapter, title }));
  } catch (_) {}
}

function shouldSkipCover() {
  try {
    return window.localStorage.getItem(COVER_SKIP_PREF) === "1";
  } catch (_) {
    return false;
  }
}

function setSkipCoverPref(val) {
  try {
    window.localStorage.setItem(COVER_SKIP_PREF, val ? "1" : "0");
  } catch (_) {}
}

function renderEntryCover(books, onOpenPassage, onOpenGuide, onOpenSources, onOpenAuth, onOpenStudy) {
  const coverEl = document.getElementById("entry-cover");
  if (!coverEl) return;

  const byCode = new Map((books || []).map((b) => [b.code, b]));
  const last = getSavedPosition();
  const continueBtn = (last && byCode.has(last.book))
    ? `<button type="button" class="cover-cta primary" data-cover-open-book="${escapeHtml(last.book)}" data-cover-open-ch="${last.chapter}">Continue ${escapeHtml(last.title || byCode.get(last.book).title)} ${last.chapter} →</button>`
    : "";
  const startCls = continueBtn ? "cover-cta secondary" : "cover-cta primary";

  const studyUser = typeof getStudyUser === "function" ? getStudyUser() : null;
  const studyCounts = typeof getStudyCounts === "function" ? getStudyCounts() : { total: 0 };
  const accountStrip = studyUser
    ? `<div class="cover-account-strip signed-in">
         <span>Signed in as <strong>${escapeHtml(studyUser.display_name || studyUser.email)}</strong> · Synced across devices</span>
         <div class="cover-account-btns">
           <button type="button" class="pill-btn small" id="cover-open-study">My Study (${studyCounts.total})</button>
           <button type="button" class="pill-btn small" id="cover-open-auth">Account</button>
         </div>
       </div>`
    : `<div class="cover-account-strip">
         <span>Read freely right away — or create a free account to sync your reading place, bookmarks, highlights &amp; margin notes across devices.</span>
         <div class="cover-account-btns">
           ${studyCounts.total > 0 ? `<button type="button" class="pill-btn small" id="cover-open-study">My Study (${studyCounts.total})</button>` : ""}
           <button type="button" class="pill-btn small" id="cover-open-auth">Sign In / Free Account</button>
         </div>
       </div>`;

  const featuredHtml = FEATURED_PASSAGES.map((p) => `
    <button type="button" class="featured-card" data-cover-open-book="${escapeHtml(p.book)}" data-cover-open-ch="${p.chapter}" data-cover-open-verse="${escapeHtml(p.verse)}">
      <span class="featured-ref">${escapeHtml(p.ref)}</span>
      <strong>${escapeHtml(p.title)}</strong>
      <span class="featured-desc">${escapeHtml(p.desc)}</span>
    </button>`).join("");

  const canonOrder = getCanonOrderPref();
  const activeSections = canonOrder === "tanakh" ? TANAKH_SECTIONS : CANON_SECTIONS;
  const tocHtml = activeSections.map((sec) => {
    const pills = sec.books
      .filter((code) => byCode.has(code))
      .map((code) => {
        const b = byCode.get(code);
        return `<button type="button" class="toc-book-btn" data-cover-open-book="${escapeHtml(code)}" data-cover-open-ch="1">${escapeHtml(b.title)} <span class="toc-ch">${b.chapters.length}</span></button>`;
      }).join("");
    return `
      <div class="toc-group">
        <h4>${escapeHtml(sec.name)}</h4>
        <div class="toc-grid">${pills}</div>
      </div>`;
  }).join("");

  coverEl.innerHTML = `
    <div class="cover-shell">
      <div class="cover-hero">
        <div class="cover-kicker">LINE ONE FAMILY · CANONICAL EDITION · 0% AI TRANSLATION</div>
        <h1 class="cover-title">LINE ONE</h1>
        <p class="cover-subtitle">The Original Hebrew Bible <span>(Old Testament &amp; Tanakh)</span></p>
        <p class="cover-lead">A structural rendering of all 39 books—Genesis through Malachi—built to preserve the grammar, plurality, and lexical tension of the original Hebrew. Compiled 100% deterministically from pinned scholarly manuscripts and lexicons.</p>

        <div class="cover-actions">
          ${continueBtn}
          <button type="button" class="${startCls}" data-cover-open-book="Gen" data-cover-open-ch="1">Start at Genesis 1:1 →</button>
          <button type="button" class="cover-cta ghost" id="cover-open-guide">Vision &amp; How It Works</button>
          <a class="cover-cta ghost" href="/methodology/">Methodology &amp; Sources</a>
        </div>

        <label class="cover-skip-opt">
          <input type="checkbox" id="cover-skip-checkbox" ${shouldSkipCover() ? "checked" : ""}>
          <span>Skip this cover on future visits (click <strong>LINE ONE</strong> anytime to return)</span>
        </label>
        ${accountStrip}
      </div>

      <div class="cover-demo">
        <div class="cover-demo-label">What Rootline shows you at a glance · Genesis 1:2 preview</div>
        <div class="cover-demo-cards" aria-hidden="true">
          <div class="demo-chip">
            <span class="literal-english">and</span>
            <span class="literal-hebrew">וְ</span>
            <span class="literal-meta">#1 · prefix</span>
          </div>
          <div class="demo-chip">
            <span class="literal-english">the</span>
            <span class="literal-hebrew">הָ</span>
            <span class="literal-meta">#2 · article</span>
          </div>
          <div class="demo-chip ambig-chip">
            <span class="literal-english">land</span>
            <span class="literal-alt">or earth · 49%</span>
            <span class="literal-hebrew">אָ֗רֶץ</span>
            <span class="literal-meta">#3 · noun</span>
          </div>
          <div class="demo-chip ambig-chip">
            <span class="literal-english">wind</span>
            <span class="literal-alt">or spirit · 39%</span>
            <span class="literal-hebrew">ר֣וּחַ</span>
            <span class="literal-meta">#13 · noun</span>
          </div>
          <div class="demo-chip marker-chip">
            <span class="literal-english">→</span>
            <span class="literal-hebrew">אֵ֥ת</span>
            <span class="literal-meta">object cue</span>
          </div>
        </div>
        <div class="cover-demo-legend">
          <span><i class="dot amber"></i> Yellow = more than one meaning (hover/tap to choose)</span>
          <span><i class="dot teal"></i> Green = Hebrew grammar cue (<code>→</code> object pointer)</span>
          <span><i class="dot indigo"></i> Blue = same Hebrew word family</span>
        </div>
      </div>

      <section class="cover-vision" aria-label="Why Line One Exists">
        <div class="vision-kicker">WHY LINE ONE EXISTS</div>
        <blockquote class="vision-quote">“Sacred meaning begins with sacred form.”</blockquote>
        <p class="vision-lead">Line One is not a paraphrase, a commentary, or a conventional study Bible. It is a structural rendering of the Hebrew Bible—built to preserve every nuance, plural form, grammatical ambiguity, and syntactic tension as it appears in the original Hebrew.</p>
        <div class="vision-columns">
          <p>Modern translations routinely resolve ambiguity, collapse plural forms, and smooth over grammatical disruption so the English reads effortlessly. Line One does the opposite: rather than resolving ambiguity, it preserves it; rather than smoothing tension, it reveals it—exposing the exact choices the Hebrew places before every translator.</p>
          <p><strong>Reverence begins not with interpretation, but with unflinching attention to the atomic form of the original sacred text.</strong> This is not a call to believe; it is a call to attend—made open not for scholars alone, but for all who are willing to pay attention from line one.</p>
        </div>
      </section>

      <section class="cover-section" aria-label="How Line One Works">
        <div class="section-head-row">
          <h2>How Line One Works · 4 Verifiable Steps (0% AI Translation)</h2>
          <button type="button" class="link-btn" id="cover-how-sources">Inspect SHA-256 Manifest →</button>
        </div>
        <div class="how-grid">
          <div class="how-card">
            <span class="how-step">01 · Pinned Sources</span>
            <strong>946 SHA-256 Scholarly Files</strong>
            <p>Built from the <strong>Leningrad Codex (1008 AD)</strong>—the same Hebrew manuscript behind the ESV, NIV, NASB, and JPS—plus <strong>Westminster Theological Seminary</strong> (syntax), <strong>Tyndale House Cambridge</strong> (glosses &amp; variants), the <strong>United Bible Societies</strong> (word domains), and <strong>Oxford’s Brown-Driver-Briggs</strong>. No LLM ever generates a word.</p>
          </div>
          <div class="how-card">
            <span class="how-step">02 · Zero Silent Loss</span>
            <strong>475,911 Conserved Atoms</strong>
            <p>Every Hebrew &amp; Aramaic word is decomposed into its exact morphemes (prefixes, roots, suffixes) across all 23,213 verses with zero conservation failures—nothing quietly omitted, nothing quietly invented.</p>
          </div>
          <div class="how-card">
            <span class="how-step">03 · Visible Syntax</span>
            <strong>Rootline First, English Auditable</strong>
            <p>Open on <em>Parallel</em> to read Masoretic Hebrew directly above English, or switch to <em>Rootline</em> for strict Hebrew word order (LTR or native RTL) with zero added words. Deterministic Westminster syntax rules, <code>→</code> object cues, and Masoretic cantillation poetry remain inspectable in every view.</p>
          </div>
          <div class="how-card">
            <span class="how-step">04 · Honest Ambiguity</span>
            <strong>23,213-Verse Corpus PMI</strong>
            <p>When a Hebrew word has multiple scholarly meanings, percentages come purely from leave-one-out neighbor co-occurrence across the entire Old Testament. Close calls show both meanings right on the word so you choose with full evidence.</p>
          </div>
        </div>
      </section>

      <section class="cover-section">
        <h2>Notable Passages to Open First</h2>
        <div class="featured-grid">${featuredHtml}</div>
      </section>

      <section class="cover-section">
        <div class="section-head-row">
          <h2>All 39 Books of the Hebrew Bible</h2>
          <div class="view-controls compact" role="group" aria-label="Book order">
            <button type="button" data-canon-order="ot" class="${canonOrder === "ot" ? "active" : ""}">Old Testament Order</button>
            <button type="button" data-canon-order="tanakh" class="${canonOrder === "tanakh" ? "active" : ""}">Tanakh Order</button>
          </div>
        </div>
        <div class="toc-sections">${tocHtml}</div>
      </section>

      <footer class="cover-provenance">
        <div class="cover-stats">39 Books · 929 Chapters · 23,213 Verses · 475,911 Hebrew &amp; Aramaic Atoms · 946 SHA-256 Pinned Files · 0% LLM</div>
        <div class="cover-auths">
          Same 1008 AD Leningrad Codex Hebrew manuscript behind the ESV, NIV, NASB &amp; JPS · Westminster Hebrew Syntax · Tyndale House, Cambridge · United Bible Societies · Oxford Brown-Driver-Briggs.
          <a class="link-btn" href="/methodology/">Methodology &amp; Technical Exposition (PDF)</a> ·
          <button type="button" class="link-btn" id="cover-open-sources">Inspect SHA-256 Manifest</button>
        </div>
      </footer>
    </div>`;

  coverEl.querySelectorAll("[data-cover-open-book]").forEach((btn) => {
    btn.addEventListener("click", () => {
      onOpenPassage(
        btn.dataset.coverOpenBook,
        Number(btn.dataset.coverOpenCh || 1),
        btn.dataset.coverOpenVerse || null,
      );
    });
  });

  const skipBox = document.getElementById("cover-skip-checkbox");
  if (skipBox) {
    skipBox.addEventListener("change", () => {
      setSkipCoverPref(skipBox.checked);
      if (typeof scheduleStudyStateSync === "function") scheduleStudyStateSync();
    });
  }
  const gBtn = document.getElementById("cover-open-guide");
  if (gBtn) gBtn.addEventListener("click", onOpenGuide);
  const sBtn = document.getElementById("cover-open-sources");
  if (sBtn) sBtn.addEventListener("click", onOpenSources);
  const hsBtn = document.getElementById("cover-how-sources");
  if (hsBtn) hsBtn.addEventListener("click", onOpenSources);
  const aBtn = document.getElementById("cover-open-auth");
  if (aBtn && typeof onOpenAuth === "function") aBtn.addEventListener("click", onOpenAuth);
  const stBtn = document.getElementById("cover-open-study");
  if (stBtn && typeof onOpenStudy === "function") stBtn.addEventListener("click", onOpenStudy);
  coverEl.querySelectorAll("[data-canon-order]").forEach((btn) => {
    btn.addEventListener("click", () => {
      setCanonOrderPref(btn.dataset.canonOrder);
      renderEntryCover(books, onOpenPassage, onOpenGuide, onOpenSources, onOpenAuth, onOpenStudy);
    });
  });
}
