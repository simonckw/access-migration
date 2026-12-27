/* MS Access Migration Factory — Shared Shell Interactions (SPEC-04 / SPEC-07 / FIND-018) */
(function () {
  "use strict";

  function _getActiveNavScope(sidebar) {
    const panels = sidebar.querySelectorAll("[data-mig-nav-cat-panel]");
    if (!panels.length) return sidebar;
    for (let i = 0; i < panels.length; i++) {
      if (!panels[i].hidden && panels[i].style.display !== "none") {
        return panels[i];
      }
    }
    return panels[0];
  }

  function _navCatStorageKey() {
    const ws = document.querySelector("[data-mig-doc-workspace]");
    const prefix = (ws && ws.getAttribute("data-mig-mount-prefix")) || "";
    return "mig_nav_cat::" + prefix;
  }

  function switchNavCategory(catId, skipSave) {
    const sidebar = document.querySelector("[data-mig-sidebar]");
    if (!sidebar) return;
    const panels = sidebar.querySelectorAll("[data-mig-nav-cat-panel]");
    if (!panels.length) return;
    let matched = false;
    panels.forEach(function (panel) {
      const isMatch = panel.getAttribute("data-mig-nav-cat-panel") === catId;
      if (isMatch) matched = true;
      panel.hidden = !isMatch;
      panel.style.display = isMatch ? "" : "none";
    });
    if (!matched && panels[0]) {
      panels[0].hidden = false;
      panels[0].style.display = "";
      catId = panels[0].getAttribute("data-mig-nav-cat-panel") || "";
    }
    const sel = sidebar.querySelector("[data-mig-nav-category-select]");
    if (sel && sel.value !== catId) {
      sel.value = catId;
    }
    if (!skipSave && catId) {
      try {
        window.sessionStorage.setItem(_navCatStorageKey(), catId);
      } catch (_) {}
    }
    const searchInput = sidebar.querySelector("[data-mig-nav-search]");
    if (searchInput) {
      filterNavigationPane(searchInput);
    }
  }

  function initNavCategory() {
    const sidebar = document.querySelector("[data-mig-sidebar]");
    if (!sidebar) return;
    const sel = sidebar.querySelector("[data-mig-nav-category-select]");
    if (!sel) return;
    let target = sel.getAttribute("data-default-category") || sel.value;
    try {
      const saved = window.sessionStorage.getItem(_navCatStorageKey());
      if (saved && sidebar.querySelector('[data-mig-nav-cat-panel="' + saved.replace(/"/g, "") + '"]')) {
        target = saved;
      }
    } catch (_) {}
    if (target) {
      switchNavCategory(target, true);
    }
  }

  function filterNavigationPane(inputEl) {
    if (!inputEl) return;
    const query = (inputEl.value || "").trim().toLowerCase();
    const sidebar = inputEl.closest("[data-mig-sidebar]") || document;
    const scope = _getActiveNavScope(sidebar);
    const groups = scope.querySelectorAll("[data-mig-nav-group]");
    const clearBtn = sidebar.querySelector("[data-mig-nav-clear]");
    const emptyHint = sidebar.querySelector("[data-mig-nav-empty]");

    if (clearBtn) {
      clearBtn.hidden = query.length === 0;
    }

    let totalVisible = 0;
    groups.forEach(function (group) {
      const items = group.querySelectorAll("[data-mig-nav-item]");
      let groupVisible = 0;
      items.forEach(function (item) {
        const label = (item.getAttribute("data-mig-label") || item.textContent || "").toLowerCase();
        const matched = query === "" || label.indexOf(query) !== -1;
        item.hidden = !matched;
        item.style.display = matched ? "" : "none";
        if (matched) groupVisible += 1;
      });
      const badge = group.querySelector("[data-mig-nav-count]");
      if (badge) badge.textContent = String(groupVisible);
      const showGroup = groupVisible > 0;
      group.hidden = !showGroup;
      group.style.display = showGroup ? "" : "none";
      if (query !== "" && showGroup && group.tagName === "DETAILS") {
        group.open = true;
      }
      totalVisible += groupVisible;
    });

    if (emptyHint) {
      emptyHint.hidden = totalVisible > 0;
    }
  }

  function clearNavigationSearch(btnEl) {
    const sidebar = (btnEl && btnEl.closest("[data-mig-sidebar]")) || document;
    const input = sidebar.querySelector("[data-mig-nav-search]");
    if (!input) return;
    input.value = "";
    filterNavigationPane(input);
    input.focus();
  }

  function toggleSidebar() {
    const sidebar = document.querySelector("[data-mig-sidebar]");
    if (!sidebar) return;
    const collapsed = sidebar.classList.toggle("is-collapsed");
    try {
      window.localStorage.setItem("mig_sidebar_collapsed", collapsed ? "1" : "0");
    } catch (_) {}
  }

  function showToast(payload) {
    const region = document.getElementById("toast-region");
    if (!region) return;
    const msg = typeof payload === "string" ? payload : (payload && payload.message) || "";
    if (!msg) return;
    const level = typeof payload === "object" && payload && payload.level ? payload.level : "info";
    const el = document.createElement("div");
    el.className = "mig-toast mig-toast-" + level;
    el.setAttribute("role", "status");
    el.textContent = msg;
    region.appendChild(el);
    window.setTimeout(function () {
      el.remove();
    }, 4000);
  }

  function syncActiveNavLink() {
    const activeTab = getActiveDocTab();
    const currentPath = (activeTab && activeTab.url ? parseUrlParts(activeTab.url).pathname : window.location.pathname);
    const activeKey = activeTab ? activeTab.key : null;
    document.querySelectorAll("[data-mig-nav-link]").forEach(function (link) {
      const href = link.getAttribute("href") || "";
      const key = link.getAttribute("data-tab-key") || "";
      const matched = (activeKey && key && activeKey === key) || (href !== "" && currentPath === href);
      link.classList.toggle("is-active", !!matched);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const sidebar = document.querySelector("[data-mig-sidebar]");
    try {
      if (sidebar && window.localStorage.getItem("mig_sidebar_collapsed") === "1") {
        sidebar.classList.add("is-collapsed");
      }
    } catch (_) {}
    initNavCategory();
    initDocTabs();
    initRibbonState();
    applyStoredZoom();
    syncActiveNavLink();
    syncCommandStates();
    window.setTimeout(syncCommandStates, 0);
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      const active = document.activeElement;
      if (active && active.matches("[data-mig-nav-search]") && active.value !== "") {
        active.value = "";
        filterNavigationPane(active);
        return;
      }
      const modal = document.getElementById("modal-container");
      if (modal && modal.innerHTML.trim() !== "") {
        modal.innerHTML = "";
      }
    }
  });

  function destroyTabulatorsIn(container, detachIds) {
    if (!container) return;
    const seen = new Set();
    const nodes = container.querySelectorAll ? container.querySelectorAll(".tabulator, [id^='grid-']") : [];
    nodes.forEach(function (el) {
      if (window.Tabulator && typeof window.Tabulator.findTable === "function") {
        let tables = [];
        try {
          tables = window.Tabulator.findTable(el) || [];
        } catch (_) {
          tables = [];
        }
        tables.forEach(function (tbl) {
          if (tbl && !seen.has(tbl)) {
            seen.add(tbl);
            try {
              tbl.destroy();
            } catch (_) {}
          }
        });
      }
      // Prevent HTMX same-ID attribute settling from stripping `.tabulator` off the newly mounted grid (FIND-035)
      if (detachIds && el.hasAttribute && el.hasAttribute("id")) {
        el.removeAttribute("id");
      }
    });
  }

  function ensureTabulatorClasses(container) {
    if (!container || !window.Tabulator || typeof window.Tabulator.findTable !== "function") return;
    const nodes = container.querySelectorAll ? container.querySelectorAll("[id^='grid-'], .tabulator") : [];
    nodes.forEach(function (el) {
      let tables = [];
      try {
        tables = window.Tabulator.findTable(el) || [];
      } catch (_) {
        tables = [];
      }
      tables.forEach(function (tbl) {
        if (tbl && tbl.element && !tbl.element.classList.contains("tabulator")) {
          tbl.element.classList.add("tabulator");
          try {
            tbl.redraw(true);
          } catch (_) {}
        }
      });
    });
  }

  let _tabulatorCustomFiltersRegistered = false;
  function ensureTabulatorCustomFilters() {
    if (_tabulatorCustomFiltersRegistered || !window.Tabulator || typeof window.Tabulator.extendModule !== "function") {
      return;
    }
    try {
      window.Tabulator.extendModule("filter", "filters", {
        not_like: function (headerValue, rowValue) {
          const needle = String(headerValue == null ? "" : headerValue).toLowerCase();
          const hay = String(rowValue == null ? "" : rowValue).toLowerCase();
          return hay.indexOf(needle) === -1;
        },
        is_null: function (_headerValue, rowValue) {
          return rowValue === null || rowValue === undefined || String(rowValue).trim() === "";
        },
        not_null: function (_headerValue, rowValue) {
          return rowValue !== null && rowValue !== undefined && String(rowValue).trim() !== "";
        },
        in_list: function (headerValue, rowValue) {
          let list = [];
          try {
            const parsed = typeof headerValue === "string" ? JSON.parse(headerValue) : headerValue;
            list = Array.isArray(parsed) ? parsed : [parsed];
          } catch (_) {
            list = headerValue != null ? [String(headerValue)] : [];
          }
          const isBlank = rowValue === null || rowValue === undefined || String(rowValue) === "";
          if (isBlank) return list.indexOf("__NULL__") !== -1;
          return list.indexOf(String(rowValue)) !== -1;
        },
      });
      _tabulatorCustomFiltersRegistered = true;
    } catch (_) {}
  }

  function dateFormatter(cell) {
    const raw = cell && typeof cell.getValue === "function" ? cell.getValue() : cell;
    if (raw === null || raw === undefined || raw === "") return "";
    const s = String(raw);
    if (/^\d{4}-\d{2}-\d{2}T00:00:00/.test(s)) return s.slice(0, 10);
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(s)) return s.slice(0, 10) + " " + s.slice(11, 16);
    return s;
  }

  function refreshTabulatorsIn(container) {
    if (!container || !window.Tabulator || typeof window.Tabulator.findTable !== "function") return;
    const seen = new Set();
    const nodes = container.querySelectorAll ? container.querySelectorAll(".tabulator, [id^='grid-']") : [];
    nodes.forEach(function (el) {
      let tables = [];
      try {
        tables = window.Tabulator.findTable(el) || [];
      } catch (_) {
        tables = [];
      }
      tables.forEach(function (tbl) {
        if (tbl && !seen.has(tbl)) {
          seen.add(tbl);
          try {
            if (typeof tbl.replaceData === "function") tbl.replaceData();
            else if (typeof tbl.redraw === "function") tbl.redraw(true);
          } catch (_) {}
        }
      });
    });
  }

  let globalDataEpoch = 0;

  function stripRichTextHtml(raw) {
    if (raw === null || raw === undefined) return "";
    const s = String(raw);
    if (!/<(?:div|font|p|br|span|strong|em|b|i|u)\b/i.test(s)) return s;
    try {
      const doc = new DOMParser().parseFromString(s, "text/html");
      return (doc && doc.body && doc.body.textContent ? doc.body.textContent : s)
        .replace(/\u00a0/g, " ")
        .replace(/\s+/g, " ")
        .trim();
    } catch (_) {
      return s.replace(/<[^>]+>/g, " ").replace(/&nbsp;/gi, " ").replace(/\s+/g, " ").trim();
    }
  }

  function richTextFormatter(cell) {
    const clean = stripRichTextHtml(cell.getValue());
    const span = document.createElement("span");
    span.textContent = clean;
    return span;
  }

  function mountTabulator(selector, options) {
    ensureTabulatorCustomFilters();
    let targetEl = selector;
    if (typeof selector === "string") {
      const ws = document.getElementById("mig-workspace");
      targetEl = (ws && ws.querySelector(selector)) || document.querySelector(selector);
    }
    const opts = Object.assign({}, options || {});
    if (Array.isArray(opts.columns)) {
      opts.columns = opts.columns.map(function (c) {
        if (c && c.formatter === "migDate") {
          return Object.assign({}, c, { formatter: dateFormatter });
        }
        if (c && c.formatter === "migRichText") {
          return Object.assign({}, c, { formatter: richTextFormatter });
        }
        if (c && c.formatter === "migOpenLink") {
          return Object.assign({}, c, {
            formatter: function () {
              return '<a href="javascript:void(0)" class="mig-open-link">Open</a>';
            },
          });
        }
        return c;
      });
    }
    let gridInst = null;
    if (
      Array.isArray(opts.columns) &&
      opts.migDisableRowSelect !== true &&
      !opts.columns.some(function (c) { return c && (c.field === "__mig_sel" || c.formatter === "rowSelection"); })
    ) {
      const selCol = {
        title: "",
        field: "__mig_sel",
        formatter: "rowSelection",
        titleFormatter: "rowSelection",
        titleFormatterParams: { rowRange: "active" },
        hozAlign: "center",
        headerHozAlign: "center",
        headerSort: false,
        resizable: false,
        frozen: true,
        width: 34,
        minWidth: 34,
        cssClass: "mig-row-sel-col",
        headerTooltip: "Select / deselect all visible records",
        cellClick: function (e, cell) {
          e.stopPropagation();
          const row = cell.getRow();
          if (!gridInst || !row) return;
          if (e.shiftKey && gridInst._migLastSelRow) {
            const allRows = gridInst.getRows("active") || [];
            const a = allRows.indexOf(gridInst._migLastSelRow);
            const b = allRows.indexOf(row);
            if (a >= 0 && b >= 0) {
              const lo = Math.min(a, b);
              const hi = Math.max(a, b);
              for (let i = lo; i <= hi; i++) allRows[i].select();
              gridInst._migLastSelRow = row;
              return;
            }
          }
          if (!(e.target && e.target.tagName === "INPUT")) {
            row.toggleSelect();
          }
          gridInst._migLastSelRow = row;
        },
      };
      opts.columns = [selCol].concat(opts.columns);
      if (opts.selectableRows === undefined) {
        opts.selectableRows = "highlight";
      }
    }
    if (opts.movableColumns === undefined) {
      opts.movableColumns = true;
    }
    const initialColDefsSnapshot = Array.isArray(opts.columns)
      ? opts.columns.map(function (c) { return Object.assign({}, c); })
      : [];
    if (!targetEl) {
      gridInst = new window.Tabulator(selector, opts);
      gridInst._migInitialColDefs = initialColDefsSnapshot;
      bindGridFocusTracking(gridInst);
      return gridInst;
    }
    if (window.Tabulator && typeof window.Tabulator.findTable === "function") {
      let existing = [];
      try {
        existing = window.Tabulator.findTable(targetEl) || [];
      } catch (_) {
        existing = [];
      }
      existing.forEach(function (tbl) {
        try {
          tbl.destroy();
        } catch (_) {}
      });
    }
    targetEl.innerHTML = "";
    gridInst = new window.Tabulator(targetEl, opts);
    gridInst._migInitialColDefs = initialColDefsSnapshot;
    bindGridFocusTracking(gridInst);
    bindColumnOperations(gridInst, targetEl);
    // Support Shift+Click contiguous range selection directly on rowSelection checkboxes
    if (opts.migDisableRowSelect !== true) {
      targetEl.addEventListener("click", function (ev) {
        const cb = ev.target && ev.target.closest && ev.target.closest('.mig-row-sel-col input[type="checkbox"]');
        if (!cb || cb.closest(".tabulator-header")) return;
        const rowEl = cb.closest(".tabulator-row");
        if (!rowEl || !gridInst) return;
        const allRows = gridInst.getRows("active") || [];
        const clickedRow = allRows.find(function (r) { return r.getElement && r.getElement() === rowEl; });
        if (!clickedRow) return;
        if (ev.shiftKey && gridInst._migLastSelRow) {
          const a = allRows.indexOf(gridInst._migLastSelRow);
          const b = allRows.indexOf(clickedRow);
          if (a >= 0 && b >= 0) {
            const lo = Math.min(a, b);
            const hi = Math.max(a, b);
            window.setTimeout(function () {
              for (let i = lo; i <= hi; i++) allRows[i].select();
            }, 0);
          }
        }
        gridInst._migLastSelRow = clickedRow;
      }, true);
    }
    window.setTimeout(syncCommandStates, 0);
    return gridInst;
  }

  /* ==========================================================================
   * MS Access-Style Document Tab Bar / Multi-Tab Workspace (FIND-037)
   * ========================================================================== */

  const KIND_BADGE = {
    tables: "T",
    queries: "Q",
    forms: "F",
    reports: "R",
    macros: "M",
    external_data: "E",
    relationships: "ER",
  };

  const KIND_LABEL = {
    tables: "Table",
    queries: "Query",
    forms: "Form",
    reports: "Report",
    macros: "Macro",
    external_data: "External Data",
    relationships: "Relationships",
  };

  let docTabsEnabled = false;
  let docTabs = [];
  let activeDocTabKey = null;
  let docMountPrefix = "";
  let baseAppTitle = "";

  function getDocWorkspace() {
    return document.querySelector("[data-mig-doc-workspace]");
  }

  function getActiveDocTab() {
    if (!activeDocTabKey) return null;
    for (let i = 0; i < docTabs.length; i++) {
      if (docTabs[i].key === activeDocTabKey) return docTabs[i];
    }
    return null;
  }

  function findDocTab(key) {
    for (let i = 0; i < docTabs.length; i++) {
      if (docTabs[i].key === key) return docTabs[i];
    }
    return null;
  }

  function findDocTabByPane(paneEl) {
    if (!paneEl) return null;
    for (let i = 0; i < docTabs.length; i++) {
      if (docTabs[i].paneEl === paneEl) return docTabs[i];
    }
    return null;
  }

  function parseUrlParts(rawUrl) {
    try {
      const u = new URL(rawUrl, window.location.origin);
      return { pathname: u.pathname, search: u.search, full: u.pathname + u.search };
    } catch (_) {
      const s = String(rawUrl || "/");
      const qIdx = s.indexOf("?");
      return {
        pathname: qIdx >= 0 ? s.slice(0, qIdx) : s,
        search: qIdx >= 0 ? s.slice(qIdx) : "",
        full: s,
      };
    }
  }

  function titleCaseSlug(slug) {
    return String(slug || "")
      .replace(/[_-]+/g, " ")
      .replace(/\b\w/g, function (c) {
        return c.toUpperCase();
      })
      .trim();
  }

  function lookupNavLabel(key, pathname) {
    const links = document.querySelectorAll("[data-mig-nav-link]");
    for (let i = 0; i < links.length; i++) {
      const lk = links[i];
      if (key && lk.getAttribute("data-tab-key") === key) {
        return (lk.textContent || "").trim();
      }
      if (pathname && lk.getAttribute("href") === pathname) {
        return (lk.textContent || "").trim();
      }
    }
    return "";
  }

  function deriveTabMeta(rawUrl, explicit) {
    const exp = explicit || {};
    const parts = parseUrlParts(rawUrl || window.location.pathname + window.location.search);
    let relPath = parts.pathname;
    if (docMountPrefix && relPath.indexOf(docMountPrefix) === 0) {
      relPath = relPath.slice(docMountPrefix.length) || "/";
    }

    let kind = exp.kind || "";
    let key = exp.key || "";
    let fallbackLabel = "";

    const objMatch = relPath.match(/^\/(tables|queries|forms|reports|macros)\/([^/?#]+)/);
    if (objMatch) {
      kind = kind || objMatch[1];
      const slug = decodeURIComponent(objMatch[2]);
      key = key || (kind + ":" + slug);
      fallbackLabel = titleCaseSlug(slug);
    } else if (/^\/relationships(\/|$)/.test(relPath)) {
      kind = kind || "relationships";
      key = key || "relationships:schema";
      fallbackLabel = "Relationships";
    } else if (/^\/external-data(\/|$)/.test(relPath)) {
      kind = kind || "external_data";
      const sub = relPath.replace(/^\/external-data\/?/, "") || "wizard";
      key = key || ("external_data:" + sub);
      fallbackLabel = "External Data";
    } else {
      kind = kind || "forms";
      key = key || ("url:" + parts.pathname);
      fallbackLabel = baseAppTitle || "Workspace";
    }

    const navLabel = lookupNavLabel(key, parts.pathname);
    const label = (exp.label && String(exp.label).trim()) || navLabel || fallbackLabel || key;
    return { key: key, url: parts.full, label: label, kind: kind };
  }

  function storageKey() {
    return "mig_doc_tabs:" + (docMountPrefix || "default");
  }

  function saveDocTabs() {
    if (!docTabsEnabled) return;
    try {
      const payload = {
        activeKey: activeDocTabKey,
        tabs: docTabs.map(function (t) {
          return { key: t.key, url: t.url, label: t.label, kind: t.kind };
        }),
      };
      window.sessionStorage.setItem(storageKey(), JSON.stringify(payload));
    } catch (_) {}
  }

  function loadSavedDocTabs() {
    try {
      const raw = window.sessionStorage.getItem(storageKey());
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.tabs)) return parsed;
    } catch (_) {}
    return null;
  }

  function redrawTabulatorsIn(container) {
    if (!container || !window.Tabulator || typeof window.Tabulator.findTable !== "function") return;
    window.requestAnimationFrame(function () {
      const seen = new Set();
      container.querySelectorAll(".tabulator, [id^='grid-']").forEach(function (el) {
        let tables = [];
        try {
          tables = window.Tabulator.findTable(el) || [];
        } catch (_) {
          tables = [];
        }
        tables.forEach(function (tbl) {
          if (tbl && !seen.has(tbl)) {
            seen.add(tbl);
            try {
              tbl.redraw(true);
            } catch (_) {}
          }
        });
      });
    });
  }

  function loadTabIntoPane(tab) {
    if (!tab || !tab.paneEl) return;
    if (!tab.loaded && tab.paneEl.innerHTML.trim() === "") {
      tab.paneEl.innerHTML = '<div class="mig-doc-loading">Loading ' + escapeHtml(tab.label) + '&hellip;</div>';
    }
    tab.loaded = true;
    if (window.htmx && typeof window.htmx.ajax === "function") {
      window.htmx.ajax("GET", tab.url, { target: tab.paneEl, swap: "innerHTML" });
    } else {
      window.location.href = tab.url;
    }
  }

  function renderDocTabBar() {
    if (!docTabsEnabled) return;
    const listEl = document.querySelector("[data-mig-doc-tabs-list]");
    const closeOthersBtn = document.querySelector("[data-mig-close-other-tabs]");
    if (!listEl) return;

    listEl.innerHTML = "";
    docTabs.forEach(function (tab) {
      const isActive = tab.key === activeDocTabKey;
      const pill = document.createElement("div");
      pill.className = "mig-doc-tab" + (isActive ? " is-active" : "");
      pill.setAttribute("role", "tab");
      pill.setAttribute("aria-selected", isActive ? "true" : "false");
      pill.setAttribute("tabindex", isActive ? "0" : "-1");
      pill.setAttribute("data-doc-tab-key", tab.key);
      pill.title = (KIND_LABEL[tab.kind] || "Object") + ": " + tab.label;

      const badge = document.createElement("span");
      badge.className = "mig-doc-tab-badge";
      badge.setAttribute("data-kind", tab.kind);
      badge.textContent = KIND_BADGE[tab.kind] || "O";
      pill.appendChild(badge);

      const lbl = document.createElement("span");
      lbl.className = "mig-doc-tab-label";
      lbl.textContent = tab.label;
      pill.appendChild(lbl);

      if (tab.dirty) {
        const dot = document.createElement("span");
        dot.className = "mig-doc-tab-dirty";
        dot.title = "Unsaved changes";
        pill.appendChild(dot);
      }

      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.className = "mig-doc-tab-close";
      closeBtn.setAttribute("aria-label", "Close " + tab.label);
      closeBtn.title = "Close " + tab.label;
      closeBtn.innerHTML = "&times;";
      closeBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        closeDocTab(tab.key);
      });
      pill.appendChild(closeBtn);

      pill.addEventListener("click", function () {
        activateDocTab(tab.key, { pushHistory: true });
      });
      pill.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          activateDocTab(tab.key, { pushHistory: true });
        }
      });
      pill.addEventListener("auxclick", function (ev) {
        if (ev.button === 1) {
          ev.preventDefault();
          closeDocTab(tab.key);
        }
      });

      listEl.appendChild(pill);
      if (isActive && typeof pill.scrollIntoView === "function") {
        pill.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
    });

    if (closeOthersBtn) {
      closeOthersBtn.hidden = docTabs.length < 2;
    }
  }

  function activateDocTab(key, opts) {
    const options = opts || {};
    const tab = findDocTab(key);
    if (!tab) return null;

    activeDocTabKey = tab.key;
    docTabs.forEach(function (t) {
      const show = t.key === tab.key;
      if (show) {
        t.paneEl.id = "mig-workspace";
        t.paneEl.hidden = false;
        t.paneEl.style.display = "";
        t.paneEl.classList.add("is-active");
      } else {
        if (t.paneEl.id === "mig-workspace") {
          t.paneEl.removeAttribute("id");
        }
        t.paneEl.hidden = true;
        t.paneEl.style.display = "none";
        t.paneEl.classList.remove("is-active");
      }
    });

    const emptyEl = document.querySelector("[data-mig-doc-empty]");
    if (emptyEl) {
      emptyEl.hidden = true;
      emptyEl.style.display = "none";
    }

    if (!tab.loaded) {
      loadTabIntoPane(tab);
      tab.dataEpoch = globalDataEpoch;
    } else if ((tab.dataEpoch || 0) < globalDataEpoch) {
      tab.dataEpoch = globalDataEpoch;
      refreshTabulatorsIn(tab.paneEl);
      redrawTabulatorsIn(tab.paneEl);
    } else {
      redrawTabulatorsIn(tab.paneEl);
    }

    if (baseAppTitle) {
      document.title = tab.label + " — " + baseAppTitle;
    }
    if (options.pushHistory !== false) {
      const curFull = window.location.pathname + window.location.search;
      if (curFull !== tab.url) {
        window.history.pushState({ migDocTabKey: tab.key, migUrl: tab.url }, "", tab.url);
      }
    }

    renderDocTabBar();
    syncActiveNavLink();
    syncCommandStates();
    saveDocTabs();
    return tab;
  }

  function openDocTab(spec) {
    const s = spec || {};
    const url = s.url || (window.location.pathname + window.location.search);
    if (!docTabsEnabled) {
      if (window.htmx && typeof window.htmx.ajax === "function") {
        window.htmx.ajax("GET", url, { target: "#mig-workspace", swap: "innerHTML" });
        if (s.pushHistory !== false) {
          window.history.pushState({}, "", url);
        }
      } else {
        window.location.href = url;
      }
      return null;
    }

    const meta = deriveTabMeta(url, s);
    const existing = findDocTab(meta.key);
    if (existing) {
      const urlChanged = existing.url !== meta.url;
      if ((urlChanged || s.forceReload) && existing.dirty && !s.force) {
        if (!window.confirm("'" + existing.label + "' has unsaved changes. Reload it?")) {
          activateDocTab(existing.key, { pushHistory: s.pushHistory !== false });
          return existing;
        }
      }
      if (urlChanged) {
        existing.url = meta.url;
      }
      if (s.label && !existing.loaded) {
        existing.label = meta.label;
      }
      activateDocTab(existing.key, { pushHistory: s.pushHistory !== false });
      if (urlChanged || s.forceReload) {
        existing.dirty = false;
        loadTabIntoPane(existing);
        renderDocTabBar();
        saveDocTabs();
      }
      return existing;
    }

    const panesEl = document.querySelector("[data-mig-doc-panes]");
    if (!panesEl) {
      window.location.href = meta.url;
      return null;
    }
    const paneEl = document.createElement("section");
    paneEl.className = "mig-workspace mig-doc-pane";
    paneEl.setAttribute("data-mig-doc-pane", "");
    paneEl.hidden = true;
    paneEl.style.display = "none";
    const emptyEl = panesEl.querySelector("[data-mig-doc-empty]");
    if (emptyEl) {
      panesEl.insertBefore(paneEl, emptyEl);
    } else {
      panesEl.appendChild(paneEl);
    }

    const newTab = {
      key: meta.key,
      url: meta.url,
      label: meta.label,
      kind: meta.kind,
      paneEl: paneEl,
      loaded: false,
      dirty: false,
    };
    docTabs.push(newTab);
    activateDocTab(newTab.key, { pushHistory: s.pushHistory !== false });
    return newTab;
  }

  function closeDocTab(key, opts) {
    const options = opts || {};
    const idx = docTabs.findIndex(function (t) {
      return t.key === key;
    });
    if (idx === -1) return false;
    const tab = docTabs[idx];
    if (tab.dirty && !options.force) {
      if (!window.confirm("'" + tab.label + "' has unsaved changes. Close this tab anyway?")) {
        return false;
      }
    }

    const wasActive = tab.key === activeDocTabKey;
    destroyTabulatorsIn(tab.paneEl, false);
    if (tab.paneEl && tab.paneEl.parentNode) {
      tab.paneEl.parentNode.removeChild(tab.paneEl);
    }
    docTabs.splice(idx, 1);

    if (options.fallbackKey && findDocTab(options.fallbackKey)) {
      activateDocTab(options.fallbackKey, { pushHistory: true });
      return true;
    }
    if (options.fallbackUrl) {
      openDocTab({
        key: options.fallbackKey || undefined,
        url: options.fallbackUrl,
        kind: options.fallbackKind || undefined,
        pushHistory: true,
      });
      return true;
    }
    if (wasActive) {
      if (docTabs.length > 0) {
        const nextIdx = Math.min(idx, docTabs.length - 1);
        activateDocTab(docTabs[nextIdx].key, { pushHistory: true });
      } else {
        activeDocTabKey = null;
        const emptyEl = document.querySelector("[data-mig-doc-empty]");
        if (emptyEl) {
          emptyEl.hidden = false;
          emptyEl.style.display = "";
        }
        renderDocTabBar();
        syncActiveNavLink();
        syncCommandStates();
        saveDocTabs();
      }
    } else {
      renderDocTabBar();
      saveDocTabs();
    }
    return true;
  }

  function closeActiveDocTab(opts) {
    const options = opts || {};
    if (!docTabsEnabled) {
      if (options.fallbackUrl) {
        if (window.htmx && typeof window.htmx.ajax === "function") {
          window.htmx.ajax("GET", options.fallbackUrl, { target: "#mig-workspace", swap: "innerHTML" });
          window.history.pushState({}, "", options.fallbackUrl);
        } else {
          window.location.href = options.fallbackUrl;
        }
      }
      return;
    }
    if (activeDocTabKey) {
      closeDocTab(activeDocTabKey, options);
    } else if (options.fallbackUrl) {
      openDocTab({
        key: options.fallbackKey || undefined,
        url: options.fallbackUrl,
        kind: options.fallbackKind || undefined,
      });
    }
  }

  function closeOtherDocTabs() {
    if (!docTabsEnabled || docTabs.length < 2) return;
    const toClose = docTabs
      .filter(function (t) {
        return t.key !== activeDocTabKey;
      })
      .map(function (t) {
        return t.key;
      });
    for (let i = 0; i < toClose.length; i++) {
      closeDocTab(toClose[i]);
    }
  }

  function navigateActiveDocTab(url) {
    const parts = parseUrlParts(url);
    const active = getActiveDocTab();
    if (docTabsEnabled && active) {
      if (active.dirty && !window.confirm("'" + active.label + "' has unsaved changes. Navigate anyway?")) {
        return;
      }
      active.url = parts.full;
      active.dirty = false;
      loadTabIntoPane(active);
      window.history.pushState({ migDocTabKey: active.key, migUrl: active.url }, "", active.url);
      renderDocTabBar();
      saveDocTabs();
      return;
    }
    if (window.htmx && typeof window.htmx.ajax === "function") {
      window.htmx.ajax("GET", parts.full, { target: "#mig-workspace", swap: "innerHTML" });
      window.history.pushState({}, "", parts.full);
    } else {
      window.location.href = parts.full;
    }
  }

  function initDocTabs() {
    const wsCol = getDocWorkspace();
    if (!wsCol) return;
    docTabsEnabled = wsCol.getAttribute("data-mig-doc-tabs-enabled") === "true";
    docMountPrefix = wsCol.getAttribute("data-mig-mount-prefix") || "";
    const brandEl = document.querySelector(".mig-brand");
    baseAppTitle = brandEl ? (brandEl.textContent || "").trim() : "";
    if (!docTabsEnabled) return;

    const initialPane = wsCol.querySelector("[data-mig-doc-pane]");
    const panesEl = wsCol.querySelector("[data-mig-doc-panes]");
    if (!initialPane || !panesEl) return;

    const curUrl = window.location.pathname + window.location.search;
    const titleEl = initialPane.querySelector(".mig-page-title");
    const initMeta = deriveTabMeta(curUrl, {
      label: titleEl ? (titleEl.textContent || "").trim() : "",
    });

    const initialTab = {
      key: initMeta.key,
      url: initMeta.url,
      label: initMeta.label,
      kind: initMeta.kind,
      paneEl: initialPane,
      loaded: true,
      dirty: false,
    };

    const saved = loadSavedDocTabs();
    const emptyEl = panesEl.querySelector("[data-mig-doc-empty]");
    let insertedInitial = false;
    docTabs = [];

    if (saved && Array.isArray(saved.tabs)) {
      saved.tabs.forEach(function (st) {
        if (!st || !st.key || !st.url) return;
        if (st.key === initialTab.key) {
          if (!insertedInitial) {
            docTabs.push(initialTab);
            insertedInitial = true;
          }
          return;
        }
        if (findDocTab(st.key)) return;
        const bgPane = document.createElement("section");
        bgPane.className = "mig-workspace mig-doc-pane";
        bgPane.setAttribute("data-mig-doc-pane", "");
        bgPane.hidden = true;
        bgPane.style.display = "none";
        if (emptyEl) {
          panesEl.insertBefore(bgPane, emptyEl);
        } else {
          panesEl.appendChild(bgPane);
        }
        docTabs.push({
          key: st.key,
          url: st.url,
          label: st.label || titleCaseSlug(st.key.split(":")[1] || st.key),
          kind: st.kind || "forms",
          paneEl: bgPane,
          loaded: false,
          dirty: false,
        });
      });
    }

    if (!insertedInitial) {
      docTabs.push(initialTab);
    }

    activeDocTabKey = initialTab.key;
    window.history.replaceState({ migDocTabKey: initialTab.key, migUrl: initialTab.url }, "", initialTab.url);
    renderDocTabBar();
    saveDocTabs();
  }

  document.addEventListener(
    "click",
    function (ev) {
      if (!docTabsEnabled || ev.defaultPrevented) return;
      if (ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
      const target = ev.target && ev.target.closest ? ev.target : null;
      if (!target) return;

      const closeTrigger = target.closest("[data-mig-doc-close-tab]");
      if (closeTrigger) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
        const saveFormId = closeTrigger.getAttribute("data-mig-save-close-form") || "";
        const closeOpts = {
          fallbackUrl: closeTrigger.getAttribute("href") || closeTrigger.getAttribute("data-close-target-url") || "",
          fallbackKey: closeTrigger.getAttribute("data-close-target-key") || "",
          fallbackKind: closeTrigger.getAttribute("data-close-target-kind") || "",
        };
        if (saveFormId) {
          saveAndCloseDocTab(saveFormId, closeOpts);
        } else {
          closeActiveDocTab(closeOpts);
        }
        return;
      }

      const openTrigger = target.closest("[data-mig-doc-tab-trigger]");
      if (openTrigger) {
        const href = openTrigger.getAttribute("href") || openTrigger.getAttribute("hx-get") || "";
        if (!href || href === "#") return;
        const extMenu = openTrigger.closest("details[data-mig-ext-menu]");
        if (extMenu) extMenu.open = false;
        ev.preventDefault();
        ev.stopImmediatePropagation();
        openDocTab({
          url: href,
          key: openTrigger.getAttribute("data-tab-key") || undefined,
          label: openTrigger.getAttribute("data-tab-label") || undefined,
          kind: openTrigger.getAttribute("data-tab-kind") || undefined,
          forceReload: openTrigger.getAttribute("data-tab-force-reload") === "true",
          pushHistory: true,
        });
      }
    },
    true
  );

  function markPaneDirtyFromEvent(ev) {
    if (!docTabsEnabled || !ev.target || !ev.target.closest) return;
    if (ev.target.closest('[data-mig-ignore-dirty="true"]')) return;
    const form = ev.target.closest('form[id^="bound-form-"]');
    if (!form) return;
    const pane = form.closest("[data-mig-doc-pane]");
    const tab = findDocTabByPane(pane);
    if (tab && !tab.dirty) {
      tab.dirty = true;
      renderDocTabBar();
    }
  }

  document.addEventListener("input", markPaneDirtyFromEvent);
  document.addEventListener("change", markPaneDirtyFromEvent);

  window.addEventListener("popstate", function (ev) {
    if (!docTabsEnabled) return;
    const curUrl = window.location.pathname + window.location.search;
    const stKey = ev.state && ev.state.migDocTabKey;
    openDocTab({ url: curUrl, key: stKey || undefined, pushHistory: false });
  });

  document.addEventListener("toast", function (ev) {
    showToast(ev.detail && ev.detail.value !== undefined ? ev.detail.value : ev.detail);
  });

  document.addEventListener("htmx:beforeSwap", function (ev) {
    if (ev.detail && ev.detail.shouldSwap === false) return;
    const target = ev.detail && ev.detail.target;
    if (target) {
      destroyTabulatorsIn(target, true);
    }
  });
  document.addEventListener("htmx:afterSettle", function (ev) {
    const target = ev.detail && ev.detail.target;
    if (target) {
      ensureTabulatorClasses(target);
    }
    syncCommandStates();
  });
  document.addEventListener("htmx:pushedIntoHistory", syncActiveNavLink);
  document.addEventListener("htmx:afterSwap", function (ev) {
    const target = ev.detail && ev.detail.target;
    if (docTabsEnabled && target && target.hasAttribute && target.hasAttribute("data-mig-doc-pane")) {
      const tab = findDocTabByPane(target);
      if (tab) {
        const titleEl = target.querySelector(".mig-page-title");
        if (titleEl && (titleEl.textContent || "").trim()) {
          tab.label = (titleEl.textContent || "").trim();
        }
        const status = ev.detail && ev.detail.xhr ? ev.detail.xhr.status : 200;
        const reqVerb = (ev.detail && ev.detail.requestConfig && ev.detail.requestConfig.verb || "").toLowerCase();
        if (status < 400) {
          tab.dirty = false;
          if (reqVerb === "post" || reqVerb === "patch" || reqVerb === "delete") {
            globalDataEpoch += 1;
            tab.dataEpoch = globalDataEpoch;
          }
        }
        const respUrl = ev.detail && ev.detail.xhr && ev.detail.xhr.responseURL;
        if (reqVerb === "get" && respUrl) {
          const parsed = parseUrlParts(respUrl);
          const derived = deriveTabMeta(parsed.full);
          if (derived.key === tab.key) {
            tab.url = parsed.full;
          }
        }
        if (tab.key === activeDocTabKey && baseAppTitle) {
          document.title = tab.label + " — " + baseAppTitle;
        }
        renderDocTabBar();
        saveDocTabs();
      }
      applyStoredZoom();
    }
    syncActiveNavLink();
  });
  document.addEventListener("htmx:beforeSwap", function (ev) {
    const xhr = ev.detail && ev.detail.xhr;
    if (!xhr) return;
    const status = xhr.status;
    const ctype = (xhr.getResponseHeader && xhr.getResponseHeader("content-type")) || "";
    if ((status === 422 || status === 409) && ctype.toLowerCase().indexOf("text/html") !== -1) {
      ev.detail.shouldSwap = true;
      ev.detail.isError = false;
    }
  });
  document.addEventListener("htmx:responseError", function (ev) {
    const target = ev.detail && ev.detail.target;
    const xhr = ev.detail && ev.detail.xhr;
    const status = xhr ? xhr.status : "Error";
    const ctype = (xhr && xhr.getResponseHeader && xhr.getResponseHeader("content-type")) || "";
    if ((status === 422 || status === 409) && ctype.toLowerCase().indexOf("text/html") !== -1) {
      return;
    }
    if (docTabsEnabled && target && target.hasAttribute && target.hasAttribute("data-mig-doc-pane")) {
      const tab = findDocTabByPane(target);
      target.innerHTML =
        '<div class="mig-alert mig-alert-danger"><strong>Could not load tab (' +
        escapeHtml(status) +
        ')</strong><p style="margin:0.25rem 0 0;">Please try reloading or close this tab.</p></div>';
      if (tab) {
        tab.loaded = false;
      }
    }
  });

  function activateTab(tabBtn) {
    if (!tabBtn) return;
    const group = tabBtn.closest("[data-mig-tab-group]");
    if (!group) return;
    const targetId = tabBtn.getAttribute("data-mig-tab-target");
    if (!targetId) return;
    group.querySelectorAll("[data-mig-tab-target]").forEach(function (btn) {
      const active = btn === tabBtn;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    group.querySelectorAll("[data-mig-tab-panel]").forEach(function (panel) {
      const show = panel.getAttribute("data-mig-tab-panel") === targetId;
      panel.hidden = !show;
      panel.style.display = show ? "" : "none";
      if (show && window.Tabulator) {
        panel.querySelectorAll(".tabulator").forEach(function (gridEl) {
          const inst = window.Tabulator.findTable(gridEl);
          if (inst && inst[0]) inst[0].redraw(true);
        });
      }
    });
  }

  function toggleExternalFormatOptions(wizardKind, fmt) {
    const attr = wizardKind === "import" ? "data-ext-imp-opt" : "data-ext-exp-opt";
    document.querySelectorAll("[" + attr + "]").forEach(function (el) {
      const allowed = (el.getAttribute(attr) || "").split(/\s+/);
      const show = allowed.indexOf(fmt) !== -1;
      el.hidden = !show;
      el.style.display = show ? "" : "none";
    });
  }

  function syncExportObjectSelect(objType) {
    const sel = document.getElementById("ext-exp-obj-slug");
    if (!sel) return;
    let firstMatch = null;
    sel.querySelectorAll("optgroup[data-obj-group]").forEach(function (grp) {
      const match = grp.getAttribute("data-obj-group") === objType;
      grp.hidden = !match;
      grp.disabled = !match;
      if (match && !firstMatch) {
        firstMatch = grp.querySelector("option");
      }
    });
    if (firstMatch) {
      sel.value = firstMatch.value;
    }
  }

  async function downloadWizardSpec(kind, appSlug) {
    const formId = kind === "import" ? "ext-import-form" : "ext-export-form";
    const form = document.getElementById(formId);
    if (!form) return;
    const fd = new FormData(form);
    const fmt = String(fd.get("format") || "excel");
    const objSlug = String(fd.get("table_slug") || fd.get("object_slug") || "");
    const objType = String(fd.get("object_type") || "table");
    const name = String(fd.get("spec_name") || (objSlug + "_" + fmt + "_" + kind)).trim();
    const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "saved_spec";
    const spec = {
      spec_version: "1.0",
      kind: kind,
      slug: slug,
      name: name,
      app_slug: appSlug,
      object_type: objType,
      object_slug: objSlug,
      format: fmt,
      options: {
        delimiter: String(fd.get("delimiter") || ","),
        encoding: String(fd.get("encoding") || "utf-8-sig"),
        mode: String(fd.get("mode") || "append"),
        orientation: String(fd.get("orientation") || "landscape"),
      },
    };
    const filename = slug + "." + kind + ".json";
    const jsonText = JSON.stringify(spec, null, 2) + "\n";

    if (typeof window.showSaveFilePicker === "function") {
      try {
        const handle = await window.showSaveFilePicker({
          suggestedName: filename,
          types: [{ description: "External Data Spec JSON", accept: { "application/json": [".json"] } }],
        });
        const writable = await handle.createWritable();
        await writable.write(jsonText);
        await writable.close();
        showToast({ message: "Saved " + filename + " to your PC folder.", level: "success" });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    const blob = new Blob([jsonText], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast({ message: "Downloaded " + filename, level: "success" });
  }

  async function pickLocalSpecFolder(kind, mountPrefix) {
    const box = document.getElementById("mig-pc-folder-specs");
    if (!box) return;
    if (typeof window.showDirectoryPicker !== "function") {
      box.textContent = "Your browser does not support File System Access API (showDirectoryPicker). Use the Upload / Download .json buttons instead.";
      return;
    }
    try {
      const dirHandle = await window.showDirectoryPicker({ mode: "read" });
      const suffix = kind === "imports" ? ".import.json" : ".export.json";
      const found = [];
      for await (const [fname, entry] of dirHandle.entries()) {
        if (entry.kind === "file" && fname.endsWith(suffix)) {
          const file = await entry.getFile();
          try {
            const parsed = JSON.parse(await file.text());
            found.push({ fname: fname, spec: parsed });
          } catch (_) {}
        }
      }
      if (!found.length) {
        box.textContent = "Connected folder '" + dirHandle.name + "' — no *" + suffix + " files found yet.";
        return;
      }
      const listHtml = found
        .map(function (it) {
          const sp = it.spec;
          const targetPath = kind === "imports"
            ? mountPrefix + "/external-data/import?format=" + encodeURIComponent(sp.format || "excel") + "&table=" + encodeURIComponent(sp.object_slug || "")
            : mountPrefix + "/external-data/export?format=" + encodeURIComponent(sp.format || "excel") + "&object_type=" + encodeURIComponent(sp.object_type || "table") + "&object_slug=" + encodeURIComponent(sp.object_slug || "");
          return '<div style="display:flex;justify-content:space-between;align-items:center;padding:0.35rem 0;border-bottom:1px solid var(--mig-border-subtle);">' +
            '<span><strong>' + (sp.name || it.fname) + '</strong> <small>(' + (sp.object_slug || "") + ' &middot; ' + String(sp.format || "").toUpperCase() + ')</small></span>' +
            '<a class="mig-btn mig-btn-primary" href="' + targetPath + '">Open in Wizard</a></div>';
        })
        .join("");
      box.innerHTML = '<div style="margin-bottom:0.35rem;font-weight:600;">Connected PC Folder: ' + dirHandle.name + '</div>' + listHtml;
    } catch (err) {
      if (!err || err.name !== "AbortError") {
        box.textContent = "Could not open local folder: " + (err ? err.message : "unknown error");
      }
    }
  }

  document.addEventListener("click", function (ev) {
    document.querySelectorAll("details[data-mig-ext-menu][open]").forEach(function (menu) {
      if (!menu.contains(ev.target)) {
        menu.open = false;
      }
    });
  });

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function dateEditor(cell, onRendered, success, cancel) {
    const raw = cell.getValue();
    const initVal = raw ? String(raw).slice(0, 10) : "";
    const input = document.createElement("input");
    input.type = "date";
    input.value = /^\d{4}-\d{2}-\d{2}$/.test(initVal) ? initVal : "";
    input.style.width = "100%";
    input.style.height = "100%";
    input.style.boxSizing = "border-box";
    input.style.padding = "2px 4px";
    input.style.margin = "0";
    let committed = false;
    function commit() {
      if (committed) return;
      committed = true;
      success(input.value ? input.value : null);
    }
    onRendered(function () {
      input.focus();
    });
    input.addEventListener("change", commit);
    input.addEventListener("blur", commit);
    input.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") {
        ev.preventDefault();
        commit();
      } else if (ev.key === "Escape") {
        committed = true;
        cancel();
      }
    });
    return input;
  }

  function renderCreateModalFields(fieldDefs) {
    return (fieldDefs || []).map(function (f) {
      const name = escapeHtml(f.field);
      const label = escapeHtml(f.title || f.field);
      const reqAttr = f.nullable === false ? " required" : "";
      const reqMark = f.nullable === false ? '<span class="mig-required">*</span>' : "";
      const hasDef = f.default_value !== undefined && f.default_value !== null && f.default_value !== "";
      const defStr = hasDef ? String(f.default_value) : "";
      const valAttr = hasDef ? ' value="' + escapeHtml(defStr) + '"' : "";
      let controlHtml = "";
      if (f.boolean_neg1_to_1) {
        const blankOpt = f.nullable === false ? "" : '<option value="">-- Select --</option>';
        const sel0 = defStr === "0" ? " selected" : "";
        const sel1 = defStr === "1" ? " selected" : "";
        controlHtml =
          '<select name="' + name + '"' + reqAttr + '>' +
          blankOpt +
          '<option value="0"' + sel0 + '>No</option>' +
          '<option value="1"' + sel1 + '>Yes</option>' +
          '</select>';
      } else if (f.py_type === "str" && Array.isArray(f.value_list) && f.value_list.length > 0) {
        const opts = ['<option value="">-- Select --</option>'].concat(
          f.value_list.map(function (v) {
            const ev = escapeHtml(v);
            const sel = hasDef && String(v) === defStr ? " selected" : "";
            return '<option value="' + ev + '"' + sel + '>' + ev + '</option>';
          })
        ).join("");
        controlHtml = '<select name="' + name + '"' + reqAttr + '>' + opts + '</select>';
      } else if (f.py_type === "date" || f.py_type === "datetime") {
        controlHtml = '<input type="date" name="' + name + '"' + valAttr + reqAttr + '>';
      } else if (f.py_type === "int") {
        controlHtml = '<input type="number" step="1" name="' + name + '"' + valAttr + reqAttr + '>';
      } else if (f.py_type === "Decimal" || f.py_type === "float") {
        controlHtml = '<input type="number" step="any" name="' + name + '"' + valAttr + reqAttr + '>';
      } else {
        controlHtml = '<input type="text" name="' + name + '"' + valAttr + reqAttr + '>';
      }
      return '<div class="mig-field"><label>' + label + reqMark + '</label>' + controlHtml + '</div>';
    }).join("");
  }

  async function saveAndCloseDocTab(formId, fallbackOpts) {
    const ws = document.getElementById("mig-workspace");
    const form = (ws && ws.querySelector("#" + formId)) || document.getElementById(formId);
    const activeTab = getActiveDocTab();
    const shouldSave =
      !!form &&
      ((activeTab && activeTab.dirty) || form.getAttribute("data-autosave-on-close") === "true");

    if (shouldSave && form) {
      const actionUrl = form.getAttribute("action") || window.location.pathname;
      const fd = new FormData(form);
      try {
        const res = await fetch(actionUrl, {
          method: "POST",
          body: fd,
          headers: { "HX-Request": "true" },
          credentials: "same-origin",
        });
        if (!res.ok) {
          const errHtml = await res.text();
          if (ws) {
            destroyTabulatorsIn(ws, true);
            ws.innerHTML = errHtml;
            if (window.htmx && typeof window.htmx.process === "function") {
              window.htmx.process(ws);
            }
          }
          showToast({ message: "Please fix validation errors before closing.", level: "warning" });
          return false;
        }
        if (activeTab) {
          activeTab.dirty = false;
          globalDataEpoch += 1;
          activeTab.dataEpoch = globalDataEpoch;
        }
        showToast({ message: "Saved", level: "success" });
      } catch (_) {
        showToast({ message: "Save failed — please try again.", level: "error" });
        return false;
      }
    }
    closeActiveDocTab(Object.assign({}, fallbackOpts || {}, { force: true }));
    return true;
  }

  function closeColumnChooser() {
    document.querySelectorAll(".mig-col-chooser-popover").forEach(function (el) {
      el.remove();
    });
  }

  function toggleColumnChooser(triggerEl, gridSelector) {
    const existing = document.querySelector(".mig-col-chooser-popover");
    if (existing) {
      const sameTrigger = !!(triggerEl && triggerEl.id && existing.getAttribute("data-trigger-id") === triggerEl.id);
      closeColumnChooser();
      if (sameTrigger) return;
    }
    const ws = document.getElementById("mig-workspace");
    const gridEl = (ws && ws.querySelector(gridSelector)) || document.querySelector(gridSelector);
    if (!gridEl || !window.Tabulator || typeof window.Tabulator.findTable !== "function") {
      showToast({ message: "No active datasheet grid to configure.", level: "info" });
      return;
    }
    const tables = window.Tabulator.findTable(gridEl) || [];
    const grid = tables[0];
    if (!grid) return;

    const pop = document.createElement("div");
    pop.className = "mig-col-chooser-popover";
    if (triggerEl && triggerEl.id) pop.setAttribute("data-trigger-id", triggerEl.id);
    const rect = triggerEl ? triggerEl.getBoundingClientRect() : { left: 100, bottom: 120 };
    pop.style.left = Math.max(8, Math.min(window.innerWidth - 230, rect.left)) + "px";
    pop.style.top = Math.min(window.innerHeight - 160, rect.bottom + 4) + "px";

    const title = document.createElement("div");
    title.className = "mig-col-chooser-title";
    title.textContent = "Show / Hide Fields";
    pop.appendChild(title);

    grid.getColumns().forEach(function (col) {
      const def = col.getDefinition ? col.getDefinition() : {};
      if (!def.field || def.field === "__mig_sel") return;
      const lbl = document.createElement("label");
      lbl.className = "mig-col-chooser-item";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = col.isVisible();
      cb.addEventListener("change", function () {
        if (cb.checked) col.show();
        else col.hide();
      });
      const txt = document.createElement("span");
      txt.textContent = def.title || def.field;
      lbl.appendChild(cb);
      lbl.appendChild(txt);
      pop.appendChild(lbl);
    });
    document.body.appendChild(pop);
  }

  function applyListHeaderControls(gridSelector, apiUrl) {
    const ws = document.getElementById("mig-workspace");
    if (!ws || !window.Tabulator || typeof window.Tabulator.findTable !== "function") return;
    const gridEl = ws.querySelector(gridSelector);
    if (!gridEl) return;
    const grid = (window.Tabulator.findTable(gridEl) || [])[0];
    if (!grid) return;
    const scopeEl = (gridEl.closest && gridEl.closest(".mig-doc-pane")) || ws;
    const searchInput = scopeEl.querySelector('[data-acc-header-role="search_box"]');
    const params = {};
    if (searchInput && searchInput.value.trim()) {
      params.q = searchInput.value.trim();
    }
    grid.setData(apiUrl, params);
  }

  document.addEventListener("keydown", function (ev) {
    if ((ev.ctrlKey || ev.metaKey) && (ev.key === "s" || ev.key === "S")) {
      const ws = document.getElementById("mig-workspace");
      const form = ws && ws.querySelector('form[id^="bound-form-"]');
      if (form && form.getAttribute("data-can-edit") === "true") {
        ev.preventDefault();
        if (typeof form.requestSubmit === "function") {
          form.requestSubmit();
        } else {
          form.submit();
        }
      }
    }
  });

  document.addEventListener("click", function (ev) {
    const pop = document.querySelector(".mig-col-chooser-popover");
    if (pop && !pop.contains(ev.target) && !(ev.target && ev.target.closest && ev.target.closest("[data-mig-col-chooser-trigger]"))) {
      closeColumnChooser();
    }
  });

  function jumpFormRecord(baseUrl, rawPos, searchQ) {
    const pos = parseInt(String(rawPos || "").trim(), 10);
    if (!pos || pos < 1) return;
    const params = new URLSearchParams();
    params.set("pos", String(pos));
    if (searchQ && String(searchQ).trim()) {
      params.set("q", String(searchQ).trim());
    }
    navigateActiveDocTab(baseUrl + "?" + params.toString());
  }

  function searchFormRecords(baseUrl, rawQuery) {
    const q = String(rawQuery || "").trim();
    const target = q ? baseUrl + "?q=" + encodeURIComponent(q) : baseUrl;
    navigateActiveDocTab(target);
  }

  function attachGridRecordNav(grid, barSelector, opts) {
    if (!grid) return;
    const options = opts || {};
    const ws = document.getElementById("mig-workspace");
    const bar = typeof barSelector === "string"
      ? ((ws && ws.querySelector(barSelector)) || document.querySelector(barSelector))
      : barSelector;
    if (!bar) return;

    const firstBtn = bar.querySelector('[data-nav-action="first"]');
    const prevBtn = bar.querySelector('[data-nav-action="prev"]');
    const nextBtn = bar.querySelector('[data-nav-action="next"]');
    const lastBtn = bar.querySelector('[data-nav-action="last"]');
    const posInput = bar.querySelector("[data-nav-pos]");
    const totalEl = bar.querySelector("[data-nav-total]");
    const filterBtn = bar.querySelector("[data-nav-filter-btn]");
    const searchInput = bar.querySelector("[data-nav-search]");
    const selWrap = bar.querySelector("[data-nav-sel-wrap]");
    const selCountEl = bar.querySelector("[data-nav-sel-count]");
    const selClearBtn = bar.querySelector("[data-nav-sel-clear]");
    const apiUrl = options.apiUrl || bar.getAttribute("data-api-url") || "";

    const state = {
      totalRows: 0,
      lastPage: 1,
      pageSize: options.pageSize || 100,
      currentPage: 1,
      selectedLocalIdx: 0,
      pendingLocalIdx: null,
      searchQ: "",
      filterSuspended: false,
      savedHeaderFilters: [],
      savedFilters: [],
      savedSearchQ: "",
    };

    function highlightLocalRow(idx) {
      const rows = grid.getRows() || [];
      rows.forEach(function (r) {
        const el = r.getElement && r.getElement();
        if (el) el.classList.remove("mig-acc-row-active");
      });
      if (!rows.length) {
        state.selectedLocalIdx = -1;
        return;
      }
      const clamped = Math.max(0, Math.min(rows.length - 1, idx));
      state.selectedLocalIdx = clamped;
      const targetRow = rows[clamped];
      const el = targetRow && targetRow.getElement && targetRow.getElement();
      if (el) el.classList.add("mig-acc-row-active");
      try {
        targetRow.scrollTo("nearest", false);
      } catch (_) {}
    }

    function hasActiveFilters() {
      const hFilters = (grid.getHeaderFilters && grid.getHeaderFilters()) || [];
      const hasHeader = hFilters.some(function (f) {
        return f && f.value !== undefined && f.value !== null && String(f.value).trim() !== "";
      });
      const cFilters = (grid.getFilters && grid.getFilters()) || [];
      return hasHeader || cFilters.length > 0 || state.searchQ.trim() !== "";
    }

    function syncBar() {
      const rows = grid.getRows() || [];
      const pSize = (grid.getPageSize && grid.getPageSize()) || state.pageSize || 100;
      const page = (grid.getPage && grid.getPage()) || state.currentPage || 1;
      state.pageSize = pSize;
      state.currentPage = page;

      const total = apiUrl ? Math.max(state.totalRows, rows.length) : rows.length;
      const globalPos = total === 0 ? 0 : Math.min(total, (page - 1) * pSize + Math.max(0, state.selectedLocalIdx) + 1);

      if (totalEl) totalEl.textContent = String(total);
      if (posInput && document.activeElement !== posInput) {
        posInput.value = String(globalPos);
      }
      if (firstBtn) firstBtn.disabled = total === 0 || globalPos <= 1;
      if (prevBtn) prevBtn.disabled = total === 0 || globalPos <= 1;
      if (nextBtn) nextBtn.disabled = total === 0 || globalPos >= total;
      if (lastBtn) lastBtn.disabled = total === 0 || globalPos >= total;

      if (filterBtn) {
        const active = hasActiveFilters();
        if (active) {
          state.filterSuspended = false;
          filterBtn.disabled = false;
          filterBtn.classList.add("is-filtered");
          filterBtn.innerHTML = "&#9906; Filtered";
          filterBtn.title = "Click to toggle filter off";
        } else if (state.filterSuspended && (state.savedHeaderFilters.length > 0 || state.savedFilters.length > 0 || state.savedSearchQ)) {
          filterBtn.disabled = false;
          filterBtn.classList.remove("is-filtered");
          filterBtn.innerHTML = "&#9906; Unfiltered";
          filterBtn.title = "Click to re-apply previous filter";
        } else {
          filterBtn.disabled = true;
          filterBtn.classList.remove("is-filtered");
          filterBtn.innerHTML = "&#9906; No Filter";
          filterBtn.title = "No active filter";
        }
      }
    }

    function goToGlobalPos(targetPos) {
      const total = Math.max(state.totalRows, (grid.getRows() || []).length);
      if (total <= 0) return;
      const clamped = Math.max(1, Math.min(total, targetPos));
      const pSize = (grid.getPageSize && grid.getPageSize()) || state.pageSize || 100;
      const targetPage = Math.ceil(clamped / pSize);
      const localIdx = (clamped - 1) % pSize;
      const curPage = (grid.getPage && grid.getPage()) || 1;
      if (targetPage === curPage) {
        highlightLocalRow(localIdx);
        syncBar();
      } else {
        state.pendingLocalIdx = localIdx;
        if (grid.setPage) {
          grid.setPage(targetPage);
        }
      }
    }

    grid.on("dataProcessed", function () {
      const rows = grid.getRows() || [];
      if (state.pendingLocalIdx === "last") {
        highlightLocalRow(rows.length - 1);
      } else if (typeof state.pendingLocalIdx === "number") {
        highlightLocalRow(state.pendingLocalIdx);
      } else if (rows.length > 0) {
        highlightLocalRow(0);
      } else {
        state.selectedLocalIdx = -1;
      }
      state.pendingLocalIdx = null;
      syncBar();
    });

    grid.on("rowClick", function (_e, row) {
      const rows = grid.getRows() || [];
      const idx = rows.indexOf(row);
      if (idx >= 0) {
        highlightLocalRow(idx);
        syncBar();
      }
    });

    grid.on("dataFiltered", function () {
      syncBar();
    });

    function syncSelBadge(rows) {
      const count = Array.isArray(rows) ? rows.length : ((grid.getSelectedRows && grid.getSelectedRows().length) || 0);
      if (selWrap) selWrap.hidden = count === 0;
      if (selCountEl) selCountEl.textContent = count + " selected";
    }
    grid.on("rowSelectionChanged", function (_data, rows) {
      syncSelBadge(rows);
      syncCommandStates();
    });
    if (selClearBtn) {
      selClearBtn.addEventListener("click", function () {
        if (typeof grid.deselectRow === "function") grid.deselectRow();
        syncSelBadge([]);
      });
    }

    grid._migRecordNavUpdateMeta = function (resp) {
      if (resp && typeof resp.last_row === "number") {
        state.totalRows = resp.last_row;
      } else if (resp && Array.isArray(resp.data)) {
        state.totalRows = resp.data.length;
      }
      if (resp && typeof resp.last_page === "number") {
        state.lastPage = Math.max(1, resp.last_page);
      }
      syncBar();
    };

    if (firstBtn) {
      firstBtn.addEventListener("click", function () {
        goToGlobalPos(1);
      });
    }
    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        const pSize = (grid.getPageSize && grid.getPageSize()) || state.pageSize || 100;
        const page = (grid.getPage && grid.getPage()) || 1;
        const cur = (page - 1) * pSize + Math.max(0, state.selectedLocalIdx) + 1;
        goToGlobalPos(cur - 1);
      });
    }
    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        const pSize = (grid.getPageSize && grid.getPageSize()) || state.pageSize || 100;
        const page = (grid.getPage && grid.getPage()) || 1;
        const cur = (page - 1) * pSize + Math.max(0, state.selectedLocalIdx) + 1;
        goToGlobalPos(cur + 1);
      });
    }
    if (lastBtn) {
      lastBtn.addEventListener("click", function () {
        const maxPage = (grid.getPageMax && grid.getPageMax()) || state.lastPage || 1;
        const curPage = (grid.getPage && grid.getPage()) || 1;
        if (maxPage > curPage && grid.setPage) {
          state.pendingLocalIdx = "last";
          grid.setPage(maxPage);
        } else {
          const rows = grid.getRows() || [];
          highlightLocalRow(rows.length - 1);
          syncBar();
        }
      });
    }
    if (posInput) {
      posInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          const num = parseInt(posInput.value.trim(), 10);
          if (!isNaN(num) && num >= 1) {
            goToGlobalPos(num);
          } else {
            syncBar();
          }
        }
      });
      posInput.addEventListener("blur", syncBar);
    }
    if (filterBtn) {
      filterBtn.addEventListener("click", function () {
        if (hasActiveFilters()) {
          state.savedHeaderFilters = ((grid.getHeaderFilters && grid.getHeaderFilters()) || []).map(function (f) {
            return { field: f.field, value: f.value };
          });
          state.savedFilters = ((grid.getFilters && grid.getFilters()) || [])
            .filter(function (f) { return f && typeof f.field === "string" && typeof f.type === "string"; })
            .map(function (f) { return { field: f.field, type: f.type, value: f.value }; });
          state.savedSearchQ = state.searchQ;
          state.searchQ = "";
          state.filterSuspended = true;
          if (searchInput) searchInput.value = "";
          if (grid.clearHeaderFilter) grid.clearHeaderFilter();
          if (grid.clearFilter) grid.clearFilter();
          if (apiUrl) grid.setData(apiUrl, {});
          syncBar();
        } else if (state.filterSuspended) {
          state.filterSuspended = false;
          state.searchQ = state.savedSearchQ || "";
          if (searchInput) searchInput.value = state.searchQ;
          if (grid.setHeaderFilterValue) {
            state.savedHeaderFilters.forEach(function (f) {
              try {
                grid.setHeaderFilterValue(f.field, f.value);
              } catch (_) {}
            });
          }
          if (state.savedFilters.length > 0 && grid.setFilter) {
            grid.setFilter(state.savedFilters);
          } else if (apiUrl) {
            grid.setData(apiUrl, state.searchQ ? { q: state.searchQ } : {});
          } else if (state.searchQ) {
            const needle = state.searchQ.toLowerCase();
            grid.setFilter(function (rowData) {
              return Object.values(rowData || {}).some(function (v) {
                return v != null && String(v).toLowerCase().indexOf(needle) !== -1;
              });
            });
          }
          syncBar();
        }
      });
    }
    if (searchInput) {
      let sTimer = null;
      const runSearch = function () {
        state.searchQ = searchInput.value.trim();
        state.filterSuspended = false;
        if (apiUrl) {
          grid.setData(apiUrl, state.searchQ ? { q: state.searchQ } : {});
        } else if (state.searchQ) {
          const needle = state.searchQ.toLowerCase();
          grid.setFilter(function (rowData) {
            return Object.values(rowData || {}).some(function (v) {
              return v != null && String(v).toLowerCase().indexOf(needle) !== -1;
            });
          });
        } else {
          grid.clearFilter();
        }
        syncBar();
      };
      searchInput.addEventListener("input", function () {
        clearTimeout(sTimer);
        sTimer = setTimeout(runSearch, 250);
      });
      searchInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          clearTimeout(sTimer);
          runSearch();
        } else if (ev.key === "Escape" && searchInput.value) {
          searchInput.value = "";
          clearTimeout(sTimer);
          runSearch();
        }
      });
    }

    syncBar();
  }

  /* ==========================================================================
   * Unified MS Access Ribbon, Sort/Filter, Records, Find/Replace, Zoom & ERD (FIND-040)
   * ========================================================================== */

  let lastFocusedField = null;
  let lastFocusedValue = null;
  let lastFocusedCell = null;
  let lastFocusedInput = null;
  let findState = { query: "", idx: -1, matches: [] };

  function closeRibbonMenus() {
    document.querySelectorAll("details[data-mig-ribbon-menu][open]").forEach(function (d) {
      d.open = false;
    });
  }

  document.addEventListener("click", function (ev) {
    document.querySelectorAll("details[data-mig-ribbon-menu][open]").forEach(function (d) {
      if (!d.contains(ev.target)) d.open = false;
    });
  });

  function switchRibbonTab(tabName) {
    const ribbon = document.querySelector("[data-mig-ribbon]");
    if (!ribbon) return;
    if (ribbon.classList.contains("is-collapsed")) {
      ribbon.classList.remove("is-collapsed");
      const btn = ribbon.querySelector("[data-mig-ribbon-collapse]");
      if (btn) btn.innerHTML = "&#9652;";
      try {
        window.localStorage.setItem("mig_ribbon_collapsed", "0");
      } catch (_) {}
    }
    ribbon.querySelectorAll("[data-ribbon-tab]").forEach(function (btn) {
      const active = btn.getAttribute("data-ribbon-tab") === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    ribbon.querySelectorAll("[data-ribbon-panel]").forEach(function (panel) {
      const show = panel.getAttribute("data-ribbon-panel") === tabName;
      panel.hidden = !show;
      panel.style.display = show ? "" : "none";
    });
    try {
      window.localStorage.setItem("mig_ribbon_tab", tabName);
    } catch (_) {}
  }

  function toggleRibbonCollapse() {
    const ribbon = document.querySelector("[data-mig-ribbon]");
    if (!ribbon) return;
    const collapsed = ribbon.classList.toggle("is-collapsed");
    const btn = ribbon.querySelector("[data-mig-ribbon-collapse]");
    if (btn) btn.innerHTML = collapsed ? "&#9662;" : "&#9652;";
    try {
      window.localStorage.setItem("mig_ribbon_collapsed", collapsed ? "1" : "0");
    } catch (_) {}
  }

  function initRibbonState() {
    const ribbon = document.querySelector("[data-mig-ribbon]");
    if (!ribbon) return;
    try {
      if (window.localStorage.getItem("mig_ribbon_collapsed") === "1") {
        ribbon.classList.add("is-collapsed");
        const btn = ribbon.querySelector("[data-mig-ribbon-collapse]");
        if (btn) btn.innerHTML = "&#9662;";
      }
    } catch (_) {}
  }

  function getActiveWorkspaceGrid() {
    const ws = document.getElementById("mig-workspace");
    if (!ws || !window.Tabulator || typeof window.Tabulator.findTable !== "function") return null;
    const gridEl = ws.querySelector(".tabulator, [id^='grid-']");
    if (!gridEl) return null;
    const tables = window.Tabulator.findTable(gridEl) || [];
    const grid = tables[0] || null;
    if (!grid) return null;
    const navBar = ws.querySelector("[data-mig-record-nav-bar]");
    const apiUrl = (navBar && navBar.getAttribute("data-api-url")) || "";
    return { grid: grid, gridEl: gridEl, navBar: navBar, apiUrl: apiUrl };
  }

  function getActiveBoundForm() {
    const ws = document.getElementById("mig-workspace");
    if (!ws) return null;
    return ws.querySelector('form[id^="bound-form-"]');
  }

  document.addEventListener("focusin", function (ev) {
    const el = ev.target;
    if (!el || !el.closest) return;
    if (el.closest("#mig-workspace") && (el.matches("input, textarea, select"))) {
      lastFocusedInput = el;
      const nm = el.getAttribute("name");
      if (nm && nm !== "csrf_token" && nm !== "version") {
        lastFocusedField = nm;
        lastFocusedValue = el.value;
        lastFocusedCell = null;
      }
    }
  });

  function bindGridFocusTracking(grid) {
    if (!grid || grid._migFocusBound) return;
    grid._migFocusBound = true;
    function captureCell(cell) {
      if (!cell) return;
      const fld = cell.getField ? cell.getField() : null;
      if (!fld || fld === "__mig_sel") return;
      lastFocusedCell = cell;
      lastFocusedField = fld;
      lastFocusedValue = cell.getValue ? cell.getValue() : null;
      lastFocusedInput = null;
    }
    grid.on("cellMouseDown", function (_e, cell) {
      captureCell(cell);
    });
    grid.on("cellClick", function (_e, cell) {
      captureCell(cell);
    });
    grid.on("cellEditing", function (cell) {
      captureCell(cell);
    });
    grid.on("headerClick", function (_e, col) {
      const fld = col.getField ? col.getField() : null;
      if (!fld || fld === "__mig_sel") return;
      lastFocusedField = fld;
      lastFocusedCell = null;
      lastFocusedInput = null;
    });
  }

  function _getValidGridSorters(grid) {
    if (!grid || typeof grid.getSorters !== "function") return [];
    return (grid.getSorters() || [])
      .filter(function (s) { return s && typeof s.field === "string" && s.field && s.field !== "false"; })
      .map(function (s) { return { column: s.field, dir: s.dir === "desc" ? "desc" : "asc" }; });
  }

  function _reorderFrozenColumnsLeft(defs) {
    const sel = [];
    const frozen = [];
    const normal = [];
    (defs || []).forEach(function (d) {
      if (!d) return;
      if (d.field === "__mig_sel" || d.formatter === "rowSelection") {
        sel.push(d);
      } else if (d.frozen) {
        frozen.push(d);
      } else {
        normal.push(d);
      }
    });
    return sel.concat(frozen, normal);
  }

  function _applyGridColumnDefsSafely(grid, nextDefs) {
    const validSorters = _getValidGridSorters(grid);
    if (grid.clearSort) {
      try { grid.clearSort(); } catch (_) {}
    }
    grid.setColumns(nextDefs);
    if (validSorters.length && grid.setSort) {
      try { grid.setSort(validSorters); } catch (_) {}
    }
    if (grid.redraw) {
      try { grid.redraw(true); } catch (_) {}
    }
  }

  function ribbonSort(dir) {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      const cols = (gctx.grid.getColumns() || []).filter(function (c) {
        const f = c.getField && c.getField();
        return f && f !== "__mig_sel";
      });
      const firstField = cols.length ? (cols[0].getField && cols[0].getField()) : null;
      const field = (lastFocusedField && cols.some(function (c) { return c.getField && c.getField() === lastFocusedField; }))
        ? lastFocusedField
        : firstField;
      if (!field) {
        showToast({ message: "Click a column header or cell to sort.", level: "info" });
        return;
      }
      gctx.grid.setSort(field, dir === "desc" ? "desc" : "asc");
      showToast({ message: "Sorted by " + field + " (" + (dir === "desc" ? "Z→A" : "A→Z") + ")", level: "info" });
      return;
    }
    const form = getActiveBoundForm();
    if (form) {
      const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
      const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
      if (!baseUrl) return;
      const field = lastFocusedField || "id";
      navigateActiveDocTab(baseUrl + "?sort=" + encodeURIComponent(field + ":" + (dir === "desc" ? "desc" : "asc")));
      return;
    }
    showToast({ message: "Open a table, query, or bound form to sort.", level: "info" });
  }

  function ribbonRemoveSort() {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      if (gctx.grid.clearSort) gctx.grid.clearSort();
      showToast({ message: "Sort cleared", level: "info" });
      return;
    }
    const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
    const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
    if (baseUrl) {
      navigateActiveDocTab(baseUrl);
    }
  }

  function ribbonFilterSelection(op) {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      const field = lastFocusedField;
      if (!field) {
        showToast({ message: "Click a cell first to filter by selection.", level: "info" });
        return;
      }
      const val = (op === "is_null" || op === "not_null") ? "1" : String(lastFocusedValue == null ? "" : lastFocusedValue);
      if (gctx.apiUrl) {
        gctx.grid.setFilter(field, op, val);
      } else {
        const needle = val.toLowerCase();
        gctx.grid.setFilter(function (row) {
          const rv = row ? row[field] : null;
          const rs = rv == null ? "" : String(rv);
          const rl = rs.toLowerCase();
          if (op === "is_null") return rs.trim() === "";
          if (op === "not_null") return rs.trim() !== "";
          if (op === "=") return rl === needle;
          if (op === "!=") return rl !== needle;
          if (op === "like") return rl.indexOf(needle) !== -1;
          if (op === "not_like") return rl.indexOf(needle) === -1;
          if (op === "starts") return rl.indexOf(needle) === 0;
          if (op === "ends") return rl.endsWith(needle);
          if (op === ">") return parseFloat(rs) > parseFloat(val);
          if (op === "<") return parseFloat(rs) < parseFloat(val);
          return true;
        });
      }
      showToast({ message: "Filter applied on " + field + " (" + op + ")", level: "info" });
      return;
    }
    const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
    const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
    if (baseUrl && lastFocusedField) {
      const val = (op === "is_null" || op === "not_null") ? "1" : String(lastFocusedValue == null ? "" : lastFocusedValue);
      const p = new URLSearchParams();
      p.set("filter_field", lastFocusedField);
      p.set("filter_op", op);
      p.set("filter_val", val);
      navigateActiveDocTab(baseUrl + "?" + p.toString());
      return;
    }
    showToast({ message: "Select a field or cell first to apply a Selection filter.", level: "info" });
  }

  function ribbonToggleFilter() {
    closeRibbonMenus();
    const ws = document.getElementById("mig-workspace");
    const btn = ws && ws.querySelector("[data-nav-filter-btn]");
    if (btn && !btn.disabled) {
      btn.click();
    } else {
      showToast({ message: "No active filter to toggle.", level: "info" });
    }
  }

  function ribbonClearFilters() {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      if (gctx.grid.clearHeaderFilter) gctx.grid.clearHeaderFilter();
      if (gctx.grid.clearFilter) gctx.grid.clearFilter();
      const sInp = gctx.navBar && gctx.navBar.querySelector("[data-nav-search]");
      if (sInp) sInp.value = "";
      if (gctx.apiUrl) gctx.grid.setData(gctx.apiUrl, {});
      showToast({ message: "All filters cleared", level: "info" });
      return;
    }
    const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
    const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
    if (baseUrl) {
      navigateActiveDocTab(baseUrl);
    }
  }

  function ribbonRefresh() {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx && gctx.apiUrl) {
      const rawSorters = (gctx.grid.getSorters && gctx.grid.getSorters()) || [];
      const hasCorruptSorter = rawSorters.some(function (s) { return !s || typeof s.field !== "string" || !s.field || s.field === "false"; });
      if (hasCorruptSorter && gctx.grid.clearSort) {
        try { gctx.grid.clearSort(); } catch (_) {}
      }
      gctx.grid.setData(gctx.apiUrl);
      showToast({ message: "Refreshed", level: "info" });
      return;
    }
    const active = getActiveDocTab();
    if (active) {
      navigateActiveDocTab(active.url);
      showToast({ message: "Refreshed", level: "info" });
    } else {
      window.location.reload();
    }
  }

  function ribbonNewRecord() {
    closeRibbonMenus();
    const ws = document.getElementById("mig-workspace");
    const newBtn = ws && ws.querySelector('[data-nav-action="new"]');
    if (newBtn && !newBtn.disabled) {
      newBtn.click();
    } else {
      showToast({ message: "Adding new records is disabled on this view.", level: "info" });
    }
  }

  function ribbonSaveRecord() {
    closeRibbonMenus();
    const form = getActiveBoundForm();
    if (form) {
      if (form.getAttribute("data-can-edit") === "false") {
        showToast({ message: "This form is read-only.", level: "info" });
        return;
      }
      if (typeof form.requestSubmit === "function") form.requestSubmit();
      else form.submit();
      return;
    }
    const ws = document.getElementById("mig-workspace");
    const editingCell = ws && ws.querySelector(".tabulator-cell.tabulator-editing");
    if (editingCell) {
      const edInput = editingCell.querySelector("input, textarea, select");
      if (edInput && typeof edInput.blur === "function") edInput.blur();
      showToast({ message: "Cell edit saved", level: "success" });
      return;
    }
    if (document.activeElement && document.activeElement.closest && document.activeElement.closest(".tabulator-cell")) {
      document.activeElement.blur();
      showToast({ message: "Cell edit saved", level: "success" });
      return;
    }
    const gctx = getActiveWorkspaceGrid();
    if (gctx && gctx.apiUrl) {
      showToast({ message: "All table edits are saved automatically.", level: "info" });
      return;
    }
    showToast({ message: "Nothing to save on the active view.", level: "info" });
  }

  let _ribbonDeleteInFlight = false;
  async function ribbonDeleteRecord() {
    closeRibbonMenus();
    if (_ribbonDeleteInFlight) return;
    _ribbonDeleteInFlight = true;
    try {
      const form = getActiveBoundForm();
      if (form) {
        if (form.getAttribute("data-can-edit") === "false") {
          showToast({ message: "Delete is not permitted on this form.", level: "warning" });
          return;
        }
        const act = form.getAttribute("action") || "";
        const parts = act.split("/forms/");
        if (parts.length < 2 || parts[1].indexOf("/") === -1) {
          showToast({ message: "Save or select an existing record before deleting.", level: "info" });
          return;
        }
        if (!window.confirm("Delete this record?")) return;
        const fd = new FormData(form);
        const res = await fetch(act + "/delete", { method: "POST", body: fd, credentials: "same-origin" });
        if (res.ok) {
          showToast({ message: "Record deleted", level: "success" });
          const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
          const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
          if (baseUrl) navigateActiveDocTab(baseUrl);
        } else {
          showToast({ message: "Delete failed (" + res.status + ")", level: "error" });
        }
        return;
      }
      const gctx = getActiveWorkspaceGrid();
      if (gctx && gctx.apiUrl) {
        const csrfMatch = document.cookie.match(/(?:^|;\s*)mig_csrf=([^;]+)/);
        const csrfTok = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";
        const selRows = (gctx.grid.getSelectedRows && gctx.grid.getSelectedRows()) || [];
        if (selRows.length > 0) {
          if (!window.confirm("Delete " + selRows.length + " selected record(s)?")) return;
          const items = selRows.map(function (r) {
            const d = r.getData() || {};
            const pkKey = gctx.grid._migPkField || (d.id !== undefined ? "id" : Object.keys(d)[0]);
            return { id: d[pkKey], version: d.version !== undefined ? d.version : 1 };
          }).filter(function (it) { return it.id !== undefined && it.id !== null; });
          if (!items.length) return;
          const bRes = await fetch(gctx.apiUrl + "/bulk-delete", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfTok },
            credentials: "same-origin",
            body: JSON.stringify({ items: items }),
          });
          if (bRes.ok) {
            const out = await bRes.json().catch(function () { return { deleted: items.length }; });
            showToast({ message: "Deleted " + out.deleted + " record(s)", level: "success" });
            if (typeof gctx.grid.deselectRow === "function") gctx.grid.deselectRow();
            gctx.grid.setData(gctx.apiUrl);
          } else if (bRes.status === 409) {
            showToast({ message: "Conflict: one or more selected records were modified concurrently. Refresh and retry.", level: "warning" });
          } else {
            showToast({ message: "Bulk delete failed (" + bRes.status + ")", level: "error" });
          }
          return;
        }
        const activeRowEl = gctx.gridEl.querySelector(".tabulator-row.mig-acc-row-active");
        const rows = gctx.grid.getRows() || [];
        let targetRow = rows.find(function (r) { return r.getElement && r.getElement() === activeRowEl; }) || (lastFocusedCell && lastFocusedCell.getRow && lastFocusedCell.getRow());
        if (!targetRow) {
          showToast({ message: "Select one or more rows (or click a row) to delete.", level: "info" });
          return;
        }
        const data = targetRow.getData() || {};
        const pkKey = gctx.grid._migPkField || (data.id !== undefined ? "id" : Object.keys(data)[0]);
        const pkVal = data[pkKey];
        const ver = data.version !== undefined ? data.version : 1;
        if (pkVal === undefined || pkVal === null) return;
        if (!window.confirm("Delete record #" + pkVal + "?")) return;
        const res = await fetch(gctx.apiUrl + "/" + encodeURIComponent(pkVal) + "?version=" + encodeURIComponent(ver), {
          method: "DELETE",
          headers: { "X-CSRF-Token": csrfTok },
          credentials: "same-origin",
        });
        if (res.ok) {
          showToast({ message: "Record deleted", level: "success" });
          gctx.grid.setData(gctx.apiUrl);
        } else {
          showToast({ message: "Delete failed (" + res.status + ")", level: "error" });
        }
        return;
      }
      showToast({ message: "Delete is only available on editable tables and bound forms.", level: "info" });
    } finally {
      _ribbonDeleteInFlight = false;
    }
  }

  function ribbonHideShowFields(triggerEl) {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (!gctx || !gctx.gridEl.id) {
      showToast({ message: "Open a table, query, or datasheet to choose fields.", level: "info" });
      return;
    }
    toggleColumnChooser(triggerEl, "#" + gctx.gridEl.id);
  }

  function ribbonToggleFreezeField() {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (!gctx) {
      showToast({ message: "Open a table, query, or datasheet to freeze a column.", level: "info" });
      return;
    }
    const field = lastFocusedField;
    if (!field) {
      showToast({ message: "Click a column header or cell first to freeze/unfreeze it.", level: "info" });
      return;
    }
    const defs = (gctx.grid.getColumnDefinitions ? gctx.grid.getColumnDefinitions() : []) || [];
    let matchedTitle = null;
    let nextFrozen = false;
    const nextDefs = defs.map(function (orig) {
      const d = Object.assign({}, orig);
      if (d.field === field) {
        nextFrozen = !d.frozen;
        d.frozen = nextFrozen;
        matchedTitle = d.title || field;
      }
      return d;
    });
    if (!matchedTitle) return;
    _applyGridColumnDefsSafely(gctx.grid, _reorderFrozenColumnsLeft(nextDefs));
    showToast({ message: (nextFrozen ? "Frozen column: " : "Unfrozen column: ") + matchedTitle, level: "info" });
  }

  function ribbonGoTo(action) {
    closeRibbonMenus();
    const ws = document.getElementById("mig-workspace");
    const btn = ws && ws.querySelector('[data-nav-action="' + action + '"]');
    if (btn && !btn.disabled) {
      btn.click();
    } else {
      showToast({ message: "Navigation action '" + action + "' is not available here.", level: "info" });
    }
  }

  function openBulkUpdateModal(preselectField) {
    closeRibbonMenus();
    closeColumnContextMenu();
    const gctx = getActiveWorkspaceGrid();
    if (!gctx || !gctx.apiUrl || gctx.grid._migReadOnly) {
      showToast({ message: "Bulk Update Selected is available on editable table views.", level: "info" });
      return;
    }
    const selRows = (gctx.grid.getSelectedRows && gctx.grid.getSelectedRows()) || [];
    if (!selRows.length) {
      showToast({ message: "Select one or more rows using the left record selector first.", level: "info" });
      return;
    }
    const fields = Array.isArray(gctx.grid._migEditableFields) && gctx.grid._migEditableFields.length
      ? gctx.grid._migEditableFields
      : (gctx.grid.getColumnDefinitions ? gctx.grid.getColumnDefinitions() : [])
          .filter(function (c) { return c && c.field && c.field !== "__mig_sel" && c.editor; })
          .map(function (c) { return { field: c.field, title: c.title || c.field, py_type: c.editor === "number" ? "float" : "str", nullable: true, boolean_neg1_to_1: false, value_list: [] }; });
    if (!fields.length) {
      showToast({ message: "No editable columns available for bulk update.", level: "info" });
      return;
    }
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    const fieldOpts = fields.map(function (f) {
      const selAttr = preselectField && f.field === preselectField ? " selected" : "";
      return '<option value="' + escapeHtml(f.field) + '"' + selAttr + '>' + escapeHtml(f.title || f.field) + '</option>';
    }).join("");
    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\'\'">' +
      '<div class="mig-modal-card" style="max-width:460px;">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.55rem;">' +
      '<strong>Bulk Update ' + selRows.length + ' Selected Record(s)</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">&times;</button>' +
      '</div>' +
      '<form id="mig-bulk-update-form" style="display:flex;flex-direction:column;gap:0.55rem;">' +
      '<div class="mig-field"><label>Field to Update</label><select id="mig-bulk-field">' + fieldOpts + '</select></div>' +
      '<div id="mig-bulk-val-wrap"></div>' +
      '<div id="mig-bulk-err" style="font-size:0.8rem;color:var(--mig-danger);min-height:16px;"></div>' +
      '<div class="mig-form-footer">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">Cancel</button>' +
      '<button type="submit" class="mig-btn mig-btn-primary">Apply to ' + selRows.length + ' Record(s)</button>' +
      '</div></form></div></div>';

    const fieldSel = document.getElementById("mig-bulk-field");
    const valWrap = document.getElementById("mig-bulk-val-wrap");
    const errEl = document.getElementById("mig-bulk-err");

    function renderValInput() {
      const f = fields.find(function (x) { return x.field === fieldSel.value; }) || fields[0];
      const fClone = Object.assign({}, f, { nullable: true });
      valWrap.innerHTML = renderCreateModalFields([fClone]);
    }
    renderValInput();
    fieldSel.addEventListener("change", renderValInput);

    const form = document.getElementById("mig-bulk-update-form");
    form.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      if (errEl) errEl.textContent = "";
      const f = fields.find(function (x) { return x.field === fieldSel.value; }) || fields[0];
      const inp = valWrap.querySelector('[name="' + f.field + '"]');
      let rawVal = inp ? inp.value : "";
      let typedVal = rawVal === "" ? null : rawVal;
      if (typedVal !== null) {
        if (f.boolean_neg1_to_1 || f.py_type === "int") typedVal = parseInt(typedVal, 10);
        else if (f.py_type === "float" || f.py_type === "Decimal") typedVal = Number(typedVal);
      }
      const items = selRows.map(function (r) {
        const d = r.getData() || {};
        const pkKey = gctx.grid._migPkField || (d.id !== undefined ? "id" : Object.keys(d)[0]);
        return { id: d[pkKey], version: d.version !== undefined ? d.version : 1 };
      }).filter(function (it) { return it.id !== undefined && it.id !== null; });
      const csrfMatch = document.cookie.match(/(?:^|;\s*)mig_csrf=([^;]+)/);
      const csrfTok = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";
      const patch = {};
      patch[f.field] = typedVal;
      const res = await fetch(gctx.apiUrl + "/bulk-update", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfTok },
        credentials: "same-origin",
        body: JSON.stringify({ items: items, patch: patch }),
      });
      if (res.ok) {
        const out = await res.json().catch(function () { return { updated: items.length }; });
        modal.innerHTML = "";
        showToast({ message: "Updated " + out.updated + " record(s) (audited)", level: "success" });
        if (typeof gctx.grid.deselectRow === "function") gctx.grid.deselectRow();
        gctx.grid.setData(gctx.apiUrl);
      } else {
        const err = await res.json().catch(function () { return {}; });
        if (errEl) errEl.textContent = (res.status === 409 ? "Concurrency conflict: " : "Update failed: ") + (typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail || res.status));
      }
    });
  }

  function ribbonSelectAll() {
    closeRibbonMenus();
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      const rows = (gctx.grid.getRows && gctx.grid.getRows("active")) || [];
      try {
        if (typeof gctx.grid.selectRow === "function") gctx.grid.selectRow("active");
      } catch (_) {}
      rows.forEach(function (r) {
        const el = r.getElement && r.getElement();
        if (el) el.classList.add("mig-acc-row-active");
      });
      showToast({ message: "Selected " + rows.length + " visible row(s)", level: "info" });
      return;
    }
    const form = getActiveBoundForm();
    if (form) {
      const target =
        (lastFocusedInput && form.contains(lastFocusedInput) && (lastFocusedInput.tagName === "INPUT" || lastFocusedInput.tagName === "TEXTAREA"))
          ? lastFocusedInput
          : form.querySelector('input[type="text"], textarea');
      if (target && typeof target.select === "function") {
        target.focus();
        target.select();
        showToast({ message: "Selected text in " + (target.getAttribute("name") || "field"), level: "info" });
        return;
      }
    }
    showToast({ message: "Nothing selectable on the active view.", level: "info" });
  }

  /* ---- Workspace Zoom & Shift+F2 Zoom Box ---- */
  function setWorkspaceZoom(pctRaw) {
    const pct = Math.max(75, Math.min(150, parseInt(String(pctRaw || "100"), 10) || 100));
    const scale = pct / 100;
    document.documentElement.style.setProperty("--mig-grid-font-size", Math.round(13 * scale) + "px");
    document.documentElement.style.setProperty("--mig-grid-row-height", Math.round(30 * scale) + "px");
    document.querySelectorAll(".mig-acc-form-frame:not(.mig-grid-access-nav)").forEach(function (el) {
      el.style.zoom = pct === 100 ? "" : String(scale);
    });
    document.querySelectorAll("[data-mig-zoom-select]").forEach(function (sel) {
      sel.value = String(pct);
    });
    const gctx = getActiveWorkspaceGrid();
    if (gctx && gctx.grid) {
      try {
        (gctx.grid.getColumns() || []).forEach(function (col) {
          const def = col.getDefinition ? col.getDefinition() : {};
          if (!def.field || def.field === "__mig_sel") return;
          if (!col._migBaseWidth) {
            col._migBaseWidth = def.width || col.getWidth() || 120;
          }
          if (typeof col.setWidth === "function") {
            col.setWidth(Math.max(56, Math.round(col._migBaseWidth * scale)));
          }
        });
        if (typeof gctx.grid.redraw === "function") gctx.grid.redraw(true);
      } catch (_) {}
    }
    try {
      window.localStorage.setItem("mig_workspace_zoom", String(pct));
    } catch (_) {}
  }

  function applyStoredZoom() {
    try {
      const saved = window.localStorage.getItem("mig_workspace_zoom");
      if (saved && saved !== "100") {
        setWorkspaceZoom(saved);
      }
    } catch (_) {}
  }

  function openZoomBox() {
    closeRibbonMenus();
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    let initVal = "";
    let label = "Field Value";
    let isReadOnly = false;
    let commitFn = null;

    if (lastFocusedInput && document.body.contains(lastFocusedInput) && (lastFocusedInput.tagName === "INPUT" || lastFocusedInput.tagName === "TEXTAREA")) {
      initVal = lastFocusedInput.value || "";
      label = lastFocusedInput.getAttribute("name") || "Field";
      isReadOnly = lastFocusedInput.readOnly || lastFocusedInput.disabled;
      commitFn = function (newVal) {
        if (!isReadOnly) {
          lastFocusedInput.value = newVal;
          lastFocusedInput.dispatchEvent(new Event("input", { bubbles: true }));
          lastFocusedInput.dispatchEvent(new Event("change", { bubbles: true }));
        }
      };
    } else if (lastFocusedCell && typeof lastFocusedCell.getValue === "function") {
      initVal = lastFocusedCell.getValue() == null ? "" : String(lastFocusedCell.getValue());
      const cdef = lastFocusedCell.getColumn && lastFocusedCell.getColumn().getDefinition ? lastFocusedCell.getColumn().getDefinition() : {};
      label = cdef.title || lastFocusedField || "Cell Value";
      isReadOnly = !cdef.editor;
      commitFn = function (newVal) {
        if (!isReadOnly && typeof lastFocusedCell.setValue === "function") {
          lastFocusedCell.setValue(newVal, true);
        }
      };
    } else {
      showToast({ message: "Click a form field or datasheet cell first, then press Shift+F2.", level: "info" });
      return;
    }

    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\'\'">' +
      '<div class="mig-modal-card" style="max-width:560px;">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">' +
      '<strong>Zoom — ' + escapeHtml(label) + (isReadOnly ? " (Read-Only)" : "") + '</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">&times;</button>' +
      '</div>' +
      '<textarea id="mig-zoom-box-ta" rows="10" style="width:100%;font-size:14px;"' + (isReadOnly ? " readonly" : "") + '>' + escapeHtml(initVal) + '</textarea>' +
      '<div class="mig-form-footer" style="margin-top:0.5rem;">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">Cancel</button>' +
      (isReadOnly ? "" : '<button type="button" id="mig-zoom-box-ok" class="mig-btn mig-btn-primary">OK</button>') +
      '</div></div></div>';
    const ta = document.getElementById("mig-zoom-box-ta");
    if (ta) ta.focus();
    const okBtn = document.getElementById("mig-zoom-box-ok");
    if (okBtn && commitFn) {
      okBtn.addEventListener("click", function () {
        commitFn(ta ? ta.value : "");
        modal.innerHTML = "";
      });
    }
  }

  /* ---- Floating Find & Governed Replace Dialog (Ctrl+F / Ctrl+H) ---- */
  function closeFindDialog() {
    document.querySelectorAll(".mig-find-dialog").forEach(function (d) { d.remove(); });
    document.querySelectorAll(".mig-find-match-cell").forEach(function (c) { c.classList.remove("mig-find-match-cell"); });
  }

  function openFindReplaceDialog(mode, preselectField) {
    closeRibbonMenus();
    closeColumnContextMenu();
    closeFindDialog();
    if (preselectField) {
      lastFocusedField = preselectField;
    }
    const isReplace = mode === "replace";
    const gctx = getActiveWorkspaceGrid();
    const canReplaceAll = !!(gctx && gctx.apiUrl);

    const dlg = document.createElement("div");
    dlg.className = "mig-find-dialog";
    dlg.setAttribute("role", "dialog");
    dlg.setAttribute("aria-label", isReplace ? "Find and Replace" : "Find");
    dlg.innerHTML =
      '<div class="mig-find-header">' +
      '<strong>' + (isReplace ? "Find and Replace" : "Find") + '</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" onclick="window.MigShell.closeFindDialog()">&times;</button>' +
      '</div>' +
      '<div style="display:flex;flex-direction:column;gap:0.45rem;">' +
      '<div class="mig-field"><label>Find What</label><input type="text" id="mig-fr-find" value="' + escapeHtml(findState.query || "") + '" placeholder="Text to find..."></div>' +
      (isReplace ? '<div class="mig-field"><label>Replace With</label><input type="text" id="mig-fr-replace" placeholder="Replacement text..."></div>' : '') +
      '<div style="display:flex;gap:0.5rem;">' +
      '<div class="mig-field" style="flex:1;"><label>Match</label><select id="mig-fr-match"><option value="any">Any Part of Field</option><option value="whole">Whole Field</option><option value="start">Start of Field</option></select></div>' +
      '<div class="mig-field" style="flex:1;"><label>Scope</label><select id="mig-fr-scope"><option value="doc">Current View</option>' + (lastFocusedField ? '<option value="field"' + (preselectField ? ' selected' : '') + '>Column: ' + escapeHtml(lastFocusedField) + '</option>' : '') + '</select></div>' +
      '</div>' +
      '<label style="display:flex;align-items:center;gap:0.35rem;font-size:0.8rem;margin:0;"><input type="checkbox" id="mig-fr-case" style="width:14px;height:14px;margin:0;"> Match Case</label>' +
      '<div id="mig-fr-status" style="font-size:0.78rem;color:var(--mig-text-muted);min-height:18px;"></div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:0.35rem;justify-content:flex-end;">' +
      '<button type="button" class="mig-btn mig-btn-primary" onclick="window.MigShell.findNextMatch()">Find Next</button>' +
      (isReplace ? '<button type="button" class="mig-btn mig-btn-secondary" onclick="window.MigShell.replaceCurrentMatch()">Replace</button>' : '') +
      (isReplace && canReplaceAll ? '<button type="button" class="mig-btn mig-btn-danger" onclick="window.MigShell.previewReplaceAll()">Replace All&hellip;</button>' : '') +
      '</div></div>';
    document.body.appendChild(dlg);
    const inp = document.getElementById("mig-fr-find");
    if (inp) {
      inp.focus();
      inp.select();
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") {
          ev.preventDefault();
          findNextMatch();
        } else if (ev.key === "Escape") {
          closeFindDialog();
        }
      });
    }
  }

  function _cellMatches(rawVal, query, matchMode, matchCase) {
    if (rawVal === null || rawVal === undefined) return false;
    const s = matchCase ? String(rawVal) : String(rawVal).toLowerCase();
    const q = matchCase ? query : query.toLowerCase();
    if (matchMode === "whole") return s === q;
    if (matchMode === "start") return s.indexOf(q) === 0;
    return s.indexOf(q) !== -1;
  }

  function findNextMatch() {
    const qEl = document.getElementById("mig-fr-find");
    const statusEl = document.getElementById("mig-fr-status");
    const query = qEl ? qEl.value : "";
    if (!query) {
      if (statusEl) statusEl.textContent = "Enter text to search.";
      return;
    }
    const matchMode = (document.getElementById("mig-fr-match") || {}).value || "any";
    const scope = (document.getElementById("mig-fr-scope") || {}).value || "doc";
    const matchCase = !!((document.getElementById("mig-fr-case") || {}).checked);

    document.querySelectorAll(".mig-find-match-cell").forEach(function (c) { c.classList.remove("mig-find-match-cell"); });
    const gctx = getActiveWorkspaceGrid();
    if (gctx) {
      const matches = [];
      (gctx.grid.getRows() || []).forEach(function (row) {
        (row.getCells() || []).forEach(function (cell) {
          const fld = cell.getField && cell.getField();
          if (!fld || fld === "__mig_sel") return;
          if (scope === "field" && lastFocusedField && fld !== lastFocusedField) return;
          if (_cellMatches(cell.getValue(), query, matchMode, matchCase)) {
            matches.push(cell);
          }
        });
      });
      if (!matches.length) {
        if (statusEl) statusEl.textContent = "No matching cells in current page.";
        return;
      }
      if (findState.query !== query) findState.idx = -1;
      findState.query = query;
      findState.matches = matches;
      findState.idx = (findState.idx + 1) % matches.length;
      const cell = matches[findState.idx];
      lastFocusedCell = cell;
      lastFocusedField = cell.getField();
      lastFocusedValue = cell.getValue();
      const cel = cell.getElement && cell.getElement();
      if (cel) {
        cel.classList.add("mig-find-match-cell");
        if (cel.scrollIntoView) cel.scrollIntoView({ block: "nearest", inline: "nearest" });
      }
      if (statusEl) statusEl.textContent = "Match " + (findState.idx + 1) + " of " + matches.length + " (" + lastFocusedField + ")";
      return;
    }
    const form = getActiveBoundForm();
    if (form) {
      const inputs = Array.from(form.querySelectorAll('input[type="text"], input[type="number"], textarea')).filter(function (el) {
        const nm = el.getAttribute("name") || "";
        if (!nm || nm === "csrf_token" || nm === "version") return false;
        if (scope === "field" && lastFocusedField && nm !== lastFocusedField) return false;
        return _cellMatches(el.value, query, matchMode, matchCase);
      });
      if (inputs.length) {
        if (findState.query !== query) findState.idx = -1;
        findState.query = query;
        findState.matches = inputs;
        findState.idx = (findState.idx + 1) % inputs.length;
        const targetEl = inputs[findState.idx];
        lastFocusedInput = targetEl;
        lastFocusedField = targetEl.getAttribute("name");
        lastFocusedValue = targetEl.value;
        targetEl.classList.add("mig-find-match-cell");
        if (targetEl.scrollIntoView) targetEl.scrollIntoView({ block: "nearest", inline: "nearest" });
        if (statusEl) statusEl.textContent = "Match " + (findState.idx + 1) + " of " + inputs.length + " (" + lastFocusedField + ")";
        return;
      }
    }
    const navBar = document.querySelector("#mig-workspace [data-mig-record-nav-bar]");
    const baseUrl = navBar && navBar.getAttribute("data-form-base-url");
    if (baseUrl) {
      searchFormRecords(baseUrl, query);
      if (statusEl) statusEl.textContent = "Searched records for '" + query + "'.";
    }
  }

  function replaceCurrentMatch() {
    const qEl = document.getElementById("mig-fr-find");
    const rEl = document.getElementById("mig-fr-replace");
    const statusEl = document.getElementById("mig-fr-status");
    const query = qEl ? qEl.value : "";
    const repl = rEl ? rEl.value : "";
    const matchMode = (document.getElementById("mig-fr-match") || {}).value || "any";
    const matchCase = !!((document.getElementById("mig-fr-case") || {}).checked);
    if (!query) {
      if (statusEl) statusEl.textContent = "Enter 'Find What' text first.";
      return;
    }
    const form = getActiveBoundForm();
    if (form) {
      if (form.getAttribute("data-can-edit") === "false") {
        if (statusEl) statusEl.textContent = "This form is read-only.";
        return;
      }
      let target = lastFocusedInput && form.contains(lastFocusedInput) && _cellMatches(lastFocusedInput.value, query, matchMode, matchCase)
        ? lastFocusedInput
        : null;
      if (!target) {
        target = Array.from(form.querySelectorAll('input[type="text"], textarea')).find(function (el) {
          const nm = el.getAttribute("name") || "";
          return nm && !el.readOnly && !el.disabled && _cellMatches(el.value, query, matchMode, matchCase);
        }) || null;
      }
      if (!target) {
        if (statusEl) statusEl.textContent = "No matching editable field on this record.";
        return;
      }
      const curVal = String(target.value || "");
      const re = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), matchCase ? "g" : "gi");
      const nextVal = matchMode === "whole" ? repl : curVal.replace(re, repl);
      if (nextVal !== curVal) {
        target.value = nextVal;
        target.dispatchEvent(new Event("input", { bubbles: true }));
        target.dispatchEvent(new Event("change", { bubbles: true }));
        lastFocusedInput = target;
        lastFocusedField = target.getAttribute("name");
        lastFocusedValue = nextVal;
        const msg = "Replaced in " + lastFocusedField + " — click Save (Ctrl+S) to commit.";
        if (statusEl) statusEl.textContent = msg;
        showToast({ message: msg, level: "info" });
      }
      return;
    }
    if (!lastFocusedCell || typeof lastFocusedCell.getValue !== "function") {
      if (statusEl) statusEl.textContent = "Click 'Find Next' first to select a matching cell.";
      return;
    }
    const cdef = lastFocusedCell.getColumn && lastFocusedCell.getColumn().getDefinition ? lastFocusedCell.getColumn().getDefinition() : {};
    if (!cdef.editor) {
      if (statusEl) statusEl.textContent = "Focused column '" + (cdef.title || lastFocusedField) + "' is read-only.";
      return;
    }
    const curVal = String(lastFocusedCell.getValue() == null ? "" : lastFocusedCell.getValue());
    const re = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), matchCase ? "g" : "gi");
    const nextVal = curVal.replace(re, repl);
    if (nextVal !== curVal) {
      lastFocusedCell.setValue(nextVal, true);
      if (statusEl) statusEl.textContent = "Replaced in " + (cdef.title || lastFocusedField) + ".";
    }
    findNextMatch();
  }

  async function previewReplaceAll() {
    const gctx = getActiveWorkspaceGrid();
    const statusEl = document.getElementById("mig-fr-status");
    const query = (document.getElementById("mig-fr-find") || {}).value || "";
    const repl = (document.getElementById("mig-fr-replace") || {}).value || "";
    const matchMode = (document.getElementById("mig-fr-match") || {}).value || "any";
    const matchCase = !!((document.getElementById("mig-fr-case") || {}).checked);
    if (!gctx || !gctx.apiUrl || !query) {
      if (statusEl) statusEl.textContent = "Enter 'Find What' on an editable table view.";
      return;
    }
    const field = lastFocusedField;
    if (!field) {
      if (statusEl) statusEl.textContent = "Click a cell in the target column before Replace All.";
      return;
    }
    const csrfMatch = document.cookie.match(/(?:^|;\s*)mig_csrf=([^;]+)/);
    const csrfTok = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";
    const payload = { field: field, find_text: query, replace_text: repl, match_mode: matchMode, match_case: matchCase };
    const res = await fetch(gctx.apiUrl + "/replace-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfTok },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(function () { return {}; });
      if (statusEl) statusEl.textContent = "Preview failed: " + (err.detail || res.status);
      return;
    }
    const data = await res.json();
    if (!data.match_count) {
      if (statusEl) statusEl.textContent = "0 matching rows in column '" + field + "'.";
      return;
    }
    if (!window.confirm("Replace '" + query + "' with '" + repl + "' across " + data.match_count + " row(s) in column '" + field + "'? (Audited in AUDIT_FIELD_LOG)")) {
      return;
    }
    const commitRes = await fetch(gctx.apiUrl + "/replace-commit", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfTok },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });
    if (commitRes.ok) {
      const out = await commitRes.json();
      showToast({ message: "Replaced " + out.updated_count + " record(s) (audited)", level: "success" });
      if (statusEl) statusEl.textContent = "Updated " + out.updated_count + " record(s).";
      gctx.grid.replaceData();
    } else {
      const err = await commitRes.json().catch(function () { return {}; });
      if (statusEl) statusEl.textContent = "Commit failed: " + (err.detail || commitRes.status);
    }
  }

  /* ---- Visual Relationships ERD Canvas ---- */
  function initRelationshipsCanvas(canvasEl, edges) {
    if (!canvasEl) return;
    const svg = canvasEl.querySelector("[data-mig-rel-svg]");
    const storageKey = canvasEl.getAttribute("data-rel-storage-key") || "mig_rel_layout";
    const cards = Array.from(canvasEl.querySelectorAll(".mig-rel-card"));

    try {
      const saved = JSON.parse(window.localStorage.getItem(storageKey) || "{}");
      cards.forEach(function (card) {
        const slug = card.getAttribute("data-rel-table");
        if (saved[slug]) {
          card.style.left = saved[slug].left + "px";
          card.style.top = saved[slug].top + "px";
        }
      });
    } catch (_) {}

    function drawEdges() {
      if (!svg) return;
      const cw = Math.max(canvasEl.scrollWidth, canvasEl.clientWidth);
      const ch = Math.max(canvasEl.scrollHeight, canvasEl.clientHeight);
      svg.setAttribute("width", String(cw));
      svg.setAttribute("height", String(ch));
      const cRect = canvasEl.getBoundingClientRect();
      const parts = [];

      (edges || []).forEach(function (ed) {
        const pCard = canvasEl.querySelector('.mig-rel-card[data-rel-table="' + ed.parent_table_slug + '"]');
        const chCard = canvasEl.querySelector('.mig-rel-card[data-rel-table="' + ed.child_table_slug + '"]');
        if (!pCard || !chCard) return;
        const pRow = pCard.querySelector('.mig-rel-col[data-rel-col="' + ed.parent_col + '"]') || pCard.querySelector(".mig-rel-card-header");
        const chRow = chCard.querySelector('.mig-rel-col[data-rel-col="' + ed.child_col + '"]') || chCard.querySelector(".mig-rel-card-header");
        const pr = pCard.getBoundingClientRect();
        const cr = chCard.getBoundingClientRect();
        const pRowR = pRow.getBoundingClientRect();
        const cRowR = chRow.getBoundingClientRect();

        const pTop = pr.top - cRect.top + canvasEl.scrollTop;
        const pBot = pTop + pr.height;
        const cTop = cr.top - cRect.top + canvasEl.scrollTop;
        const cBot = cTop + cr.height;
        const rawPy = (pRowR.top + pRowR.height / 2) - cRect.top + canvasEl.scrollTop;
        const rawCy = (cRowR.top + cRowR.height / 2) - cRect.top + canvasEl.scrollTop;
        const py = Math.max(pTop + 28, Math.min(pBot - 10, rawPy));
        const cy = Math.max(cTop + 28, Math.min(cBot - 10, rawCy));
        const pLeft = pr.left - cRect.left + canvasEl.scrollLeft;
        const pRight = pLeft + pr.width;
        const cLeft = cr.left - cRect.left + canvasEl.scrollLeft;
        const cRight = cLeft + cr.width;

        let x1, x2, stub1, stub2;
        if (pRight <= cLeft) {
          x1 = pRight; stub1 = x1 + 22;
          x2 = cLeft; stub2 = x2 - 22;
        } else if (cRight <= pLeft) {
          x1 = pLeft; stub1 = x1 - 22;
          x2 = cRight; stub2 = x2 + 22;
        } else {
          x1 = pRight; stub1 = x1 + 32;
          x2 = cRight; stub2 = x2 + 32;
        }
        const pathD = "M " + x1 + " " + py + " L " + stub1 + " " + py + " C " + ((stub1 + stub2) / 2) + " " + py + ", " + ((stub1 + stub2) / 2) + " " + cy + ", " + stub2 + " " + cy + " L " + x2 + " " + cy;
        const tip = escapeHtml((ed.name || "FK") + ": " + ed.parent_table + "." + ed.parent_col + " (1) → " + ed.child_table + "." + ed.child_col + " (∞)" + (ed.on_delete ? " [" + ed.on_delete + "]" : ""));
        parts.push('<path d="' + pathD + '" fill="none" stroke="#1d4ed8" stroke-width="2"><title>' + tip + '</title></path>');
        parts.push('<text x="' + (x1 + (stub1 > x1 ? 6 : -14)) + '" y="' + (py - 5) + '" font-size="11" font-weight="700" fill="#1e3a8a">1</text>');
        parts.push('<text x="' + (x2 + (stub2 < x2 ? -15 : 5)) + '" y="' + (cy - 5) + '" font-size="13" font-weight="700" fill="#1e3a8a">&#8734;</text>');
      });
      svg.innerHTML = parts.join("");
    }

    cards.forEach(function (card) {
      const colList = card.querySelector(".mig-rel-cols");
      if (colList) {
        colList.addEventListener("scroll", drawEdges);
      }
      const handle = card.querySelector("[data-rel-drag-handle]");
      if (!handle) return;
      handle.addEventListener("dblclick", function (ev) {
        if (ev.target && ev.target.closest && ev.target.closest("a")) return;
        const url = handle.getAttribute("data-rel-open-url");
        const key = handle.getAttribute("data-rel-open-key");
        const label = handle.getAttribute("data-rel-open-label");
        if (url && window.MigShell && window.MigShell.openDocTab) {
          window.MigShell.openDocTab({ url: url, key: key, label: label, kind: "tables" });
        }
      });
      handle.addEventListener("mousedown", function (ev) {
        if (ev.target && ev.target.closest && ev.target.closest("a")) return;
        ev.preventDefault();
        const startX = ev.clientX;
        const startY = ev.clientY;
        const origL = parseInt(card.style.left, 10) || 0;
        const origT = parseInt(card.style.top, 10) || 0;
        function onMove(mv) {
          card.style.left = Math.max(8, origL + (mv.clientX - startX)) + "px";
          card.style.top = Math.max(8, origT + (mv.clientY - startY)) + "px";
          drawEdges();
        }
        function onUp() {
          document.removeEventListener("mousemove", onMove);
          document.removeEventListener("mouseup", onUp);
          try {
            const layout = {};
            cards.forEach(function (c) {
              layout[c.getAttribute("data-rel-table")] = {
                left: parseInt(c.style.left, 10) || 0,
                top: parseInt(c.style.top, 10) || 0,
              };
            });
            window.localStorage.setItem(storageKey, JSON.stringify(layout));
          } catch (_) {}
        }
        document.addEventListener("mousemove", onMove);
        document.addEventListener("mouseup", onUp);
      });
    });

    canvasEl._migRedrawRelations = drawEdges;
    window.requestAnimationFrame(drawEdges);
  }

  function resetRelationshipsLayout() {
    const ws = document.getElementById("mig-workspace");
    const canvas = ws && ws.querySelector("[data-mig-relationships-canvas]");
    if (!canvas) return;
    const storageKey = canvas.getAttribute("data-rel-storage-key") || "mig_rel_layout";
    try {
      window.localStorage.removeItem(storageKey);
    } catch (_) {}
    const cards = Array.from(canvas.querySelectorAll(".mig-rel-card"));
    cards.forEach(function (card, idx) {
      card.style.left = (36 + (idx % 3) * 290) + "px";
      card.style.top = (32 + Math.floor(idx / 3) * 320) + "px";
    });
    if (canvas._migRedrawRelations) canvas._migRedrawRelations();
  }

  /* ---- MS Access Column Selection, Header Context Menu, Filter Checklist & Governed Paste (FIND-043) ---- */
  function closeColumnContextMenu() {
    document.querySelectorAll(".mig-col-context-menu").forEach(function (el) { el.remove(); });
  }

  function closeColumnFilterPop() {
    document.querySelectorAll(".mig-col-filter-pop").forEach(function (el) { el.remove(); });
  }

  document.addEventListener("click", function (ev) {
    const menu = document.querySelector(".mig-col-context-menu");
    if (menu && !menu.contains(ev.target)) closeColumnContextMenu();
    const fpop = document.querySelector(".mig-col-filter-pop");
    if (fpop && !fpop.contains(ev.target) && !(ev.target && ev.target.closest && ev.target.closest(".mig-col-context-menu"))) {
      closeColumnFilterPop();
    }
  });

  function applyColumnSelectionHighlight(grid, gridEl) {
    if (!gridEl) return;
    const sel = (grid && Array.isArray(grid._migSelectedCols)) ? grid._migSelectedCols : [];
    const selSet = {};
    sel.forEach(function (f) { selSet[f] = true; });
    gridEl.querySelectorAll(".tabulator-col.mig-col-selected, .tabulator-cell.mig-col-selected").forEach(function (el) {
      el.classList.remove("mig-col-selected");
    });
    if (!sel.length) return;
    Object.keys(selSet).forEach(function (fld) {
      gridEl.querySelectorAll('[tabulator-field="' + fld.replace(/"/g, '\\"') + '"]').forEach(function (el) {
        el.classList.add("mig-col-selected");
      });
    });
  }

  function getSelectedColumnsForOp(grid, fallbackField) {
    const sel = (grid && Array.isArray(grid._migSelectedCols)) ? grid._migSelectedCols.filter(function (f) { return f && f !== "__mig_sel"; }) : [];
    if (fallbackField && sel.indexOf(fallbackField) !== -1) return sel;
    if (fallbackField) return [fallbackField];
    return sel;
  }

  function bindColumnOperations(grid, gridEl) {
    if (!grid || !gridEl || grid._migColOpsBound) return;
    grid._migColOpsBound = true;
    grid._migSelectedCols = [];

    grid.on("headerClick", function (ev, col) {
      if (ev && ev.target && ev.target.closest && ev.target.closest(".tabulator-header-filter")) return;
      const fld = col && col.getField ? col.getField() : null;
      if (!fld || fld === "__mig_sel") return;
      const visibleFields = (grid.getColumns() || [])
        .filter(function (c) { const f = c.getField && c.getField(); return f && f !== "__mig_sel" && c.isVisible && c.isVisible(); })
        .map(function (c) { return c.getField(); });
      if (ev && ev.shiftKey && grid._migColAnchor && visibleFields.indexOf(grid._migColAnchor) !== -1) {
        const a = visibleFields.indexOf(grid._migColAnchor);
        const b = visibleFields.indexOf(fld);
        grid._migSelectedCols = visibleFields.slice(Math.min(a, b), Math.max(a, b) + 1);
      } else if (ev && (ev.ctrlKey || ev.metaKey)) {
        const cur = grid._migSelectedCols.slice();
        const idx = cur.indexOf(fld);
        if (idx >= 0) cur.splice(idx, 1);
        else cur.push(fld);
        grid._migSelectedCols = cur;
        grid._migColAnchor = fld;
      } else {
        grid._migSelectedCols = [fld];
        grid._migColAnchor = fld;
      }
      lastFocusedField = fld;
      applyColumnSelectionHighlight(grid, gridEl);
    });

    grid.on("cellClick", function (_e, cell) {
      const fld = cell && cell.getField ? cell.getField() : null;
      if (fld && fld !== "__mig_sel" && grid._migSelectedCols && grid._migSelectedCols.length) {
        grid._migSelectedCols = [];
        applyColumnSelectionHighlight(grid, gridEl);
      }
    });

    grid.on("renderComplete", function () {
      if (grid._migSelectedCols && grid._migSelectedCols.length) {
        applyColumnSelectionHighlight(grid, gridEl);
      }
    });

    gridEl.addEventListener("contextmenu", function (ev) {
      const colEl = ev.target && ev.target.closest && ev.target.closest(".tabulator-header .tabulator-col");
      if (!colEl) return;
      const fld = colEl.getAttribute("tabulator-field");
      if (!fld || fld === "__mig_sel") return;
      ev.preventDefault();
      if (!grid._migSelectedCols || grid._migSelectedCols.indexOf(fld) === -1) {
        grid._migSelectedCols = [fld];
        grid._migColAnchor = fld;
        applyColumnSelectionHighlight(grid, gridEl);
      }
      lastFocusedField = fld;
      openColumnContextMenu(grid, gridEl, fld, ev.clientX, ev.clientY);
    });

    gridEl.addEventListener("dblclick", function (ev) {
      const handle = ev.target && ev.target.closest && ev.target.closest(".tabulator-col-resize-handle");
      if (!handle) return;
      const colEl = handle.previousElementSibling && handle.previousElementSibling.classList && handle.previousElementSibling.classList.contains("tabulator-col")
        ? handle.previousElementSibling
        : (handle.closest && handle.closest(".tabulator-col"));
      const fld = colEl && colEl.getAttribute("tabulator-field");
      if (fld && fld !== "__mig_sel") {
        bestFitColumnWidth(grid, [fld]);
      }
    });
  }

  function bestFitColumnWidth(grid, fields) {
    if (!grid || !fields || !fields.length) return;
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext ? canvas.getContext("2d") : null;
    if (ctx) ctx.font = "13px system-ui, -apple-system, Segoe UI, sans-serif";
    const rows = (grid.getRows && grid.getRows("active")) || [];
    fields.forEach(function (fld) {
      const col = grid.getColumn && grid.getColumn(fld);
      if (!col) return;
      const def = col.getDefinition ? col.getDefinition() : {};
      let maxW = ctx ? ctx.measureText(String(def.title || fld)).width + 44 : (String(def.title || fld).length * 9 + 44);
      for (let i = 0; i < Math.min(rows.length, 200); i++) {
        const d = rows[i].getData ? rows[i].getData() : {};
        const v = d[fld];
        if (v === null || v === undefined) continue;
        const s = String(v);
        const w = ctx ? ctx.measureText(s).width + 26 : (s.length * 8 + 26);
        if (w > maxW) maxW = w;
      }
      const clamped = Math.max(76, Math.min(440, Math.ceil(maxW)));
      if (def) {
        def.width = clamped;
        if (def.minWidth && def.minWidth > clamped) def.minWidth = clamped;
      }
      if (typeof col.setWidth === "function") col.setWidth(clamped);
    });
    if (typeof grid.redraw === "function") grid.redraw();
    showToast({ message: "Auto-fitted " + fields.length + " column(s)", level: "info" });
  }

  function openFieldWidthDialog(grid, fields) {
    closeColumnContextMenu();
    if (!grid || !fields || !fields.length) return;
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    const firstCol = grid.getColumn && grid.getColumn(fields[0]);
    const curW = firstCol && typeof firstCol.getWidth === "function" ? Math.round(firstCol.getWidth()) : 140;
    const titleText = fields.length === 1 ? ((firstCol && firstCol.getDefinition().title) || fields[0]) : (fields.length + " Columns");
    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\'\'">' +
      '<div class="mig-modal-card" style="max-width:360px;">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">' +
      '<strong>Field Width — ' + escapeHtml(titleText) + '</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">&times;</button>' +
      '</div>' +
      '<div class="mig-field"><label>Column Width (px)</label><input type="number" id="mig-fw-px" min="56" max="800" value="' + curW + '"></div>' +
      '<div class="mig-form-footer" style="margin-top:0.65rem;justify-content:space-between;">' +
      '<div style="display:flex;gap:0.35rem;">' +
      '<button type="button" id="mig-fw-best" class="mig-btn mig-btn-secondary">Best Fit</button>' +
      '<button type="button" id="mig-fw-std" class="mig-btn mig-btn-secondary">Standard</button>' +
      '</div>' +
      '<div style="display:flex;gap:0.35rem;">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">Cancel</button>' +
      '<button type="button" id="mig-fw-ok" class="mig-btn mig-btn-primary">OK</button>' +
      '</div></div></div></div>';
    const inp = document.getElementById("mig-fw-px");
    if (inp) { inp.focus(); inp.select(); }
    const bestBtn = document.getElementById("mig-fw-best");
    if (bestBtn) bestBtn.addEventListener("click", function () { bestFitColumnWidth(grid, fields); modal.innerHTML = ""; });
    const stdBtn = document.getElementById("mig-fw-std");
    if (stdBtn) stdBtn.addEventListener("click", function () {
      const initDefs = grid._migInitialColDefs || [];
      fields.forEach(function (fld) {
        const col = grid.getColumn && grid.getColumn(fld);
        const orig = initDefs.find(function (d) { return d && d.field === fld; });
        const targetW = (orig && orig.width) || 140;
        const def = col && col.getDefinition ? col.getDefinition() : null;
        if (def) {
          def.width = targetW;
          if (orig && orig.minWidth) def.minWidth = orig.minWidth;
        }
        if (col && typeof col.setWidth === "function") col.setWidth(targetW);
      });
      if (typeof grid.redraw === "function") grid.redraw();
      showToast({ message: "Reset width for " + fields.length + " column(s)", level: "info" });
      modal.innerHTML = "";
    });
    const okBtn = document.getElementById("mig-fw-ok");
    if (okBtn) okBtn.addEventListener("click", function () {
      const px = Math.max(56, Math.min(800, parseInt((inp && inp.value) || String(curW), 10) || curW));
      fields.forEach(function (fld) {
        const col = grid.getColumn && grid.getColumn(fld);
        const def = col && col.getDefinition ? col.getDefinition() : null;
        if (def) {
          def.width = px;
          if (def.minWidth && def.minWidth > px) def.minWidth = px;
        }
        if (col && typeof col.setWidth === "function") col.setWidth(px);
      });
      if (typeof grid.redraw === "function") grid.redraw();
      showToast({ message: "Set column width to " + px + "px", level: "info" });
      modal.innerHTML = "";
    });
  }

  function clearColumnFilter(grid, field) {
    if (!grid || !field) return;
    try {
      if (typeof grid.setHeaderFilterValue === "function") grid.setHeaderFilterValue(field, "");
    } catch (_) {}
    const curFilters = (grid.getFilters && grid.getFilters()) || [];
    const remaining = curFilters.filter(function (f) { return f && f.field !== field; });
    if (remaining.length !== curFilters.length) {
      if (remaining.length) grid.setFilter(remaining);
      else grid.clearFilter();
    }
    showToast({ message: "Cleared filter on " + field, level: "info" });
  }

  async function openColumnFilterChecklist(grid, gridEl, field, anchorX, anchorY) {
    closeColumnContextMenu();
    closeColumnFilterPop();
    const gctx = getActiveWorkspaceGrid();
    const col = grid.getColumn && grid.getColumn(field);
    const title = (col && col.getDefinition && col.getDefinition().title) || field;

    let values = [];
    let hasBlank = false;
    let truncated = false;
    if (gctx && gctx.apiUrl) {
      try {
        const res = await fetch(gctx.apiUrl + "/distinct/" + encodeURIComponent(field) + "?limit=200", { credentials: "same-origin" });
        if (res.ok) {
          const data = await res.json();
          values = Array.isArray(data.values) ? data.values : [];
          hasBlank = !!data.has_blank;
          truncated = !!data.truncated;
        }
      } catch (_) {}
    } else {
      const seen = {};
      ((grid.getData && grid.getData()) || []).forEach(function (row) {
        const v = row ? row[field] : null;
        if (v === null || v === undefined || String(v) === "") {
          hasBlank = true;
        } else {
          seen[String(v)] = true;
        }
      });
      values = Object.keys(seen).sort();
    }

    // Check existing in_list filter on this column
    let preCheckedSet = null;
    const curFilters = (grid.getFilters && grid.getFilters()) || [];
    const existingIn = curFilters.find(function (f) { return f && f.field === field && f.type === "in_list"; });
    if (existingIn && existingIn.value) {
      try {
        const parsed = typeof existingIn.value === "string" ? JSON.parse(existingIn.value) : existingIn.value;
        if (Array.isArray(parsed)) {
          preCheckedSet = {};
          parsed.forEach(function (x) { preCheckedSet[String(x)] = true; });
        }
      } catch (_) {}
    }

    const pop = document.createElement("div");
    pop.className = "mig-col-filter-pop";
    pop.setAttribute("role", "dialog");
    pop.setAttribute("aria-label", "Filter " + title);
    pop.style.left = Math.max(8, Math.min(window.innerWidth - 280, anchorX)) + "px";
    pop.style.top = Math.max(8, Math.min(window.innerHeight - 340, anchorY)) + "px";

    const allKeys = (hasBlank ? ["__NULL__"] : []).concat(values);
    const rowsHtml = allKeys.map(function (k) {
      const lbl = k === "__NULL__" ? "(Blanks)" : k;
      const checked = preCheckedSet === null || !!preCheckedSet[k];
      return '<label class="mig-col-filter-row" data-cf-label="' + escapeHtml(lbl.toLowerCase()) + '">' +
        '<input type="checkbox" data-cf-val="' + escapeHtml(k) + '"' + (checked ? " checked" : "") + '>' +
        '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">' + escapeHtml(lbl) + '</span>' +
        '</label>';
    }).join("");

    pop.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;">' +
      '<strong style="font-size:0.82rem;">Filter: ' + escapeHtml(title) + '</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" data-cf-close>&times;</button>' +
      '</div>' +
      '<input type="text" id="mig-cf-search" placeholder="Search values..." autocomplete="off" style="height:26px;font-size:0.78rem;margin:0;padding:0.15rem 0.45rem;">' +
      '<label class="mig-col-filter-row" style="font-weight:600;padding:0 0.2rem;"><input type="checkbox" id="mig-cf-all"' + (preCheckedSet === null ? " checked" : "") + '><span>(Select All)</span></label>' +
      '<div class="mig-col-filter-list">' + (rowsHtml || '<div style="font-size:0.78rem;color:var(--mig-text-muted);padding:0.25rem;">No values found.</div>') + '</div>' +
      (truncated ? '<div style="font-size:0.71rem;color:var(--mig-text-muted);">Showing first 200 distinct values.</div>' : '') +
      '<div style="display:flex;justify-content:space-between;gap:0.3rem;">' +
      '<button type="button" class="mig-btn mig-btn-secondary" data-cf-clear>Clear</button>' +
      '<div style="display:flex;gap:0.3rem;">' +
      '<button type="button" class="mig-btn mig-btn-secondary" data-cf-close>Cancel</button>' +
      '<button type="button" class="mig-btn mig-btn-primary" data-cf-apply>Apply</button>' +
      '</div></div>';

    document.body.appendChild(pop);

    const searchInp = pop.querySelector("#mig-cf-search");
    const allCb = pop.querySelector("#mig-cf-all");
    const itemCbs = function () { return Array.from(pop.querySelectorAll("input[data-cf-val]")); };

    if (searchInp) {
      searchInp.focus();
      searchInp.addEventListener("input", function () {
        const q = searchInp.value.trim().toLowerCase();
        pop.querySelectorAll("[data-cf-label]").forEach(function (lbl) {
          const match = !q || lbl.getAttribute("data-cf-label").indexOf(q) !== -1;
          lbl.hidden = !match;
        });
      });
    }
    if (allCb) {
      allCb.addEventListener("change", function () {
        itemCbs().forEach(function (cb) {
          const row = cb.closest("[data-cf-label]");
          if (!row || !row.hidden) cb.checked = allCb.checked;
        });
      });
    }
    pop.querySelectorAll("[data-cf-close]").forEach(function (b) {
      b.addEventListener("click", closeColumnFilterPop);
    });
    const clrBtn = pop.querySelector("[data-cf-clear]");
    if (clrBtn) {
      clrBtn.addEventListener("click", function () {
        closeColumnFilterPop();
        clearColumnFilter(grid, field);
      });
    }
    const appBtn = pop.querySelector("[data-cf-apply]");
    if (appBtn) {
      appBtn.addEventListener("click", function () {
        const cbs = itemCbs();
        const checkedVals = cbs.filter(function (cb) { return cb.checked; }).map(function (cb) { return cb.getAttribute("data-cf-val"); });
        closeColumnFilterPop();
        const otherFilters = ((grid.getFilters && grid.getFilters()) || []).filter(function (f) { return f && f.field !== field; });
        if (checkedVals.length === cbs.length && !truncated) {
          if (otherFilters.length) grid.setFilter(otherFilters);
          else grid.clearFilter();
          showToast({ message: "Cleared filter on " + title, level: "info" });
          return;
        }
        const nextFilters = otherFilters.concat([{ field: field, type: "in_list", value: JSON.stringify(checkedVals) }]);
        grid.setFilter(nextFilters);
        showToast({ message: "Filtered " + title + " (" + checkedVals.length + " value(s))", level: "info" });
      });
    }
  }

  function copySelectedColumnsAsTsv(grid, fields) {
    const gctx = getActiveWorkspaceGrid();
    const activeGrid = grid || (gctx && gctx.grid);
    if (!activeGrid) return false;
    const cols = (fields && fields.length ? fields : (activeGrid._migSelectedCols || []))
      .filter(function (f) { return f && f !== "__mig_sel"; })
      .map(function (f) { return activeGrid.getColumn && activeGrid.getColumn(f); })
      .filter(function (c) { return !!c; });
    if (!cols.length) return false;
    const rows = (activeGrid.getRows && activeGrid.getRows("active")) || [];
    const header = cols.map(function (c) { return (c.getDefinition().title || c.getField()).replace(/\t|\r?\n/g, " "); }).join("\t");
    const bodyLines = rows.map(function (r) {
      const d = r.getData ? r.getData() : {};
      return cols.map(function (c) {
        const v = d[c.getField()];
        return v === null || v === undefined ? "" : String(v).replace(/\t|\r?\n/g, " ");
      }).join("\t");
    });
    const tsv = [header].concat(bodyLines).join("\n");
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(tsv).catch(function () {});
    } else {
      const ta = document.createElement("textarea");
      ta.value = tsv;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch (_) {}
      ta.remove();
    }
    showToast({ message: "Copied " + cols.length + " column(s) (" + rows.length + " row(s)) to clipboard", level: "info" });
    return true;
  }

  function openColumnPasteModal(grid, field) {
    closeColumnContextMenu();
    const gctx = getActiveWorkspaceGrid();
    if (!gctx || !gctx.apiUrl || gctx.grid._migReadOnly) {
      showToast({ message: "Column paste is only available on editable tables.", level: "info" });
      return;
    }
    const edFields = Array.isArray(gctx.grid._migEditableFields) ? gctx.grid._migEditableFields : [];
    const fieldMeta = edFields.find(function (f) { return f.field === field; });
    if (!fieldMeta) {
      showToast({ message: "Column '" + field + "' is read-only.", level: "warning" });
      return;
    }
    const selRows = (grid.getSelectedRows && grid.getSelectedRows()) || [];
    const targetRows = selRows.length ? selRows : ((grid.getRows && grid.getRows("active")) || []);
    if (!targetRows.length) {
      showToast({ message: "No rows available to paste into.", level: "info" });
      return;
    }
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    const scopeLabel = selRows.length ? (selRows.length + " selected row(s)") : (targetRows.length + " visible row(s) from top");

    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\'\'">' +
      '<div class="mig-modal-card" style="max-width:600px;">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;">' +
      '<strong>Paste Values into Column: ' + escapeHtml(fieldMeta.title || field) + '</strong>' +
      '<button type="button" class="mig-btn mig-btn-ghost" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">&times;</button>' +
      '</div>' +
      '<p class="mig-page-subtitle" style="margin:0 0 0.45rem;">Paste one value per line (e.g. from Excel) targeting <strong>' + escapeHtml(scopeLabel) + '</strong>. Changes commit atomically with VERSION check &amp; AUDIT_FIELD_LOG.</p>' +
      '<textarea id="mig-cp-input" rows="5" placeholder="Paste values here (one per line)..." style="width:100%;font-size:0.82rem;font-family:var(--mig-font-mono);margin:0;"></textarea>' +
      '<div id="mig-cp-preview" style="max-height:190px;overflow-y:auto;margin-top:0.35rem;"></div>' +
      '<div id="mig-cp-err" style="font-size:0.8rem;color:var(--mig-danger);min-height:16px;margin-top:0.25rem;"></div>' +
      '<div class="mig-form-footer" style="margin-top:0.45rem;">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\'modal-container\').innerHTML=\'\'">Cancel</button>' +
      '<button type="button" id="mig-cp-commit" class="mig-btn mig-btn-primary" disabled>Commit Paste</button>' +
      '</div></div></div>';

    const ta = document.getElementById("mig-cp-input");
    const prevEl = document.getElementById("mig-cp-preview");
    const errEl = document.getElementById("mig-cp-err");
    const commitBtn = document.getElementById("mig-cp-commit");
    let stagedItems = [];

    function coerceVal(rawLine) {
      const trimmed = rawLine.trim();
      if (trimmed === "") return null;
      if (fieldMeta.boolean_neg1_to_1) {
        const low = trimmed.toLowerCase();
        if (low === "1" || low === "true" || low === "yes") return 1;
        if (low === "0" || low === "false" || low === "no") return 0;
        return trimmed;
      }
      if (fieldMeta.py_type === "int") {
        return /^-?\d+$/.test(trimmed) ? parseInt(trimmed, 10) : trimmed;
      }
      if (fieldMeta.py_type === "float" || fieldMeta.py_type === "Decimal") {
        if (/^-?(?:\d+\.?\d*|\.\d+)$/.test(trimmed)) {
          const n = Number(trimmed);
          if (isFinite(n)) return n;
        }
        return trimmed;
      }
      return rawLine.replace(/\r$/, "");
    }

    function updatePreview() {
      if (errEl) errEl.textContent = "";
      const raw = (ta && ta.value) || "";
      if (!raw.length) {
        stagedItems = [];
        if (prevEl) prevEl.innerHTML = "";
        if (commitBtn) { commitBtn.disabled = true; commitBtn.textContent = "Commit Paste"; }
        return;
      }
      const lines = raw.replace(/\r\n/g, "\n").split("\n");
      const count = Math.min(lines.length, targetRows.length);
      stagedItems = [];
      const tableRows = [];
      for (let i = 0; i < count; i++) {
        const d = targetRows[i].getData ? targetRows[i].getData() : {};
        const pkKey = gctx.grid._migPkField || (d.id !== undefined ? "id" : Object.keys(d)[0]);
        const pkVal = d[pkKey];
        const ver = d.version !== undefined ? d.version : 1;
        const curV = d[field];
        const nextV = coerceVal(lines[i]);
        stagedItems.push({ id: pkVal, version: ver, value: nextV });
        if (i < 50) {
          tableRows.push(
            '<tr><td>' + escapeHtml(pkVal) + '</td><td>' + escapeHtml(curV == null ? "" : curV) + '</td><td><strong>' + escapeHtml(nextV == null ? "(blank)" : nextV) + '</strong></td></tr>'
          );
        }
      }
      const extraNote = lines.length > targetRows.length
        ? '<div style="font-size:0.75rem;color:var(--mig-warning);margin-bottom:0.25rem;">Note: ' + lines.length + ' lines pasted, matching first ' + count + ' available row(s).</div>'
        : "";
      if (prevEl) {
        prevEl.innerHTML = extraNote +
          '<table class="mig-col-paste-table"><thead><tr><th>ID</th><th>Current</th><th>New Value</th></tr></thead><tbody>' +
          tableRows.join("") + '</tbody></table>';
      }
      if (commitBtn) {
        commitBtn.disabled = stagedItems.length === 0;
        commitBtn.textContent = "Commit " + stagedItems.length + " Row(s)";
      }
    }

    if (ta) {
      ta.focus();
      ta.addEventListener("paste", function (ev) {
        const clip = ev.clipboardData && typeof ev.clipboardData.getData === "function" ? ev.clipboardData.getData("text") : "";
        if (clip && /\r?\n$/.test(clip) && ta.value === "") {
          ev.preventDefault();
          ta.value = clip.replace(/\r?\n$/, "");
          updatePreview();
        }
      });
      ta.addEventListener("input", updatePreview);
    }
    if (commitBtn) {
      commitBtn.addEventListener("click", async function () {
        if (!stagedItems.length) return;
        commitBtn.disabled = true;
        if (errEl) errEl.textContent = "";
        const csrfMatch = document.cookie.match(/(?:^|;\s*)mig_csrf=([^;]+)/);
        const csrfTok = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";
        const res = await fetch(gctx.apiUrl + "/bulk-paste", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfTok },
          credentials: "same-origin",
          body: JSON.stringify({ field: field, items: stagedItems }),
        });
        if (res.ok) {
          const out = await res.json().catch(function () { return { updated: stagedItems.length }; });
          modal.innerHTML = "";
          showToast({ message: "Pasted " + out.updated + " value(s) into " + (fieldMeta.title || field) + " (audited)", level: "success" });
          if (typeof gctx.grid.deselectRow === "function") gctx.grid.deselectRow();
          gctx.grid.setData(gctx.apiUrl);
        } else {
          const err = await res.json().catch(function () { return {}; });
          if (errEl) errEl.textContent = (res.status === 409 ? "Concurrency conflict: " : "Paste failed: ") + (typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail || res.status));
          commitBtn.disabled = false;
        }
      });
    }
  }

  function openColumnContextMenu(grid, gridEl, field, clientX, clientY) {
    closeColumnContextMenu();
    closeColumnFilterPop();
    const gctx = getActiveWorkspaceGrid();
    const col = grid.getColumn && grid.getColumn(field);
    const colDef = col && col.getDefinition ? col.getDefinition() : {};
    const title = colDef.title || field;
    const selFields = getSelectedColumnsForOp(grid, field);
    const multi = selFields.length > 1;
    const isEditableTable = !!(gctx && gctx.apiUrl && !grid._migReadOnly);
    const edFields = Array.isArray(grid._migEditableFields) ? grid._migEditableFields : [];
    const isColEditable = isEditableTable && edFields.some(function (f) { return f.field === field; });
    const anyFrozen = (grid.getColumnDefinitions ? grid.getColumnDefinitions() : []).some(function (d) { return d && d.field !== "__mig_sel" && d.frozen; });

    const menu = document.createElement("div");
    menu.className = "mig-col-context-menu";
    menu.setAttribute("role", "menu");
    menu.setAttribute("data-mig-col-menu", field);

    function addHeader(txt) {
      const h = document.createElement("div");
      h.className = "mig-col-menu-header";
      h.textContent = txt;
      menu.appendChild(h);
    }
    function addSep() {
      const s = document.createElement("div");
      s.className = "mig-col-menu-sep";
      menu.appendChild(s);
    }
    function addItem(label, onClick, opts) {
      const o = opts || {};
      const b = document.createElement("button");
      b.type = "button";
      b.className = "mig-col-menu-item";
      b.setAttribute("role", "menuitem");
      if (o.action) b.setAttribute("data-col-action", o.action);
      if (o.disabled) b.disabled = true;
      b.textContent = label;
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        closeColumnContextMenu();
        onClick();
      });
      menu.appendChild(b);
    }

    addHeader(multi ? (selFields.length + " Columns Selected") : ("Column: " + title));
    addItem("Sort A \u2192 Z", function () { grid.setSort(field, "asc"); showToast({ message: "Sorted by " + title + " (A\u2192Z)", level: "info" }); }, { action: "sort_asc" });
    addItem("Sort Z \u2192 A", function () { grid.setSort(field, "desc"); showToast({ message: "Sorted by " + title + " (Z\u2192A)", level: "info" }); }, { action: "sort_desc" });
    addItem("Clear Sort", function () { if (grid.clearSort) grid.clearSort(); showToast({ message: "Sort cleared", level: "info" }); }, { action: "clear_sort" });
    addSep();
    addItem("Filter by Values\u2026", function () { openColumnFilterChecklist(grid, gridEl, field, clientX, clientY); }, { action: "filter_values" });
    addItem("Clear Filter from " + title, function () { clearColumnFilter(grid, field); }, { action: "clear_col_filter" });
    addSep();
    addItem(multi ? ("Freeze " + selFields.length + " Columns") : (colDef.frozen ? "Unfreeze Column" : "Freeze Column"), function () {
      const defs = (grid.getColumnDefinitions ? grid.getColumnDefinitions() : []) || [];
      const targetFrozen = multi ? true : !colDef.frozen;
      const nextDefs = defs.map(function (orig) {
        const d = Object.assign({}, orig);
        if (selFields.indexOf(d.field) !== -1) d.frozen = targetFrozen;
        return d;
      });
      _applyGridColumnDefsSafely(grid, _reorderFrozenColumnsLeft(nextDefs));
      showToast({ message: (targetFrozen ? "Frozen " : "Unfrozen ") + (multi ? selFields.length + " columns" : title), level: "info" });
    }, { action: "freeze" });
    if (anyFrozen) {
      addItem("Unfreeze All Columns", function () {
        const defs = (grid.getColumnDefinitions ? grid.getColumnDefinitions() : []) || [];
        const nextDefs = defs.map(function (orig) {
          const d = Object.assign({}, orig);
          if (d.field !== "__mig_sel") d.frozen = false;
          return d;
        });
        _applyGridColumnDefsSafely(grid, nextDefs);
        showToast({ message: "All columns unfrozen", level: "info" });
      }, { action: "unfreeze_all" });
    }
    addItem(multi ? ("Hide " + selFields.length + " Columns") : "Hide Column", function () {
      selFields.forEach(function (f) {
        const c = grid.getColumn && grid.getColumn(f);
        if (c && typeof c.hide === "function") c.hide();
      });
      grid._migSelectedCols = [];
      applyColumnSelectionHighlight(grid, gridEl);
      showToast({ message: "Hidden " + (multi ? selFields.length + " columns" : title), level: "info" });
    }, { action: "hide" });
    addItem("Unhide Fields\u2026", function () {
      if (gridEl && gridEl.id) {
        const anchor = { getBoundingClientRect: function () { return { left: clientX, bottom: clientY }; } };
        toggleColumnChooser(anchor, "#" + gridEl.id);
      }
    }, { action: "unhide" });
    addItem("Reset Columns", function () {
      if (Array.isArray(grid._migInitialColDefs) && grid._migInitialColDefs.length) {
        const resetDefs = grid._migInitialColDefs.map(function (d) { return Object.assign({}, d); });
        _applyGridColumnDefsSafely(grid, resetDefs);
        grid._migSelectedCols = [];
        applyColumnSelectionHighlight(grid, gridEl);
        showToast({ message: "Columns reset to default layout", level: "info" });
      }
    }, { action: "reset_cols" });
    addSep();
    addItem("Best Fit Width", function () { bestFitColumnWidth(grid, selFields); }, { action: "best_fit" });
    addItem("Field Width\u2026", function () { openFieldWidthDialog(grid, selFields); }, { action: "field_width" });
    addSep();
    addItem(multi ? ("Copy " + selFields.length + " Columns") : "Copy Column", function () { copySelectedColumnsAsTsv(grid, selFields); }, { action: "copy_col" });
    addItem((isColEditable ? "Find / Replace in " : "Find in ") + title + "\u2026", function () { openFindReplaceDialog(isColEditable ? "replace" : "find", field); }, { action: "find_col" });
    if (isColEditable) {
      addItem("Bulk Update Selected Rows\u2026", function () { openBulkUpdateModal(field); }, { action: "bulk_update_col" });
      addItem("Paste Values into " + title + "\u2026", function () { openColumnPasteModal(grid, field); }, { action: "paste_col" });
    }

    document.body.appendChild(menu);
    const mr = menu.getBoundingClientRect();
    menu.style.left = Math.max(8, Math.min(window.innerWidth - mr.width - 8, clientX)) + "px";
    menu.style.top = Math.max(8, Math.min(window.innerHeight - mr.height - 8, clientY)) + "px";
  }

  function copySelectedRowsAsTsv() {
    const gctx = getActiveWorkspaceGrid();
    if (!gctx || typeof gctx.grid.getSelectedRows !== "function") return false;
    const selRows = gctx.grid.getSelectedRows() || [];
    if (!selRows.length) return false;
    const cols = (gctx.grid.getColumns() || []).filter(function (c) {
      const d = c.getDefinition ? c.getDefinition() : {};
      return d.field && d.field !== "__mig_sel" && c.isVisible && c.isVisible();
    });
    if (!cols.length) return false;
    const header = cols.map(function (c) { return (c.getDefinition().title || c.getField()).replace(/\t|\r?\n/g, " "); }).join("\t");
    const bodyLines = selRows.map(function (r) {
      const d = r.getData() || {};
      return cols.map(function (c) {
        const v = d[c.getField()];
        return v === null || v === undefined ? "" : String(v).replace(/\t|\r?\n/g, " ");
      }).join("\t");
    });
    const tsv = [header].concat(bodyLines).join("\n");
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      navigator.clipboard.writeText(tsv).catch(function () {});
    } else {
      const ta = document.createElement("textarea");
      ta.value = tsv;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch (_) {}
      ta.remove();
    }
    showToast({ message: "Copied " + selRows.length + " row(s) to clipboard", level: "info" });
    return true;
  }

  document.addEventListener("keydown", function (ev) {
    if ((ev.ctrlKey || ev.metaKey) && ev.key === "F1") {
      ev.preventDefault();
      toggleRibbonCollapse();
    } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "f" || ev.key === "F") && !ev.shiftKey) {
      ev.preventDefault();
      openFindReplaceDialog("find");
    } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "h" || ev.key === "H")) {
      ev.preventDefault();
      openFindReplaceDialog("replace");
    } else if ((ev.ctrlKey || ev.metaKey) && (ev.key === "c" || ev.key === "C") && !ev.shiftKey) {
      const ae = document.activeElement;
      const inEditable = ae && (
        (ae.tagName === "INPUT" && ae.type !== "checkbox" && ae.type !== "radio" && ae.type !== "button") ||
        ae.tagName === "TEXTAREA" ||
        ae.isContentEditable
      );
      const hasTextSel = window.getSelection && String(window.getSelection()).length > 0;
      if (!inEditable && !hasTextSel && (copySelectedRowsAsTsv() || copySelectedColumnsAsTsv())) {
        ev.preventDefault();
      }
    } else if (ev.shiftKey && ev.key === "F2") {
      ev.preventDefault();
      openZoomBox();
    } else if (ev.key === "Escape") {
      closeFindDialog();
      closeColumnContextMenu();
      closeColumnFilterPop();
    }
  });

  function selectDesignField(rowEl) {
    if (!rowEl) return;
    const shell = rowEl.closest(".mig-design-shell") || document;
    const idx = rowEl.getAttribute("data-field-idx");
    if (idx === null) return;
    shell.querySelectorAll("[data-mig-design-field-row]").forEach(function (r) {
      r.classList.toggle("is-selected", r === rowEl);
    });
    const strong = rowEl.querySelector("strong");
    const titleEl = shell.querySelector("[data-mig-selected-field-title]");
    if (titleEl && strong) {
      titleEl.textContent = strong.textContent || "";
    }
    shell.querySelectorAll("[data-mig-field-panel]").forEach(function (panel) {
      const show = panel.getAttribute("data-field-idx") === idx;
      panel.hidden = !show;
      panel.style.display = show ? "" : "none";
    });
  }

  function computeActiveCommandCaps() {
    const ws = document.getElementById("mig-workspace");
    const hasWorkspace = !!(ws && !ws.hidden && ws.innerHTML.trim() !== "");
    if (!hasWorkspace) {
      return {
        view_switcher: false,
        view_datasheet: false,
        view_design: false,
        view_sql: false,
        save: false,
        refresh: false,
        sort_filter: false,
        new_record: false,
        delete_record: false,
        bulk_update: false,
        grid_cols: false,
        find: false,
        replace: false,
        goto: false,
      };
    }

    const path = window.location.pathname || "";
    const activeDesign = ws.querySelector("[data-mig-design-view]");
    const isDesign = !!activeDesign;
    const designKind = activeDesign ? (activeDesign.getAttribute("data-design-kind") || "") : "";
    const isTable = !isDesign && /\/tables\/[^/?#]+/.test(path);
    const isQuery = !isDesign && /\/queries\/[^/?#]+/.test(path);
    const isForm = !isDesign && /\/forms\/[^/?#]+/.test(path);
    const isReport = !isDesign && /\/reports\/[^/?#]+/.test(path);
    const isRelationships = /\/relationships\b/.test(path);
    const isExternalData = /\/external-data\b/.test(path);
    const isMacro = !isDesign && /\/macros\/[^/?#]+/.test(path);

    const gctx = getActiveWorkspaceGrid();
    const hasGrid = !!gctx;
    const navBar = ws.querySelector("[data-mig-record-nav-bar]");
    const hasRecordNav = !!navBar;
    const canNew = !!(navBar && navBar.querySelector('[data-nav-action="new"]:not([disabled])'));
    const tableWritable = !!(gctx && gctx.apiUrl && !gctx.grid._migReadOnly && canNew);

    const form = getActiveBoundForm();
    const hasBoundForm = !!form;
    const formEditable = !!(form && form.getAttribute("data-can-edit") !== "false");
    const formAction = (form && form.getAttribute("action")) || "";
    const formParts = formAction.split("/forms/");
    const formHasPk = formParts.length >= 2 && formParts[1].indexOf("/") !== -1;

    const isTableOrQuery = isTable || isQuery || (isDesign && (designKind === "tables" || designKind === "queries"));
    const isQueryContext = isQuery || (isDesign && designKind === "queries");

    return {
      view_switcher: isTableOrQuery,
      view_datasheet: isTableOrQuery,
      view_design: isTableOrQuery,
      view_sql: isQueryContext,
      save: formEditable || tableWritable,
      refresh: isTable || isQuery || isForm || isReport || isDesign || isRelationships,
      sort_filter: !isDesign && !isReport && !isRelationships && !isExternalData && !isMacro && (
        hasGrid || !!(navBar && navBar.getAttribute("data-form-base-url"))
      ),
      new_record: !isDesign && canNew,
      delete_record: !isDesign && ((formEditable && formHasPk) || tableWritable),
      bulk_update: !isDesign && tableWritable,
      grid_cols: !isDesign && hasGrid,
      find: !isDesign && !isRelationships && !isExternalData && !isMacro && (hasGrid || hasBoundForm || isReport),
      replace: !isDesign && (tableWritable || formEditable),
      goto: !isDesign && (hasGrid || hasRecordNav),
    };
  }

  function syncCommandStates() {
    const caps = computeActiveCommandCaps();
    document.querySelectorAll("[data-mig-cmd]").forEach(function (el) {
      const cmd = el.getAttribute("data-mig-cmd");
      if (!cmd || !Object.prototype.hasOwnProperty.call(caps, cmd)) return;
      const enabled = !!caps[cmd];
      if (el.tagName === "DETAILS") {
        el.classList.toggle("is-disabled", !enabled);
        if (!enabled) {
          el.open = false;
        }
        const sum = el.querySelector(":scope > summary");
        if (sum) {
          sum.setAttribute("aria-disabled", enabled ? "false" : "true");
          if (!enabled) {
            sum.setAttribute("tabindex", "-1");
          } else {
            sum.removeAttribute("tabindex");
          }
        }
      } else {
        el.disabled = !enabled;
        el.setAttribute("aria-disabled", enabled ? "false" : "true");
      }
    });
  }

  document.addEventListener("click", function (ev) {
    const sum = ev.target && ev.target.closest && ev.target.closest("details[data-mig-cmd].is-disabled > summary");
    if (sum) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }, true);

  window.addEventListener("popstate", function () {
    window.setTimeout(syncCommandStates, 50);
  });

  function ribbonSwitchDesignView(targetMode) {
    const ws = document.getElementById("mig-workspace");
    const activeDesign = ws && ws.querySelector("[data-mig-design-view]");
    const curPath = window.location.pathname || "";

    // Close open ribbon dropdown
    document.querySelectorAll("details[data-mig-ribbon-menu][open]").forEach(function (d) {
      d.open = false;
    });

    let kind = "";
    let slug = "";
    let prefix = "";
    let title = "";

    if (activeDesign) {
      kind = activeDesign.getAttribute("data-design-kind") || "";
      slug = activeDesign.getAttribute("data-design-slug") || "";
      title = activeDesign.getAttribute("data-design-title") || slug;
      const dsUrl = activeDesign.getAttribute("data-datasheet-url") || "";
      const mP = dsUrl.match(/^(.*)\/(tables|queries)\/[^/]+$/);
      prefix = mP ? mP[1] : "";
    } else {
      const m = curPath.match(/^(.*)\/(tables|queries)\/([^/?#]+)/);
      if (m) {
        prefix = m[1];
        kind = m[2];
        slug = m[3];
        const navLink = document.querySelector('[data-tab-key="' + kind + ':' + slug + '"]');
        title = (navLink && navLink.getAttribute("data-tab-label")) || slug;
      }
    }

    if (!kind || !slug) {
      showToast({
        message: "Open a Table or Query first to switch between Datasheet and Design View.",
        level: "info",
      });
      return;
    }

    let url = "";
    let tabKey = "";
    let tabLabel = "";
    let tabKind = kind;
    if (targetMode === "datasheet") {
      url = prefix + "/" + kind + "/" + slug;
      tabKey = kind + ":" + slug;
      tabLabel = title;
      tabKind = kind;
    } else if (targetMode === "sql") {
      if (kind !== "queries") {
        showToast({ message: "SQL View is available for Saved Queries.", level: "info" });
        return;
      }
      url = prefix + "/design/queries/" + slug + "?view=sql";
      tabKey = "design:queries:" + slug;
      tabLabel = title + " (Design)";
      tabKind = "design";
    } else {
      url = prefix + "/design/" + kind + "/" + slug;
      tabKey = "design:" + kind + ":" + slug;
      tabLabel = title + " (Design)";
      tabKind = "design";
    }

    if (typeof openDocTab === "function") {
      openDocTab({ url: url, key: tabKey, label: tabLabel, kind: tabKind, forceReload: true });
    } else if (window.htmx) {
      window.htmx.ajax("GET", url, { target: "#mig-workspace", swap: "innerHTML" });
      window.history.pushState({}, "", url);
    } else {
      window.location.href = url;
    }
  }

  function initQueryJoinDiagram(canvasEl, joins) {
    if (!canvasEl || !Array.isArray(joins) || !joins.length) return;
    const svg = canvasEl.querySelector("[data-mig-qjoin-svg]");
    if (!svg) return;
    const ns = "http://www.w3.org/2000/svg";
    const cards = {};
    canvasEl.querySelectorAll("[data-qjoin-source]").forEach(function (c) {
      const k = (c.getAttribute("data-qjoin-source") || "").toLowerCase();
      cards[k] = c;
    });
    const rect = canvasEl.getBoundingClientRect();
    const w = Math.max(canvasEl.scrollWidth, rect.width || 600);
    const h = Math.max(canvasEl.scrollHeight, 210);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(h));
    svg.innerHTML =
      '<defs><marker id="mig-qjoin-arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">' +
      '<polygon points="0 0, 8 3, 0 6" fill="#1d4ed8"/></marker></defs>';

    joins.forEach(function (j) {
      const lc = cards[String(j.left_source || "").toLowerCase()];
      const rc = cards[String(j.right_source || "").toLowerCase()];
      if (!lc || !rc) return;
      const x1 = lc.offsetLeft + lc.offsetWidth;
      const y1 = lc.offsetTop + Math.min(54, lc.offsetHeight / 2);
      const x2 = rc.offsetLeft;
      const y2 = rc.offsetTop + Math.min(54, rc.offsetHeight / 2);
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", String(x1));
      line.setAttribute("y1", String(y1));
      line.setAttribute("x2", String(x2));
      line.setAttribute("y2", String(y2));
      line.setAttribute("stroke", j.join_type === "INNER" ? "#64748b" : "#1d4ed8");
      line.setAttribute("stroke-width", "2");
      if (j.join_type === "LEFT") {
        line.setAttribute("marker-end", "url(#mig-qjoin-arrow)");
      } else if (j.join_type === "RIGHT") {
        line.setAttribute("x1", String(x2));
        line.setAttribute("x2", String(x1));
        line.setAttribute("marker-end", "url(#mig-qjoin-arrow)");
      }
      svg.appendChild(line);
    });
  }

  function copySqlBlock(btnEl) {
    const card = btnEl && btnEl.closest(".mig-card");
    const code = card && card.querySelector("pre code");
    if (!code) return;
    const text = code.textContent || "";
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        showToast({ message: "SQL copied to clipboard.", level: "success" });
      });
    }
  }

  window.MigShell = {
    filterNavigationPane: filterNavigationPane,
    clearNavigationSearch: clearNavigationSearch,
    switchNavCategory: switchNavCategory,
    toggleSidebar: toggleSidebar,
    showToast: showToast,
    activateTab: activateTab,
    mountTabulator: mountTabulator,
    destroyTabulatorsIn: destroyTabulatorsIn,
    openDocTab: openDocTab,
    activateDocTab: activateDocTab,
    closeDocTab: closeDocTab,
    closeActiveDocTab: closeActiveDocTab,
    closeOtherDocTabs: closeOtherDocTabs,
    saveAndCloseDocTab: saveAndCloseDocTab,
    navigateActiveDocTab: navigateActiveDocTab,
    jumpFormRecord: jumpFormRecord,
    searchFormRecords: searchFormRecords,
    attachGridRecordNav: attachGridRecordNav,
    toggleColumnChooser: toggleColumnChooser,
    applyListHeaderControls: applyListHeaderControls,
    switchRibbonTab: switchRibbonTab,
    toggleRibbonCollapse: toggleRibbonCollapse,
    ribbonSort: ribbonSort,
    ribbonRemoveSort: ribbonRemoveSort,
    ribbonFilterSelection: ribbonFilterSelection,
    ribbonToggleFilter: ribbonToggleFilter,
    ribbonClearFilters: ribbonClearFilters,
    ribbonRefresh: ribbonRefresh,
    ribbonNewRecord: ribbonNewRecord,
    ribbonSaveRecord: ribbonSaveRecord,
    ribbonDeleteRecord: ribbonDeleteRecord,
    ribbonHideShowFields: ribbonHideShowFields,
    ribbonToggleFreezeField: ribbonToggleFreezeField,
    ribbonGoTo: ribbonGoTo,
    ribbonSelectAll: ribbonSelectAll,
    openBulkUpdateModal: openBulkUpdateModal,
    copySelectedRowsAsTsv: copySelectedRowsAsTsv,
    copySelectedColumnsAsTsv: copySelectedColumnsAsTsv,
    openColumnContextMenu: openColumnContextMenu,
    openColumnFilterChecklist: openColumnFilterChecklist,
    openColumnPasteModal: openColumnPasteModal,
    bestFitColumnWidth: bestFitColumnWidth,
    setWorkspaceZoom: setWorkspaceZoom,
    openZoomBox: openZoomBox,
    openFindReplaceDialog: openFindReplaceDialog,
    closeFindDialog: closeFindDialog,
    findNextMatch: findNextMatch,
    replaceCurrentMatch: replaceCurrentMatch,
    previewReplaceAll: previewReplaceAll,
    initRelationshipsCanvas: initRelationshipsCanvas,
    resetRelationshipsLayout: resetRelationshipsLayout,
    selectDesignField: selectDesignField,
    syncCommandStates: syncCommandStates,
    ribbonSwitchDesignView: ribbonSwitchDesignView,
    initQueryJoinDiagram: initQueryJoinDiagram,
    copySqlBlock: copySqlBlock,
    dateEditor: dateEditor,
    renderCreateModalFields: renderCreateModalFields,
    toggleExternalFormatOptions: toggleExternalFormatOptions,
    syncExportObjectSelect: syncExportObjectSelect,
    downloadWizardSpec: downloadWizardSpec,
    pickLocalSpecFolder: pickLocalSpecFolder,
  };
})();
