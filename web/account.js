/* Line One — My Study Workspace Drawer, Markdown Export & Reader Account Modals */

function buildLocalStudyMarkdown() {
  const lines = [
    "# Line One — Personal Hebrew Bible Study Export",
    "",
    "- **Reader:** Local Device Workspace",
    "- **Source:** https://lineone.ioeval.com/ (0% LLM · Pinned Scholarly Canon)",
    "",
  ];
  const bms = Object.values(studyStore.bookmarks);
  if (bms.length) {
    lines.push("## Bookmarks");
    for (const b of bms) {
      lines.push(`- **${b.verse_id}**: ${b.preview || ""}`);
    }
    lines.push("");
  }
  const hls = Object.values(studyStore.highlights);
  if (hls.length) {
    lines.push("## Highlights");
    for (const h of hls) {
      lines.push(`- **${h.verse_id}** (\`${h.color}\`): ${h.preview || ""}`);
    }
    lines.push("");
  }
  if (studyStore.notes.length) {
    lines.push("## Margin Notes");
    for (const n of studyStore.notes) {
      const anchor = n.atom_id ? ` (atom \`${n.atom_id}\`)` : "";
      lines.push(`### ${n.verse_id}${anchor}`);
      if (n.preview) lines.push(`> ${n.preview}`);
      lines.push("");
      lines.push(n.body);
      lines.push("");
    }
  }
  const choices = typeof getAllChosenSenses === "function" ? getAllChosenSenses() : {};
  const choiceEntries = Object.entries(choices);
  if (choiceEntries.length) {
    lines.push("## Personal Word-Meaning Choices");
    for (const [aid, lbl] of choiceEntries.sort()) {
      lines.push(`- \`${aid}\` → **${lbl}**`);
    }
    lines.push("");
  }
  return `${lines.join("\n").trim()}\n`;
}

function triggerStudyExport() {
  if (studyStore.user) {
    window.location.href = "/api/study/export.md";
    return;
  }
  const md = buildLocalStudyMarkdown();
  const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", "line-one-study-notes.md");
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function renderStudyModal() {
  const body = document.getElementById("study-modal-content");
  if (!body) return;
  const counts = getStudyCounts();
  const tab = studyStore.activeStudyTab || "bookmarks";

  const syncBanner = studyStore.user
    ? `<div class="study-sync-bar synced"><span>Synced to <strong>${escapeHtml(studyStore.user.display_name || studyStore.user.email)}</strong></span><button type="button" class="pill-btn small" id="study-export-btn">Export Markdown (.md)</button></div>`
    : `<div class="study-sync-bar"><span>Saved on this device · <button type="button" class="link-btn" id="study-prompt-auth">Sign in to sync across devices</button></span><button type="button" class="pill-btn small" id="study-export-btn">Export Markdown (.md)</button></div>`;

  let listHtml = "";
  if (tab === "bookmarks") {
    const items = Object.values(studyStore.bookmarks);
    listHtml = items.length
      ? items.map((b) => `
          <div class="study-item-row">
            <button type="button" class="study-item-jump" data-study-jump="${escapeHtml(b.verse_id)}">
              <strong>★ ${escapeHtml(b.verse_id)}</strong>
              <span>${escapeHtml(b.preview || "Open passage")}</span>
            </button>
            <button type="button" class="icon-close-btn" data-study-del-bm="${escapeHtml(b.verse_id)}" title="Remove bookmark">×</button>
          </div>`).join("")
      : `<p class="muted study-empty">No bookmarks yet. Tap <strong>☆</strong> beside any verse to save your place.</p>`;
  } else if (tab === "highlights") {
    const items = Object.values(studyStore.highlights);
    listHtml = items.length
      ? items.map((h) => `
          <div class="study-item-row">
            <button type="button" class="study-item-jump" data-study-jump="${escapeHtml(h.verse_id)}">
              <strong><span class="hl-swatch ${escapeHtml(h.color)}"></span> ${escapeHtml(h.verse_id)}</strong>
              <span>${escapeHtml(h.preview || "Open passage")}</span>
            </button>
            <button type="button" class="icon-close-btn" data-study-del-hl="${escapeHtml(h.verse_id)}" title="Remove highlight">×</button>
          </div>`).join("")
      : `<p class="muted study-empty">No highlights yet. Tap the color dot beside any verse to highlight in Gold, Sage, Sky, or Rose.</p>`;
  } else if (tab === "notes") {
    listHtml = studyStore.notes.length
      ? studyStore.notes.map((n) => `
          <div class="study-item-row note-row">
            <button type="button" class="study-item-jump" data-study-jump="${escapeHtml(n.verse_id)}">
              <strong>${escapeHtml(n.verse_id)}${n.atom_id ? ` · word anchor` : ""}</strong>
              <span class="study-note-excerpt">${escapeHtml(n.body)}</span>
            </button>
            <button type="button" class="icon-close-btn" data-study-del-note="${escapeHtml(String(n.id))}" title="Delete note">×</button>
          </div>`).join("")
      : `<p class="muted study-empty">No margin notes yet. Tap <strong>Note</strong> on any verse—or <strong>+ Margin note on word</strong> in the Inspector.</p>`;
  } else if (tab === "choices") {
    const entries = Object.entries(typeof getAllChosenSenses === "function" ? getAllChosenSenses() : {});
    listHtml = entries.length
      ? entries.map(([aid, lbl]) => {
          const vid = aid.split(".").slice(0, 3).join(".");
          return `
            <div class="study-item-row">
              <button type="button" class="study-item-jump" data-study-jump="${escapeHtml(vid)}">
                <strong>${escapeHtml(vid)} → “${escapeHtml(lbl)}”</strong>
                <span>Atom ${escapeHtml(aid)}</span>
              </button>
              <button type="button" class="icon-close-btn" data-study-del-choice="${escapeHtml(aid)}" title="Reset word choice">×</button>
            </div>`;
        }).join("")
      : `<p class="muted study-empty">No custom word choices yet. Hover or tap any yellow multi-meaning word to pick your preferred meaning inline.</p>`;
  }

  body.innerHTML = `
    ${syncBanner}
    <div class="study-tabs" role="tablist">
      <button type="button" class="${tab === "bookmarks" ? "active" : ""}" data-drawer-tab="bookmarks">Bookmarks (${counts.bookmarks})</button>
      <button type="button" class="${tab === "highlights" ? "active" : ""}" data-drawer-tab="highlights">Highlights (${counts.highlights})</button>
      <button type="button" class="${tab === "notes" ? "active" : ""}" data-drawer-tab="notes">Notes (${counts.notes})</button>
      <button type="button" class="${tab === "choices" ? "active" : ""}" data-drawer-tab="choices">Word Choices (${counts.choices})</button>
    </div>
    <div class="study-items-list">${listHtml}</div>
  `;

  body.querySelectorAll("[data-drawer-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      studyStore.activeStudyTab = btn.dataset.drawerTab;
      renderStudyModal();
    });
  });
  body.querySelectorAll("[data-study-jump]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const vid = btn.dataset.studyJump;
      const p = _parseVerseParts(vid);
      closeStudyModal();
      if (typeof studyStore.hooks.onJump === "function") {
        studyStore.hooks.onJump(p.book_code, p.chapter, vid);
      }
    });
  });
  body.querySelectorAll("[data-study-del-bm]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await toggleBookmark(btn.dataset.studyDelBm);
      renderStudyModal();
    });
  });
  body.querySelectorAll("[data-study-del-hl]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await applyHighlight(btn.dataset.studyDelHl, "clear");
      renderStudyModal();
    });
  });
  body.querySelectorAll("[data-study-del-note]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await removeNote(btn.dataset.studyDelNote);
      renderStudyModal();
    });
  });
  body.querySelectorAll("[data-study-del-choice]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (typeof setChosenSense === "function") setChosenSense(btn.dataset.studyDelChoice, "");
      scheduleStudyStateSync();
      _notifyChange();
      renderStudyModal();
    });
  });
  const expBtn = document.getElementById("study-export-btn");
  if (expBtn) expBtn.addEventListener("click", triggerStudyExport);
  const promptAuth = document.getElementById("study-prompt-auth");
  if (promptAuth) {
    promptAuth.addEventListener("click", () => {
      closeStudyModal();
      openAuthModal("register");
    });
  }
}

function openStudyModal(initialTab = null) {
  if (initialTab) studyStore.activeStudyTab = initialTab;
  renderStudyModal();
  const modal = document.getElementById("study-modal");
  if (modal) modal.setAttribute("aria-hidden", "false");
}

function closeStudyModal() {
  const modal = document.getElementById("study-modal");
  if (modal) modal.setAttribute("aria-hidden", "true");
}

function renderAuthModal(errorMsg = "") {
  const body = document.getElementById("auth-modal-content");
  if (!body) return;

  if (studyStore.user) {
    const counts = getStudyCounts();
    body.innerHTML = `
      <div class="auth-profile-card">
        <div class="auth-profile-name">${escapeHtml(studyStore.user.display_name || "Line One Reader")}</div>
        <div class="muted">${escapeHtml(studyStore.user.email)}</div>
        <div class="auth-profile-stats">
          <span><strong>${counts.bookmarks}</strong> Bookmarks</span>
          <span><strong>${counts.highlights}</strong> Highlights</span>
          <span><strong>${counts.notes}</strong> Margin Notes</span>
          <span><strong>${counts.choices}</strong> Word Choices</span>
        </div>
        <div class="auth-profile-actions">
          <button type="button" class="cover-cta primary" id="auth-goto-study">Open My Study</button>
          <button type="button" class="cover-cta secondary" id="auth-export-md">Export Markdown (.md)</button>
          <button type="button" class="pill-btn" id="auth-signout-btn">Sign Out</button>
        </div>
      </div>`;
    document.getElementById("auth-goto-study")?.addEventListener("click", () => {
      closeAuthModal();
      openStudyModal();
    });
    document.getElementById("auth-export-md")?.addEventListener("click", triggerStudyExport);
    document.getElementById("auth-signout-btn")?.addEventListener("click", async () => {
      await apiJsonRequest("POST", "/api/auth/logout", {}).catch(() => {});
      studyStore.user = null;
      _loadLocalStudy();
      closeAuthModal();
      _notifyChange();
    });
    return;
  }

  const mode = studyStore.authMode || "login";
  const isReg = mode === "register";
  body.innerHTML = `
    <div class="study-tabs" role="tablist">
      <button type="button" class="${!isReg ? "active" : ""}" data-auth-tab="login">Sign In</button>
      <button type="button" class="${isReg ? "active" : ""}" data-auth-tab="register">Create Free Account</button>
    </div>
    <p class="auth-reassure">Save your reading place, bookmarks, 4-color highlights, margin notes, and word-meaning choices across desktop and phone. Any notes already on this device are imported automatically.</p>
    ${errorMsg ? `<div class="auth-error" role="alert">${escapeHtml(errorMsg)}</div>` : ""}
    <form id="auth-form" class="auth-form">
      ${isReg ? `<label><span>Display Name <small class="muted">(optional)</small></span><input type="text" id="auth-name" maxlength="80" placeholder="e.g. Jeffrey"></label>` : ""}
      <label><span>Email</span><input type="email" id="auth-email" required autocomplete="email" placeholder="you@example.com"></label>
      <label><span>Passphrase <small class="muted">${isReg ? "(8+ characters)" : ""}</small></span><input type="password" id="auth-pass" required minlength="8" autocomplete="${isReg ? "new-password" : "current-password"}" placeholder="••••••••"></label>
      <button type="submit" class="cover-cta primary auth-submit-btn">${isReg ? "Create Account & Sync" : "Sign In & Sync"}</button>
    </form>`;

  body.querySelectorAll("[data-auth-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      studyStore.authMode = btn.dataset.authTab;
      renderAuthModal("");
    });
  });

  const form = document.getElementById("auth-form");
  if (form) {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const email = document.getElementById("auth-email")?.value?.trim() || "";
      const passVal = document.getElementById("auth-pass")?.value || "";
      const displayName = document.getElementById("auth-name")?.value?.trim() || "";
      const endpoint = isReg ? "/api/auth/register" : "/api/auth/login";
      const submitBtn = form.querySelector("button[type=submit]");
      if (submitBtn) submitBtn.disabled = true;
      try {
        const res = await apiJsonRequest("POST", endpoint, {
          email,
          password: passVal,
          display_name: displayName,
          local_sync: _collectLocalSyncPayload(),
        });
        studyStore.user = res.user;
        if (res.study) {
          _hydrateSnapshot(res.study);
          if (res.study.state?.sense_choices && typeof replaceAllChosenSenses === "function") {
            replaceAllChosenSenses(res.study.state.sense_choices);
          }
          if (res.study.state && typeof studyStore.hooks.applySyncedState === "function") {
            studyStore.hooks.applySyncedState(res.study.state, false);
          }
        }
        closeAuthModal();
        _notifyChange();
      } catch (err) {
        renderAuthModal(err.message || "Unable to complete sign-in.");
      }
    });
  }
}

function openAuthModal(mode = null) {
  if (mode) studyStore.authMode = mode;
  renderAuthModal("");
  const modal = document.getElementById("auth-modal");
  if (modal) modal.setAttribute("aria-hidden", "false");
  setTimeout(() => document.getElementById("auth-email")?.focus(), 40);
}

function closeAuthModal() {
  const modal = document.getElementById("auth-modal");
  if (modal) modal.setAttribute("aria-hidden", "true");
}
