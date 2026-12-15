/* ============================================================================
   HEIMDALL OMS — Frontend State, High-Density White Bifröst & Citadel Watermark
   Canvas, Auth, KPIs & Routing
   Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
   Tagline: THE GUARDIAN THAT SEES ALL
   ============================================================================ */

(() => {
  "use strict";

  const STATE = {
    catalog: null,
    user: null,
    activeTab: "home",
    activeCrmSubtab: "leads",
    homeSummary: null,
    crmSummary: null,
    gates: [],
    accounts: [],
    leads: [],
    deals: [],
    quotes: [],
    projects: [],
    changeOrders: [],
    qaReleases: [],
    invoices: [],
    governance: [],
    auditTrail: [],
  };

  const TAB_TITLES = {
    home: "Home & Dashboards",
    crm: "CRM & Leads",
    quotes: "RFQs & Quotes",
    projects: "Projects & Execution",
    qa: "Changes, QA & Closure",
    finance: "Invoicing & Finance",
    governance: "Controls & Governance",
    audit: "Write-Only Audit Trail",
    settings: "Settings",
  };

  const EXPORT_FILENAMES = {
    full: "Heimdall_OMS_Export.xlsx",
    home: "Heimdall_Home_Operational_Gates.xlsx",
    crm: "Heimdall_CRM_Leads_Accounts_Deals.xlsx",
    quotes: "Heimdall_RFQs_Quotes.xlsx",
    projects: "Heimdall_Projects_Execution.xlsx",
    qa: "Heimdall_Changes_QA_Releases.xlsx",
    finance: "Heimdall_Invoicing_Finance.xlsx",
    governance: "Heimdall_Controls_Governance.xlsx",
    audit: "Heimdall_WriteOnly_Audit_Trail.xlsx",
    settings: "Heimdall_Settings_Profile.xlsx",
  };

  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, '&')
      .replace(/</g, '<')
      .replace(/>/g, '>')
      .replace(/"/g, '"')
      .replace(/'/g, "'");
  }

  function formatMoney(amount, currency = "USD") {
    const num = Number(amount || 0);
    return `${escapeHtml(currency)} ${num.toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function statusBadge(status) {
    const s = String(status || "");
    const lower = s.toLowerCase();
    let cls = "badge-pending";
    if (
      lower.includes("approved") ||
      lower === "delivered" ||
      lower === "closed" ||
      lower === "paid" ||
      lower === "issued" ||
      lower === "in execution"
    ) {
      cls = "badge-approved";
    } else if (lower.includes("reject")) {
      cls = "badge-rejected";
    }
    return `<span class="badge ${cls}">${escapeHtml(s)}</span>`;
  }

  function tierBadge(tier) {
    const t = String(tier || "WARM").toUpperCase();
    if (t === "HOT") {
      return '<span class="badge badge-hot">HOT — Interested</span>';
    }
    if (t === "COLD") {
      return '<span class="badge badge-cold">COLD — 6-Month Recheck</span>';
    }
    return '<span class="badge badge-warm">WARM — Consultation</span>';
  }

  let feedbackTimer = null;
  function showFeedback(message, type = "success", targetId = "globalFeedback") {
    const el = $(targetId);
    if (!el) return;
    el.textContent = message;
    el.className = `feedback-banner ${type}`;
    el.classList.remove("hidden");
    if (targetId === "globalFeedback") {
      clearTimeout(feedbackTimer);
      feedbackTimer = setTimeout(() => {
        el.classList.add("hidden");
      }, 4500);
    }
  }

  async function apiFetch(url, options = {}) {
    const cfg = {
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    };
    const res = await fetch(url, cfg);
    let data = {};
    const ctype = res.headers.get("Content-Type") || "";
    if (ctype.includes("application/json")) {
      data = await res.json();
    }
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  /* ==========================================================================
     1. HIGH-DENSITY WHITE BIFRÖST & CRAG CITADEL WATERMARK CANVAS (#bgParticles)
        - Watermark-style background opacity so foreground UI remains crisp
        - High-density bright white light bridge (no 7-color rainbow)
        - Periodic fun white-light surge & rising streaks every ~7.5 seconds
     ========================================================================== */

  function initBifrostCanvas() {
    const canvas = $("bgParticles");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced =
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const SURGE_CYCLE_SEC = 7.5; // Fun white-light event every ~7.5s (within 5-10s)

    let width = 0;
    let height = 0;
    let dpr = 1;
    let stars = [];
    let surges = [];
    let streaks = [];
    let rafId = null;

    function seedWatermarkScene() {
      const starCount = Math.min(
        70,
        Math.max(32, Math.floor((width * height) / 26000))
      );
      stars = Array.from({ length: starCount }, () => ({
        x: Math.random() * width,
        y: Math.random() * (height * 0.62),
        r: 0.6 + Math.random() * 1.25,
        phase: Math.random() * Math.PI * 2,
        speed: 0.5 + Math.random() * 0.85,
      }));

      // Dense white light pulses traveling up the bridge toward the citadel
      surges = Array.from({ length: 18 }, (_, i) => ({
        phase: i / 18,
        lane: (Math.random() - 0.5) * 0.72,
        speed: 0.0014 + Math.random() * 0.0011,
        size: 1.4 + Math.random() * 2.2,
      }));

      // Fun shooting white light streaks triggered during the 7.5s surge cycle
      streaks = Array.from({ length: 14 }, () => ({
        xRatio: 0.15 + Math.random() * 0.75,
        yRatio: 0.06 + Math.random() * 0.34,
        len: 42 + Math.random() * 68,
        angle: Math.PI * 0.24 + (Math.random() - 0.5) * 0.14,
        delay: Math.random() * 0.45,
      }));
    }

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      seedWatermarkScene();
    }

    function getSurgeIntensity(timeSec) {
      if (prefersReduced) return 0.15;
      const cyclePos = (timeSec % SURGE_CYCLE_SEC) / SURGE_CYCLE_SEC;
      // Active fun white-light surge window between 0.0 and 0.26 of each 7.5s cycle
      if (cyclePos < 0.26) {
        const u = cyclePos / 0.26;
        return Math.sin(u * Math.PI);
      }
      return 0;
    }

    // Winding path spine from lower-left/center foreground up into the high crag citadel
    function bridgePoint(t, cx, topY, botY, spanW) {
      const p = 1 - t; // p = 0 at top citadel, p = 1 at bottom foreground
      const curveOffset =
        Math.sin(p * Math.PI * 1.15) * (spanW * 0.14) -
        (1 - p) * (spanW * 0.08);
      const x = cx + curveOffset;
      const y = topY + Math.pow(p, 1.35) * (botY - topY);
      const halfWidth = 14 + Math.pow(p, 1.45) * (spanW * 0.34);
      return { x, y, halfWidth, p };
    }

    function drawCragCitadelWatermark(cx, topY, scale, surgeBoost, timeSec) {
      ctx.save();
      ctx.translate(cx, topY);
      ctx.scale(scale, scale);

      const glowAlpha = 0.14 + surgeBoost * 0.22;

      // Soft high-density white aura behind the crag citadel
      const crownGlow = ctx.createRadialGradient(0, -35, 8, 0, -35, 195);
      crownGlow.addColorStop(0, `rgba(255, 255, 255, ${glowAlpha * 1.35})`);
      crownGlow.addColorStop(0.5, `rgba(235, 244, 255, ${glowAlpha * 0.55})`);
      crownGlow.addColorStop(1, "rgba(255, 255, 255, 0)");
      ctx.fillStyle = crownGlow;
      ctx.beginPath();
      ctx.arc(0, -35, 195, 0, Math.PI * 2);
      ctx.fill();

      // Jagged craggy mountain ridge & Asgard citadel spires (watermark silhouette)
      ctx.fillStyle = "rgba(241, 245, 249, 0.075)";
      ctx.strokeStyle = `rgba(255, 255, 255, ${0.14 + surgeBoost * 0.14})`;
      ctx.lineWidth = 1.2;

      ctx.beginPath();
      ctx.moveTo(-280, 75);
      ctx.lineTo(-210, 26);
      ctx.lineTo(-175, 42);
      ctx.lineTo(-132, -8);
      ctx.lineTo(-104, 18);
      ctx.lineTo(-78, -42);
      ctx.lineTo(-58, -14);
      ctx.lineTo(-42, -68);
      ctx.lineTo(-26, -34);
      ctx.lineTo(-12, -86);
      ctx.lineTo(0, -56);
      ctx.lineTo(14, -92);
      ctx.lineTo(28, -44);
      ctx.lineTo(46, -72);
      ctx.lineTo(64, -22);
      ctx.lineTo(88, -48);
      ctx.lineTo(116, 6);
      ctx.lineTo(156, -18);
      ctx.lineTo(205, 28);
      ctx.lineTo(285, 75);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Subtle vertical light column rising from the citadel gate
      const beamAlpha = 0.08 + surgeBoost * 0.24 + Math.sin(timeSec * 2.2) * 0.02;
      const beamGrad = ctx.createLinearGradient(0, 8, 0, -135);
      beamGrad.addColorStop(0, `rgba(255, 255, 255, ${beamAlpha * 1.4})`);
      beamGrad.addColorStop(0.65, `rgba(255, 255, 255, ${beamAlpha * 0.5})`);
      beamGrad.addColorStop(1, "rgba(255, 255, 255, 0)");
      ctx.fillStyle = beamGrad;
      ctx.fillRect(-10 - surgeBoost * 8, -135, 20 + surgeBoost * 16, 143);

      ctx.restore();
    }

    function drawHighDensityWhiteBifrost(cx, topY, botY, spanW, surgeBoost, timeSec) {
      const steps = 44;
      const leftPts = [];
      const rightPts = [];
      const centerPts = [];

      for (let i = 0; i <= steps; i++) {
        const t = i / steps;
        const pt = bridgePoint(t, cx, topY, botY, spanW);
        const ripple =
          prefersReduced
            ? 0
            : Math.sin(t * 14 - timeSec * (2.4 + surgeBoost * 5.0)) *
              (1.5 + surgeBoost * 4.5);
        centerPts.push({ x: pt.x + ripple * 0.35, y: pt.y, w: pt.halfWidth });
        leftPts.push({ x: pt.x - pt.halfWidth, y: pt.y });
        rightPts.push({ x: pt.x + pt.halfWidth, y: pt.y });
      }

      // 1. Wide diffused high-density white glow around the bridge
      const outerAlpha = 0.09 + surgeBoost * 0.14;
      ctx.fillStyle = `rgba(255, 255, 255, ${outerAlpha})`;
      ctx.beginPath();
      leftPts.forEach((p, idx) => {
        const spread = p.x - (16 + surgeBoost * 18);
        if (idx === 0) ctx.moveTo(spread, p.y);
        else ctx.lineTo(spread, p.y);
      });
      for (let i = rightPts.length - 1; i >= 0; i--) {
        const p = rightPts[i];
        ctx.lineTo(p.x + (16 + surgeBoost * 18), p.y);
      }
      ctx.closePath();
      ctx.fill();

      // 2. Main high-density white light bridge body
      const bodyAlpha = 0.14 + surgeBoost * 0.22;
      ctx.fillStyle = `rgba(255, 255, 255, ${bodyAlpha})`;
      ctx.beginPath();
      leftPts.forEach((p, idx) => {
        if (idx === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      });
      for (let i = rightPts.length - 1; i >= 0; i--) {
        ctx.lineTo(rightPts[i].x, rightPts[i].y);
      }
      ctx.closePath();
      ctx.fill();

      // 3. Intense white core channel running along the center of Bifröst
      const coreAlpha = 0.22 + surgeBoost * 0.36;
      ctx.strokeStyle = `rgba(255, 255, 255, ${coreAlpha})`;
      ctx.lineWidth = 4 + surgeBoost * 8;
      ctx.lineCap = "round";
      ctx.beginPath();
      centerPts.forEach((p, idx) => {
        if (idx === 0) ctx.moveTo(p.x, p.y);
        else ctx.lineTo(p.x, p.y);
      });
      ctx.stroke();

      // 4. Crisp outer white edge rails
      ctx.strokeStyle = `rgba(255, 255, 255, ${0.15 + surgeBoost * 0.22})`;
      ctx.lineWidth = 1.25;
      [leftPts, rightPts].forEach((pts) => {
        ctx.beginPath();
        pts.forEach((p, idx) => {
          if (idx === 0) ctx.moveTo(p.x, p.y);
          else ctx.lineTo(p.x, p.y);
        });
        ctx.stroke();
      });

      // 5. High-density white light surges & rising luminous sparks along the bridge
      surges.forEach((s) => {
        if (!prefersReduced) {
          const speedBoost = 1 + surgeBoost * 2.2;
          s.phase += s.speed * speedBoost;
          if (s.phase > 1) {
            s.phase = 0;
            s.lane = (Math.random() - 0.5) * 0.72;
          }
        }
        const pt = bridgePoint(s.phase, cx, topY, botY, spanW);
        const sx = pt.x + s.lane * pt.halfWidth;
        const sy = pt.y;
        const fade = Math.sin(s.phase * Math.PI);
        const alpha = fade * (0.22 + surgeBoost * 0.45);
        const r = s.size * (0.7 + (1 - pt.p) * 0.9 + surgeBoost * 0.5);

        ctx.fillStyle = `rgba(255, 255, 255, ${alpha})`;
        ctx.beginPath();
        ctx.arc(sx, sy, r, 0, Math.PI * 2);
        ctx.fill();
      });

      // 6. Fun periodic shooting white light streaks every ~7.5s
      if (surgeBoost > 0.04 && !prefersReduced) {
        streaks.forEach((st) => {
          const localU = Math.max(0, Math.min(1, (surgeBoost - st.delay * 0.4) * 1.4));
          if (localU <= 0) return;
          const startX = width * st.xRatio + localU * 55;
          const startY = height * st.yRatio + localU * 55;
          const endX = startX - Math.cos(st.angle) * st.len;
          const endY = startY - Math.sin(st.angle) * st.len;

          const grad = ctx.createLinearGradient(startX, startY, endX, endY);
          grad.addColorStop(
            0,
            `rgba(255, 255, 255, ${localU * surgeBoost * 0.45})`
          );
          grad.addColorStop(1, "rgba(255, 255, 255, 0)");

          ctx.strokeStyle = grad;
          ctx.lineWidth = 1.6;
          ctx.beginPath();
          ctx.moveTo(startX, startY);
          ctx.lineTo(endX, endY);
          ctx.stroke();
        });
      }
    }

    function renderFrame(nowMs) {
      const timeSec = nowMs * 0.001;
      const surgeBoost = getSurgeIntensity(timeSec);

      ctx.clearRect(0, 0, width, height);

      // Subtle starfield watermark in upper sky
      stars.forEach((st) => {
        const twinkle = prefersReduced
          ? 0.16
          : 0.08 + 0.14 * (0.5 + 0.5 * Math.sin(timeSec * st.speed + st.phase));
        ctx.fillStyle = `rgba(255, 255, 255, ${twinkle})`;
        ctx.beginPath();
        ctx.arc(st.x, st.y, st.r, 0, Math.PI * 2);
        ctx.fill();
      });

      const citadelX = width * 0.64;
      const citadelTopY = Math.max(138, height * 0.24);
      const bridgeBottomY = height + 24;
      const bridgeSpanW = Math.max(width * 0.68, 460);
      const sceneScale = Math.min(1.15, Math.max(0.75, width / 1280));

      drawHighDensityWhiteBifrost(
        citadelX,
        citadelTopY,
        bridgeBottomY,
        bridgeSpanW,
        surgeBoost,
        timeSec
      );
      drawCragCitadelWatermark(
        citadelX,
        citadelTopY,
        sceneScale,
        surgeBoost,
        timeSec
      );

      if (!prefersReduced) {
        rafId = window.requestAnimationFrame(renderFrame);
      }
    }

    resize();
    window.addEventListener("resize", resize);
    rafId = window.requestAnimationFrame(renderFrame);

    window.addEventListener("beforeunload", () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    });
  }

  /* ==========================================================================
     2. PASSWORD VISIBILITY TOGGLE HELPER (SHOW / HIDE PASSWORD BUTTONS)
     ========================================================================== */

  function bindPasswordToggle(buttonId, inputId) {
    const btn = $(buttonId);
    const input = $(inputId);
    if (!btn || !input) return;

    btn.addEventListener("click", () => {
      const currentlyHidden = input.type === "password";
      input.type = currentlyHidden ? "text" : "password";
      btn.setAttribute("aria-pressed", String(currentlyHidden));
      btn.setAttribute(
        "aria-label",
        currentlyHidden ? "Hide password" : "Show password"
      );
      const useEl = btn.querySelector("use");
      if (useEl) {
        useEl.setAttribute("href", currentlyHidden ? "#icon-eye-off" : "#icon-eye");
      }
    });
  }

  /* ==========================================================================
     3. THEME APPLICATION & SETTINGS PERSISTENCE
     ========================================================================== */

  function applyThemeClass(themeKey) {
    const validThemes = (STATE.catalog?.themes || []).map((t) => t.id);
    const chosen = validThemes.includes(themeKey) ? themeKey : "theme-obsidian";
    document.body.className = chosen;
    if (STATE.user) {
      STATE.user.theme_key = chosen;
    }
    renderThemePicker();
  }

  function renderThemePicker() {
    const grid = $("themePickerGrid");
    if (!grid) return;
    const themes = STATE.catalog?.themes || [];
    const activeTheme = STATE.user?.theme_key || "theme-obsidian";

    grid.innerHTML = themes
      .map((t) => {
        const isActive = t.id === activeTheme;
        return `
          <button
            type="button"
            class="theme-card ${isActive ? "active" : ""}"
            data-theme-key="${escapeHtml(t.id)}"
          >
            <div class="theme-swatches">
              <span class="theme-swatch" style="background:${escapeHtml(t.bg_base)}"></span>
              <span class="theme-swatch" style="background:${escapeHtml(t.surface_bg)}"></span>
              <span class="theme-swatch" style="background:${escapeHtml(t.accent)}"></span>
            </div>
            <span class="theme-name">${escapeHtml(t.name)}</span>
            <span class="theme-id-label">${isActive ? "Active Theme" : "Select Theme"}</span>
          </button>
        `;
      })
      .join("");
  }

  /* ==========================================================================
     4. SIDEBAR COLLAPSE (292px <-> 0px ZERO SLIVER) & TAB / SUBTAB ROUTING
     ========================================================================== */

  function toggleSidebar(forceClosed = null) {
    const shell = $("portalShell");
    if (!shell) return;
    if (typeof forceClosed === "boolean") {
      shell.classList.toggle("sidebar-closed", forceClosed);
    } else {
      shell.classList.toggle("sidebar-closed");
    }
  }

  function switchPrimaryTab(tabKey) {
    if (!TAB_TITLES[tabKey]) return;
    STATE.activeTab = tabKey;

    document.querySelectorAll(".nav-item[data-tab]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabKey);
    });

    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabKey}`);
    });

    const titleEl = $("pageTitle");
    if (titleEl) {
      titleEl.textContent = TAB_TITLES[tabKey];
    }
  }

  function switchCrmSubtab(subtabKey) {
    const valid = ["leads", "account", "deals", "reports"];
    if (!valid.includes(subtabKey)) return;
    STATE.activeCrmSubtab = subtabKey;

    document.querySelectorAll(".subtab-btn[data-subtab]").forEach((btn) => {
      const active = btn.dataset.subtab === subtabKey;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });

    document.querySelectorAll(".subtab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `crm-subtab-${subtabKey}`);
    });
  }

  /* ==========================================================================
     5. SELECT DROPDOWN POPULATION (FOREIGN-KEY LINKED)
     ========================================================================== */

  function populateSelectOptions() {
    const accOptions = STATE.accounts
      .map(
        (a) =>
          `<option value="${a.account_id}">#${a.account_id} — ${escapeHtml(
            a.company_name
          )} (${escapeHtml(a.tier)})</option>`
      )
      .join("");

    const accOptionalOptions = `<option value="">None</option>${accOptions}`;

    ["gateAccountSelect", "leadAccountSelect", "dealAccountSelect"].forEach((id) => {
      if ($(id)) $(id).innerHTML = accOptions;
    });
    if ($("govAccountSelect")) $("govAccountSelect").innerHTML = accOptionalOptions;

    if ($("leadStageSelect") && STATE.catalog?.lead_stages) {
      $("leadStageSelect").innerHTML = STATE.catalog.lead_stages
        .map((st) => `<option value="${escapeHtml(st)}">${escapeHtml(st)}</option>`)
        .join("");
    }

    if ($("dealStageSelect") && STATE.catalog?.deal_stages) {
      $("dealStageSelect").innerHTML = STATE.catalog.deal_stages
        .map(
          (st) =>
            `<option value="${escapeHtml(st.stage)}">${escapeHtml(st.stage)} (${
              st.probability
            }%)</option>`
        )
        .join("");
    }

    if ($("gateStageSelect") && STATE.catalog?.operational_gate_stages) {
      $("gateStageSelect").innerHTML = STATE.catalog.operational_gate_stages
        .map((st) => `<option value="${escapeHtml(st)}">${escapeHtml(st)}</option>`)
        .join("");
    }

    if ($("dealLeadSelect")) {
      $("dealLeadSelect").innerHTML =
        `<option value="">None (Direct Deal)</option>` +
        STATE.leads
          .map(
            (l) =>
              `<option value="${l.lead_id}">#${l.lead_id} — ${escapeHtml(
                l.lead_title
              )} (${escapeHtml(l.company_name)})</option>`
          )
          .join("");
    }

    const dealOptions = STATE.deals
      .map(
        (d) =>
          `<option value="${d.deal_id}">#${d.deal_id} — ${escapeHtml(
            d.deal_name
          )} (${escapeHtml(d.company_name)})</option>`
      )
      .join("");
    if ($("quoteDealSelect")) $("quoteDealSelect").innerHTML = dealOptions;
    if ($("gateDealSelect")) {
      $("gateDealSelect").innerHTML = `<option value="">None</option>${dealOptions}`;
    }

    const quoteOptions = STATE.quotes
      .map(
        (q) =>
          `<option value="${q.quote_id}">#${q.quote_id} ${escapeHtml(
            q.quote_code
          )} v${q.version_no} — ${escapeHtml(q.company_name)} (${formatMoney(
            q.amount,
            q.currency
          )})</option>`
      )
      .join("");
    if ($("projectQuoteSelect")) $("projectQuoteSelect").innerHTML = quoteOptions;
    if ($("gateQuoteSelect")) {
      $("gateQuoteSelect").innerHTML = `<option value="">None</option>${quoteOptions}`;
    }

    const projOptions = STATE.projects
      .map(
        (p) =>
          `<option value="${p.project_id}">#${p.project_id} ${escapeHtml(
            p.project_code
          )} — ${escapeHtml(p.project_name)}</option>`
      )
      .join("");
    ["coProjectSelect", "qaProjectSelect", "invoiceProjectSelect"].forEach((id) => {
      if ($(id)) $(id).innerHTML = projOptions;
    });
    if ($("gateProjectSelect")) {
      $("gateProjectSelect").innerHTML = `<option value="">None</option>${projOptions}`;
    }
    if ($("govProjectSelect")) {
      $("govProjectSelect").innerHTML = `<option value="">None</option>${projOptions}`;
    }

    if ($("qaChangeOrderSelect")) {
      $("qaChangeOrderSelect").innerHTML =
        `<option value="">None (Base Release)</option>` +
        STATE.changeOrders
          .map(
            (c) =>
              `<option value="${c.change_order_id}">#${c.change_order_id} ${escapeHtml(
                c.co_code
              )} — ${escapeHtml(c.scope_title)}</option>`
          )
          .join("");
    }

    refreshAssignTargetDropdown();
  }

  function refreshAssignTargetDropdown() {
    const typeSel = $("assignTargetTypeSelect");
    const targetSel = $("assignTargetSelect");
    if (!typeSel || !targetSel) return;

    if (typeSel.value === "project") {
      targetSel.innerHTML = STATE.projects
        .map(
          (p) =>
            `<option value="${p.project_id}">Project #${p.project_id} (${escapeHtml(
              p.project_code
            )}) — ${escapeHtml(p.project_name)} [${formatMoney(
              p.contract_value,
              p.currency
            )}]</option>`
        )
        .join("");
    } else {
      targetSel.innerHTML = STATE.deals
        .map(
          (d) =>
            `<option value="${d.deal_id}">Deal #${d.deal_id} — ${escapeHtml(
              d.deal_name
            )} [${formatMoney(d.amount, d.currency)}]</option>`
        )
        .join("");
    }
  }

  /* ==========================================================================
     6. RENDERERS (KPI CARDS, POPOVERS, KANBAN BOARD & ALL 9 TABLES)
     ========================================================================== */

  function renderHomeKpisAndGates() {
    const k = STATE.homeSummary?.kpis || {};
    if ($("kpiPendingGates")) $("kpiPendingGates").textContent = String(k.pending_gates ?? 0);
    if ($("kpiActiveProjects")) {
      $("kpiActiveProjects").textContent = String(k.active_projects ?? 0);
    }
    if ($("kpiPendingQuotes")) {
      $("kpiPendingQuotes").textContent = String(k.pending_quotes ?? 0);
    }
    if ($("kpiOpenInvoices")) {
      $("kpiOpenInvoices").textContent = String(k.open_invoices ?? 0);
    }

    const tbody = $("gateRecordsBody");
    if (!tbody) return;
    if (!STATE.gates.length) {
      tbody.innerHTML =
        '<tr><td colspan="9">No operational gate records logged yet.</td></tr>';
      return;
    }

    const meId = Number(STATE.user?.user_id || 0);
    tbody.innerHTML = STATE.gates
      .map((g) => {
        const fkLinks = [
          `Acc #${g.account_id}`,
          g.deal_id ? `Deal #${g.deal_id}` : null,
          g.quote_id ? `Quote #${g.quote_id}` : null,
          g.project_id ? `Prj #${g.project_id}` : null,
        ]
          .filter(Boolean)
          .join(" • ");

        const canDecide =
          g.workflow_status === "Pending Approval" && Number(g.submitted_by) !== meId;

        return `
          <tr>
            <td>#${g.gate_record_id}</td>
            <td><strong>${escapeHtml(g.company_name)}</strong></td>
            <td>${escapeHtml(fkLinks)}</td>
            <td>${escapeHtml(g.stage_name)}</td>
            <td>${escapeHtml(g.priority)}</td>
            <td>${statusBadge(g.workflow_status)}</td>
            <td>${escapeHtml(g.submitted_by_name)}</td>
            <td>${escapeHtml(g.approved_by_name || "Awaiting Checker")}</td>
            <td>
              ${
                canDecide
                  ? `<div class="action-group">
                      <button type="button" class="btn btn-sm btn-approve" data-gate-decision="approve" data-id="${g.gate_record_id}">Approve</button>
                      <button type="button" class="btn btn-sm btn-reject" data-gate-decision="reject" data-id="${g.gate_record_id}">Reject</button>
                    </div>`
                  : `<span>${
                      g.workflow_status === "Pending Approval"
                        ? "Awaiting Other Executive"
                        : "Signed Off"
                    }</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderCrmKpisAndPopovers() {
    const summary = STATE.crmSummary || {};
    const k = summary.kpis || {};
    const hover = summary.hover_details || {};

    if ($("kpiLeadsCount")) $("kpiLeadsCount").textContent = String(k.total_leads ?? 0);
    if ($("kpiAccountsCount")) {
      $("kpiAccountsCount").textContent = String(k.total_accounts ?? 0);
    }
    if ($("kpiDealsCount")) $("kpiDealsCount").textContent = String(k.active_deals ?? 0);
    if ($("kpiConversionRate")) {
      $("kpiConversionRate").textContent = `${k.conversion_rate ?? 0}%`;
    }

    if ($("hoverLeadsDetail") && hover.leads) {
      const rows = Object.entries(hover.leads.stage_counts || {})
        .map(
          ([stage, count]) =>
            `<div class="popover-row"><span>${escapeHtml(stage)}</span><strong>${count}</strong></div>`
        )
        .join("");
      $("hoverLeadsDetail").innerHTML = `<div class="popover-title">${escapeHtml(
        hover.leads.title
      )}</div>${rows}`;
    }

    if ($("hoverAccountsDetail") && hover.accounts) {
      const tc = hover.accounts.tier_counts || {};
      $("hoverAccountsDetail").innerHTML = `
        <div class="popover-title">${escapeHtml(hover.accounts.title)}</div>
        <div class="popover-row"><span>HOT (Interested)</span><strong>${tc.HOT ?? 0}</strong></div>
        <div class="popover-row"><span>WARM (Consultation)</span><strong>${tc.WARM ?? 0}</strong></div>
        <div class="popover-row"><span>COLD (6M Recheck)</span><strong>${tc.COLD ?? 0}</strong></div>
        <div class="popover-row"><span>Rechecks Due</span><strong>${
          hover.accounts.cold_rechecks_due ?? 0
        }</strong></div>
      `;
    }

    if ($("hoverDealsDetail") && hover.deals) {
      const currEntries = Object.entries(hover.deals.totals_by_currency || {});
      const currHtml = currEntries.length
        ? currEntries
            .map(
              ([curr, amt]) =>
                `<div class="popover-row"><span>${escapeHtml(curr)}</span><strong>${Number(
                  amt
                ).toLocaleString(undefined, {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}</strong></div>`
            )
            .join("")
        : '<div class="popover-row"><span>Pipeline</span><strong>0.00</strong></div>';
      $("hoverDealsDetail").innerHTML = `<div class="popover-title">${escapeHtml(
        hover.deals.title
      )}</div>${currHtml}`;
    }

    if ($("hoverReportsDetail") && hover.reports) {
      $("hoverReportsDetail").innerHTML = `
        <div class="popover-title">${escapeHtml(hover.reports.title)}</div>
        <div class="popover-row"><span>Closed Won Deals</span><strong>${
          hover.reports.closed_won_deals ?? 0
        }</strong></div>
        <div class="popover-row"><span>Total Leads</span><strong>${
          hover.reports.total_leads ?? 0
        }</strong></div>
        <div class="popover-row"><span>Cold Accounts</span><strong>${
          hover.reports.cold_accounts ?? 0
        }</strong></div>
        <div class="popover-row"><span>Cold Rechecks Due</span><strong>${
          hover.reports.cold_rechecks_due ?? 0
        }</strong></div>
      `;
    }
  }

  function renderCrmLeads() {
    const tbody = $("crmLeadsBody");
    if (!tbody) return;
    if (!STATE.leads.length) {
      tbody.innerHTML = '<tr><td colspan="7">No leads recorded yet.</td></tr>';
      return;
    }

    const stages = STATE.catalog?.lead_stages || [];
    tbody.innerHTML = STATE.leads
      .map((l) => {
        const opts = stages
          .map(
            (st) =>
              `<option value="${escapeHtml(st)}" ${
                st === l.stage ? "selected" : ""
              }>${escapeHtml(st)}</option>`
          )
          .join("");

        return `
          <tr>
            <td>#${l.lead_id}</td>
            <td>#Acc ${l.account_id} — <strong>${escapeHtml(l.company_name)}</strong></td>
            <td>${escapeHtml(l.lead_title)}</td>
            <td>${formatMoney(l.estimated_value, l.currency)}</td>
            <td>
              <select class="inline-select" data-lead-stage-id="${l.lead_id}" aria-label="Lead Stage">
                ${opts}
              </select>
            </td>
            <td>${escapeHtml(l.next_action)}</td>
            <td>
              <button type="button" class="btn btn-sm btn-danger" data-delete-lead="${l.lead_id}">
                Delete
              </button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderCrmAccounts() {
    const tbody = $("crmAccountsBody");
    if (!tbody) return;
    if (!STATE.accounts.length) {
      tbody.innerHTML = '<tr><td colspan="8">No client accounts added yet.</td></tr>';
      return;
    }

    tbody.innerHTML = STATE.accounts
      .map((a) => {
        const tierOpts = ["HOT", "WARM", "COLD"]
          .map(
            (t) =>
              `<option value="${t}" ${t === a.tier ? "selected" : ""}>${t}</option>`
          )
          .join("");

        return `
          <tr>
            <td>#${a.account_id}</td>
            <td><strong>${escapeHtml(a.company_name)}</strong></td>
            <td>${a.vessel_fleet_count} vessels • ${escapeHtml(a.flag_state)}</td>
            <td>${escapeHtml(a.contact_person)}<br /><small>${escapeHtml(
          a.contact_email
        )}</small></td>
            <td>${tierBadge(a.tier)}</td>
            <td>${escapeHtml(a.recheck_date || "—")}</td>
            <td>
              <select class="inline-select" data-account-tier-id="${a.account_id}" aria-label="Account Tier">
                ${tierOpts}
              </select>
            </td>
            <td>
              <button type="button" class="btn btn-sm btn-danger" data-delete-account="${a.account_id}">
                Delete
              </button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderCrmDealsAndKanban() {
    const board = $("dealStageBoard");
    const columns = STATE.crmSummary?.kanban_columns || [];
    if (board) {
      board.innerHTML = columns
        .map((col) => {
          const totalsStr =
            Object.entries(col.totals_by_currency || {})
              .map(([c, val]) => formatMoney(val, c))
              .join(" • ") || "0.00";

          const cardsHtml = (col.deals || []).length
            ? col.deals
                .map(
                  (d) => `
                    <div class="kanban-mini-card">
                      <span class="kanban-mini-title">#${d.deal_id} ${escapeHtml(
                    d.deal_name
                  )}</span>
                      <span class="kanban-mini-sub">${formatMoney(
                        d.amount,
                        d.currency
                      )} • ${escapeHtml(d.service_line)}</span>
                    </div>
                  `
                )
                .join("")
            : '<div class="kanban-mini-card"><span class="kanban-mini-sub">No deals in stage</span></div>';

          return `
            <div class="kanban-col">
              <div class="kanban-col-header">
                <span class="kanban-stage-title">${escapeHtml(col.stage)}</span>
                <span class="kanban-prob">${col.probability}%</span>
              </div>
              <div class="kanban-meta">
                <span>${col.deal_count} Deal(s)</span>
                <strong>${escapeHtml(totalsStr)}</strong>
              </div>
              <div class="kanban-cards">${cardsHtml}</div>
            </div>
          `;
        })
        .join("");
    }

    const tbody = $("crmDealsBody");
    if (!tbody) return;
    if (!STATE.deals.length) {
      tbody.innerHTML = '<tr><td colspan="8">No commercial deals created yet.</td></tr>';
      return;
    }

    const dealStages = (STATE.catalog?.deal_stages || []).map((s) => s.stage);
    tbody.innerHTML = STATE.deals
      .map((d) => {
        const opts = dealStages
          .map(
            (st) =>
              `<option value="${escapeHtml(st)}" ${
                st === d.stage ? "selected" : ""
              }>${escapeHtml(st)}</option>`
          )
          .join("");

        return `
          <tr>
            <td>#${d.deal_id}</td>
            <td>Acc #${d.account_id} (${escapeHtml(d.company_name)})${
          d.lead_id ? ` • Lead #${d.lead_id}` : ""
        }</td>
            <td><strong>${escapeHtml(d.deal_name)}</strong></td>
            <td>${escapeHtml(d.service_line)}</td>
            <td><strong>${formatMoney(d.amount, d.currency)}</strong></td>
            <td>${escapeHtml(d.stage)} (${d.win_probability}%)</td>
            <td>
              <select class="inline-select" data-deal-stage-id="${d.deal_id}" aria-label="Deal Stage">
                ${opts}
              </select>
            </td>
            <td>
              <button type="button" class="btn btn-sm btn-danger" data-delete-deal="${d.deal_id}">
                Delete
              </button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderCrmReports() {
    const grid = $("crmReportSummary");
    if (!grid) return;
    const s = STATE.crmSummary || {};
    const k = s.kpis || {};
    const tiers = s.tier_counts || {};
    const stages = s.stage_counts || {};

    const stageRows = Object.entries(stages)
      .map(
        ([st, cnt]) =>
          `<div class="popover-row"><span>${escapeHtml(st)}</span><strong>${cnt}</strong></div>`
      )
      .join("");

    const currRows =
      Object.entries(s.totals_by_currency || {})
        .map(
          ([curr, val]) =>
            `<div class="popover-row"><span>${escapeHtml(curr)}</span><strong>${Number(
              val
            ).toLocaleString(undefined, {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2,
            })}</strong></div>`
        )
        .join("") || '<div class="popover-row"><span>No pipeline</span><strong>0.00</strong></div>';

    grid.innerHTML = `
      <div class="summary-tile">
        <span class="kpi-label">BDM Lead Funnel Distribution</span>
        ${stageRows}
      </div>
      <div class="summary-tile">
        <span class="kpi-label">Account Temperature & Recheck Radar</span>
        <div class="popover-row"><span>HOT — Interested</span><strong>${tiers.HOT ?? 0}</strong></div>
        <div class="popover-row"><span>WARM — Consultation</span><strong>${tiers.WARM ?? 0}</strong></div>
        <div class="popover-row"><span>COLD — 6-Month Recheck</span><strong>${tiers.COLD ?? 0}</strong></div>
        <div class="popover-row"><span>Rechecks Due Now</span><strong>${k.cold_rechecks_due ?? 0}</strong></div>
      </div>
      <div class="summary-tile">
        <span class="kpi-label">Commercial Pipeline & Conversion</span>
        <div class="popover-row"><span>Lead-to-Win Conversion</span><strong>${k.conversion_rate ?? 0}%</strong></div>
        <div class="popover-row"><span>Closed Won Deals</span><strong>${k.closed_won_deals ?? 0}</strong></div>
        ${currRows}
      </div>
    `;
  }

  function renderQuotesTable() {
    const tbody = $("quotesBody");
    if (!tbody) return;
    if (!STATE.quotes.length) {
      tbody.innerHTML = '<tr><td colspan="8">No quotations issued yet.</td></tr>';
      return;
    }

    const meId = Number(STATE.user?.user_id || 0);
    tbody.innerHTML = STATE.quotes
      .map((q) => {
        const canDecide =
          q.approval_status === "Pending Approval" && Number(q.created_by) !== meId;
        return `
          <tr>
            <td>#${q.quote_id} • <strong>${escapeHtml(q.quote_code)}</strong></td>
            <td>v${q.version_no}</td>
            <td>Acc #${q.account_id} (${escapeHtml(q.company_name)}) • Deal #${q.deal_id}</td>
            <td><strong>${formatMoney(q.amount, q.currency)}</strong></td>
            <td>${escapeHtml(q.scope_summary)}</td>
            <td>${statusBadge(q.approval_status)}</td>
            <td>Maker: ${escapeHtml(q.created_by_name)}<br /><small>Checker: ${escapeHtml(
          q.approved_by_name || "Pending"
        )}</small></td>
            <td>
              ${
                canDecide
                  ? `<div class="action-group">
                      <button type="button" class="btn btn-sm btn-approve" data-quote-decision="approve" data-id="${q.quote_id}">Approve</button>
                      <button type="button" class="btn btn-sm btn-reject" data-quote-decision="reject" data-id="${q.quote_id}">Reject</button>
                    </div>`
                  : `<span>${
                      q.approval_status === "Pending Approval"
                        ? "Awaiting Other Executive"
                        : "Signed Off"
                    }</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderProjectsTable() {
    const tbody = $("projectsBody");
    if (!tbody) return;
    if (!STATE.projects.length) {
      tbody.innerHTML = '<tr><td colspan="8">No maritime projects initiated yet.</td></tr>';
      return;
    }

    const meId = Number(STATE.user?.user_id || 0);
    const statuses = STATE.catalog?.project_delivery_statuses || [];
    tbody.innerHTML = STATE.projects
      .map((p) => {
        const canClear =
          p.start_clearance_status === "Pending Approval" &&
          Number(p.created_by) !== meId;
        const statusOpts = statuses
          .map(
            (st) =>
              `<option value="${escapeHtml(st)}" ${
                st === p.delivery_status ? "selected" : ""
              }>${escapeHtml(st)}</option>`
          )
          .join("");

        return `
          <tr>
            <td>#${p.project_id} • <strong>${escapeHtml(p.project_code)}</strong></td>
            <td>Acc #${p.account_id} • Deal #${p.deal_id} • Quote #${p.quote_id}</td>
            <td><strong>${escapeHtml(p.project_name)}</strong></td>
            <td>${escapeHtml(p.service_line)}</td>
            <td><strong>${formatMoney(p.contract_value, p.currency)}</strong></td>
            <td>${statusBadge(p.start_clearance_status)}</td>
            <td>
              <select class="inline-select" data-project-status-id="${p.project_id}" ${
          p.start_clearance_status !== "Approved" ? "disabled" : ""
        }>
                ${statusOpts}
              </select>
            </td>
            <td>
              ${
                canClear
                  ? `<div class="action-group">
                      <button type="button" class="btn btn-sm btn-approve" data-project-clearance="approve" data-id="${p.project_id}">Approve Start</button>
                      <button type="button" class="btn btn-sm btn-reject" data-project-clearance="reject" data-id="${p.project_id}">Reject</button>
                    </div>`
                  : `<span>${
                      p.start_clearance_status === "Pending Approval"
                        ? "Awaiting Other Executive"
                        : escapeHtml(p.delivery_status)
                    }</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderQaAndChangeOrders() {
    const coBody = $("changeOrdersBody");
    const meId = Number(STATE.user?.user_id || 0);

    if (coBody) {
      if (!STATE.changeOrders.length) {
        coBody.innerHTML =
          '<tr><td colspan="7">No extra scope change orders logged yet.</td></tr>';
      } else {
        coBody.innerHTML = STATE.changeOrders
          .map((c) => {
            const canDecide =
              c.approval_status === "Pending Approval" &&
              Number(c.created_by) !== meId;
            return `
              <tr>
                <td>#${c.change_order_id} • <strong>${escapeHtml(c.co_code)}</strong></td>
                <td>Prj #${c.project_id} (${escapeHtml(c.project_code)}) • Acc #${c.account_id}</td>
                <td>${escapeHtml(c.scope_title)}</td>
                <td><strong>${formatMoney(c.extra_amount, c.currency)}</strong></td>
                <td>${statusBadge(c.approval_status)}</td>
                <td>Maker: ${escapeHtml(c.created_by_name)}<br /><small>Checker: ${escapeHtml(
              c.approved_by_name || "Pending"
            )}</small></td>
                <td>
                  ${
                    canDecide
                      ? `<div class="action-group">
                          <button type="button" class="btn btn-sm btn-approve" data-co-decision="approve" data-id="${c.change_order_id}">Approve</button>
                          <button type="button" class="btn btn-sm btn-reject" data-co-decision="reject" data-id="${c.change_order_id}">Reject</button>
                        </div>`
                      : `<span>${
                          c.approval_status === "Pending Approval"
                            ? "Awaiting Other Executive"
                            : "Signed Off"
                        }</span>`
                  }
                </td>
              </tr>
            `;
          })
          .join("");
      }
    }

    const qaBody = $("qaReleasesBody");
    if (qaBody) {
      if (!STATE.qaReleases.length) {
        qaBody.innerHTML =
          '<tr><td colspan="7">No QA verification releases submitted yet.</td></tr>';
      } else {
        qaBody.innerHTML = STATE.qaReleases
          .map((q) => {
            const canDecide =
              q.release_status === "Pending Approval" &&
              Number(q.created_by) !== meId;
            return `
              <tr>
                <td>#${q.qa_release_id} • <strong>${escapeHtml(q.release_tag)}</strong></td>
                <td>Prj #${q.project_id} (${escapeHtml(q.project_code)})${
              q.change_order_id ? ` • CO #${q.change_order_id}` : ""
            }</td>
                <td><strong>${q.critical_defects}</strong></td>
                <td>${escapeHtml(q.verification_notes)}</td>
                <td>${statusBadge(q.release_status)}</td>
                <td>Maker: ${escapeHtml(q.created_by_name)}<br /><small>Checker: ${escapeHtml(
              q.approved_by_name || "Pending"
            )}</small></td>
                <td>
                  ${
                    canDecide
                      ? `<div class="action-group">
                          <button type="button" class="btn btn-sm btn-approve" data-qa-decision="approve" data-id="${q.qa_release_id}">Approve Release</button>
                          <button type="button" class="btn btn-sm btn-reject" data-qa-decision="reject" data-id="${q.qa_release_id}">Reject</button>
                        </div>`
                      : `<span>${
                          q.release_status === "Pending Approval"
                            ? "Awaiting Other Executive"
                            : "Signed Off"
                        }</span>`
                  }
                </td>
              </tr>
            `;
          })
          .join("");
      }
    }
  }

  function renderInvoicesTable() {
    const tbody = $("invoicesBody");
    if (!tbody) return;
    if (!STATE.invoices.length) {
      tbody.innerHTML = '<tr><td colspan="8">No milestone invoices created yet.</td></tr>';
      return;
    }

    const meId = Number(STATE.user?.user_id || 0);
    tbody.innerHTML = STATE.invoices
      .map((i) => {
        const canDecide =
          i.billing_status === "Pending Approval" && Number(i.created_by) !== meId;
        return `
          <tr>
            <td>#${i.invoice_id} • <strong>${escapeHtml(i.invoice_code)}</strong></td>
            <td>Prj #${i.project_id} • Acc #${i.account_id}${
          i.quote_id ? ` • Quote #${i.quote_id}` : ""
        }</td>
            <td>${escapeHtml(i.milestone_label)}</td>
            <td><strong>${formatMoney(i.amount, i.currency)}</strong></td>
            <td>${escapeHtml(i.due_date)}</td>
            <td>${statusBadge(i.billing_status)}</td>
            <td>Maker: ${escapeHtml(i.created_by_name)}<br /><small>Checker: ${escapeHtml(
          i.approved_by_name || "Pending"
        )}</small></td>
            <td>
              ${
                canDecide
                  ? `<div class="action-group">
                      <button type="button" class="btn btn-sm btn-approve" data-invoice-decision="approve" data-id="${i.invoice_id}">Approve</button>
                      <button type="button" class="btn btn-sm btn-reject" data-invoice-decision="reject" data-id="${i.invoice_id}">Reject</button>
                    </div>`
                  : `<span>${
                      i.billing_status === "Pending Approval"
                        ? "Awaiting Other Executive"
                        : "Signed Off"
                    }</span>`
              }
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderGovernanceTable() {
    const tbody = $("governanceBody");
    if (!tbody) return;
    if (!STATE.governance.length) {
      tbody.innerHTML = '<tr><td colspan="8">No governance entries recorded yet.</td></tr>';
      return;
    }

    tbody.innerHTML = STATE.governance
      .map((g) => {
        const fkText =
          [
            g.account_id ? `Acc #${g.account_id}` : null,
            g.project_id ? `Prj #${g.project_id}` : null,
          ]
            .filter(Boolean)
            .join(" • ") || "Enterprise Baseline";

        return `
          <tr>
            <td>#${g.governance_id}</td>
            <td><strong>${escapeHtml(g.category)}</strong></td>
            <td>${escapeHtml(g.control_area)}<br /><small>${escapeHtml(
          g.summary
        )}</small></td>
            <td>${escapeHtml(fkText)}</td>
            <td>${g.baseline_controls} Controls</td>
            <td>${statusBadge(g.status)}</td>
            <td>${escapeHtml(g.target_date)}</td>
            <td>${escapeHtml(g.owner_name)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderAuditTrailTable() {
    const tbody = $("auditTrailBody");
    if (!tbody) return;
    if (!STATE.auditTrail.length) {
      tbody.innerHTML =
        '<tr><td colspan="7">No data mutation records logged yet.</td></tr>';
      return;
    }

    tbody.innerHTML = STATE.auditTrail
      .map(
        (t) => `
          <tr>
            <td>#${t.audit_id}</td>
            <td>${escapeHtml(t.utc_timestamp)}</td>
            <td>${escapeHtml(t.actor_name)} (${escapeHtml(t.actor_username)})</td>
            <td><strong>${escapeHtml(t.action)}</strong></td>
            <td>${escapeHtml(t.entity_type)}${
          t.entity_id !== null && t.entity_id !== undefined ? ` #${t.entity_id}` : ""
        }</td>
            <td>${escapeHtml(t.reference)}</td>
            <td>${escapeHtml(t.details)}</td>
          </tr>
        `
      )
      .join("");
  }

  function renderAll() {
    populateSelectOptions();
    renderHomeKpisAndGates();
    renderCrmKpisAndPopovers();
    renderCrmLeads();
    renderCrmAccounts();
    renderCrmDealsAndKanban();
    renderCrmReports();
    renderQuotesTable();
    renderProjectsTable();
    renderQaAndChangeOrders();
    renderInvoicesTable();
    renderGovernanceTable();
    renderAuditTrailTable();
    renderThemePicker();
  }

  /* ==========================================================================
     7. REAL-TIME STATE HYDRATION AFTER EVERY MUTATION
     ========================================================================== */

  async function refreshAllData() {
    const [
      homeRes,
      gatesRes,
      crmRes,
      accRes,
      leadsRes,
      dealsRes,
      quotesRes,
      projRes,
      coRes,
      qaRes,
      invRes,
      govRes,
      auditRes,
    ] = await Promise.all([
      apiFetch("/api/home/summary"),
      apiFetch("/api/gates"),
      apiFetch("/api/crm/summary"),
      apiFetch("/api/crm/accounts"),
      apiFetch("/api/crm/leads"),
      apiFetch("/api/crm/deals"),
      apiFetch("/api/quotes"),
      apiFetch("/api/projects"),
      apiFetch("/api/change-orders"),
      apiFetch("/api/qa-releases"),
      apiFetch("/api/invoices"),
      apiFetch("/api/governance"),
      apiFetch("/api/audit?limit=250"),
    ]);

    STATE.homeSummary = homeRes;
    STATE.gates = gatesRes.items || [];
    STATE.crmSummary = crmRes;
    STATE.accounts = accRes.items || [];
    STATE.leads = leadsRes.items || [];
    STATE.deals = dealsRes.items || [];
    STATE.quotes = quotesRes.items || [];
    STATE.projects = projRes.items || [];
    STATE.changeOrders = coRes.items || [];
    STATE.qaReleases = qaRes.items || [];
    STATE.invoices = invRes.items || [];
    STATE.governance = govRes.items || [];
    STATE.auditTrail = auditRes.items || [];

    renderAll();
  }

  /* ==========================================================================
     8. EXCEL (.XLSX) EXPORT HANDLER (FULL & TAB-SPECIFIC FK-LINKED)
     ========================================================================== */

  async function downloadXlsxExport(scope = "full") {
    const url =
      scope === "full" ? "/api/export/xlsx" : `/api/export/xlsx/${encodeURIComponent(scope)}`;
    try {
      const res = await fetch(url, { credentials: "same-origin" });
      if (!res.ok) {
        let msg = "Excel export failed.";
        try {
          const errData = await res.json();
          if (errData.error) msg = errData.error;
        } catch (_) {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const dlUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = dlUrl;
      a.download = EXPORT_FILENAMES[scope] || "Heimdall_OMS_Export.xlsx";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(dlUrl);
      showFeedback(`Downloaded ${a.download}`, "success");
    } catch (err) {
      showFeedback(err.message || "Unable to export workbook.", "error");
    }
  }

  /* ==========================================================================
     9. AUTHENTICATION, SPLASH SEQUENCE & EVENT WIRING
     ========================================================================== */

  function enterAuthenticatedPortal(user) {
    STATE.user = user;
    $("currentUserName").textContent = user.full_name;
    $("currentUserRole").textContent = user.role_title;
    applyThemeClass(user.theme_key || "theme-obsidian");

    $("loginGate").classList.add("hidden");
    $("portalShell").classList.remove("hidden");
    switchPrimaryTab(STATE.activeTab || "home");
  }

  function enterLoginGate() {
    STATE.user = null;
    $("portalShell").classList.add("hidden");
    $("loginGate").classList.remove("hidden");
    $("loginError").classList.add("hidden");
  }

  function bindAllEvents() {
    bindPasswordToggle("toggleLoginPassword", "loginPassword");
    bindPasswordToggle("toggleCurrentPassword", "currentPasswordInput");
    bindPasswordToggle("toggleNewPassword", "newPasswordInput");
    bindPasswordToggle("toggleConfirmPassword", "confirmPasswordInput");

    $("loginForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = $("loginError");
      errBox.classList.add("hidden");
      const username = $("loginUsername").value.trim();
      const password = $("loginPassword").value;

      try {
        const res = await apiFetch("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ username, password }),
        });
        $("loginPassword").value = "";
        enterAuthenticatedPortal(res.user);
        await refreshAllData();
      } catch (err) {
        errBox.textContent = err.message || "Invalid User ID or password.";
        errBox.classList.remove("hidden");
      }
    });

    $("logoutBtn")?.addEventListener("click", async () => {
      try {
        await apiFetch("/api/auth/logout", { method: "POST", body: "{}" });
      } catch (_) {}
      enterLoginGate();
    });

    $("sidebarToggle")?.addEventListener("click", () => toggleSidebar(true));
    $("sidebarReopenBtn")?.addEventListener("click", () => toggleSidebar(false));

    document.querySelectorAll("[data-navigate-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchPrimaryTab(btn.dataset.navigateTab));
    });

    document.querySelectorAll(".nav-item[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchPrimaryTab(btn.dataset.tab));
    });

    document.querySelectorAll("#homeKpiGrid .kpi-card[data-jump-tab]").forEach((card) => {
      card.addEventListener("click", () => switchPrimaryTab(card.dataset.jumpTab));
    });

    document.querySelectorAll("#crmKpiGrid .kpi-card[data-jump-subtab]").forEach((card) => {
      card.addEventListener("click", () => switchCrmSubtab(card.dataset.jumpSubtab));
    });

    document.querySelectorAll(".subtab-btn[data-subtab]").forEach((btn) => {
      btn.addEventListener("click", () => switchCrmSubtab(btn.dataset.subtab));
    });

    $("exportFullXlsxBtn")?.addEventListener("click", () => downloadXlsxExport("full"));
    document.querySelectorAll("[data-export-tab]").forEach((btn) => {
      btn.addEventListener("click", () => downloadXlsxExport(btn.dataset.exportTab));
    });

    $("assignTargetTypeSelect")?.addEventListener("change", refreshAssignTargetDropdown);

    $("newGateRecordForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/gates", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Operational gate record added.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newLeadForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/crm/leads", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Lead created.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newAccountForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/crm/accounts", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Client account created.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("assignAmountForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/crm/assign-amount", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        $("assignAmountInput").value = "";
        await refreshAllData();
        showFeedback("Commercial amount assigned.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newDealForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/crm/deals", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Deal created.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newQuoteForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/quotes", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Versioned quotation created.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newProjectForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/projects", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Project created and queued for start clearance.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newChangeOrderForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/change-orders", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Change order submitted for approval.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newQaForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/qa-releases", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("QA release submitted for verification sign-off.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newInvoiceForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/invoices", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Milestone invoice submitted.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("newGovForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await apiFetch("/api/governance", {
          method: "POST",
          body: JSON.stringify(Object.fromEntries(fd.entries())),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback("Governance item saved.");
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });

    $("changePasswordForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        current_password: $("currentPasswordInput").value,
        new_password: $("newPasswordInput").value,
        confirm_password: $("confirmPasswordInput").value,
      };
      try {
        const res = await apiFetch("/api/auth/change-password", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        e.target.reset();
        await refreshAllData();
        showFeedback(
          res.message || "Password updated successfully.",
          "success",
          "passwordFeedback"
        );
      } catch (err) {
        showFeedback(err.message, "error", "passwordFeedback");
      }
    });

    document.addEventListener("change", async (e) => {
      const target = e.target;
      if (!(target instanceof HTMLSelectElement)) return;

      try {
        if (target.dataset.leadStageId) {
          await apiFetch(`/api/crm/leads/${target.dataset.leadStageId}/stage`, {
            method: "POST",
            body: JSON.stringify({ stage: target.value }),
          });
          await refreshAllData();
          showFeedback("Lead stage updated.");
        } else if (target.dataset.accountTierId) {
          await apiFetch(`/api/crm/accounts/${target.dataset.accountTierId}/tier`, {
            method: "POST",
            body: JSON.stringify({ tier: target.value }),
          });
          await refreshAllData();
          showFeedback("Account tier updated.");
        } else if (target.dataset.dealStageId) {
          await apiFetch(`/api/crm/deals/${target.dataset.dealStageId}/stage`, {
            method: "POST",
            body: JSON.stringify({ stage: target.value }),
          });
          await refreshAllData();
          showFeedback("Deal stage updated.");
        } else if (target.dataset.projectStatusId) {
          await apiFetch(`/api/projects/${target.dataset.projectStatusId}/status`, {
            method: "POST",
            body: JSON.stringify({ delivery_status: target.value }),
          });
          await refreshAllData();
          showFeedback("Project delivery status updated.");
        }
      } catch (err) {
        showFeedback(err.message, "error");
        await refreshAllData();
      }
    });

    document.addEventListener("click", async (e) => {
      const btn = e.target.closest("button");
      if (!btn) return;

      try {
        if (btn.dataset.themeKey) {
          const themeKey = btn.dataset.themeKey;
          await apiFetch("/api/preferences/theme", {
            method: "POST",
            body: JSON.stringify({ theme_key: themeKey }),
          });
          applyThemeClass(themeKey);
          await refreshAllData();
          showFeedback("Theme preference saved.");
        } else if (btn.dataset.gateDecision) {
          await apiFetch(`/api/gates/${btn.dataset.id}/decision`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.gateDecision }),
          });
          await refreshAllData();
          showFeedback("Operational gate decision recorded.");
        } else if (btn.dataset.quoteDecision) {
          await apiFetch(`/api/quotes/${btn.dataset.id}/decision`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.quoteDecision }),
          });
          await refreshAllData();
          showFeedback("Quotation decision recorded.");
        } else if (btn.dataset.projectClearance) {
          await apiFetch(`/api/projects/${btn.dataset.id}/clearance`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.projectClearance }),
          });
          await refreshAllData();
          showFeedback("Project start clearance updated.");
        } else if (btn.dataset.coDecision) {
          await apiFetch(`/api/change-orders/${btn.dataset.id}/decision`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.coDecision }),
          });
          await refreshAllData();
          showFeedback("Change order decision recorded.");
        } else if (btn.dataset.qaDecision) {
          await apiFetch(`/api/qa-releases/${btn.dataset.id}/decision`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.qaDecision }),
          });
          await refreshAllData();
          showFeedback("QA release decision recorded.");
        } else if (btn.dataset.invoiceDecision) {
          await apiFetch(`/api/invoices/${btn.dataset.id}/decision`, {
            method: "POST",
            body: JSON.stringify({ decision: btn.dataset.invoiceDecision }),
          });
          await refreshAllData();
          showFeedback("Invoice decision recorded.");
        } else if (btn.dataset.deleteLead) {
          await apiFetch(`/api/crm/leads/${btn.dataset.deleteLead}`, {
            method: "DELETE",
          });
          await refreshAllData();
          showFeedback("Lead deleted.");
        } else if (btn.dataset.deleteAccount) {
          await apiFetch(`/api/crm/accounts/${btn.dataset.deleteAccount}`, {
            method: "DELETE",
          });
          await refreshAllData();
          showFeedback("Account deleted.");
        } else if (btn.dataset.deleteDeal) {
          await apiFetch(`/api/crm/deals/${btn.dataset.deleteDeal}`, {
            method: "DELETE",
          });
          await refreshAllData();
          showFeedback("Deal deleted.");
        }
      } catch (err) {
        showFeedback(err.message, "error");
      }
    });
  }

  async function bootstrap() {
    initBifrostCanvas();
    bindAllEvents();

    const splash = $("splashOverlay");
    setTimeout(() => {
      if (splash) splash.classList.add("done");
    }, 4000);

    try {
      STATE.catalog = await apiFetch("/api/catalog");
    } catch (_) {
      STATE.catalog = null;
    }

    try {
      const sessionRes = await apiFetch("/api/auth/session");
      if (sessionRes.authenticated && sessionRes.user) {
        enterAuthenticatedPortal(sessionRes.user);
        await refreshAllData();
      } else {
        enterLoginGate();
      }
    } catch (_) {
      enterLoginGate();
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
