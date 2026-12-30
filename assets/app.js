// Progressive enhancement only: the site is complete without JS.
// 1) Live clock in the menubar. 2) Client-side filter on card grids.
// 3) WebMCP imperative tools when the browser exposes a model context.
(function () {
  "use strict";
  var clock = document.querySelector("[data-clock]");
  if (clock) {
    var tick = function () {
      clock.textContent = new Date().toLocaleString(undefined, {
        weekday: "short", hour: "2-digit", minute: "2-digit"
      });
    };
    tick(); setInterval(tick, 30000);
  }

  var input = document.querySelector("[data-filter]");
  if (input) {
    var cards = Array.prototype.slice.call(document.querySelectorAll("[data-card]"));
    var count = document.querySelector("[data-filter-count]");
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase(), shown = 0;
      cards.forEach(function (c) {
        var hit = !q || c.textContent.toLowerCase().indexOf(q) !== -1;
        c.hidden = !hit; if (hit) shown++;
      });
      if (count) count.textContent = shown + " of " + cards.length + " items";
    });
  }

  // ---- WebMCP (imperative) -------------------------------------------------
  // Spec is evolving; feature-detect both document.modelContext (current)
  // and navigator.modelContext (legacy). Never throw if absent/changed.
  var mc = (typeof document !== "undefined" && document.modelContext) ||
           (typeof navigator !== "undefined" && navigator.modelContext);
  if (!mc || typeof mc.registerTool !== "function") return;

  function json(path) {
    return fetch(path, { headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function text(s) { return { content: [{ type: "text", text: s }] }; }

  var tools = [
    {
      name: "list_sections",
      description: "List the seven sections (folders) of salnikov.no with their URLs.",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: function () {
        return json("/data/sections.json").then(function (d) {
          return text(d.sections.map(function (s) {
            return s.name + "/ — " + s.description + " (" + s.url + ")";
          }).join("\n"));
        });
      }
    },
    {
      name: "search_site",
      description: "Search Maxim Salnikov's projects, books, experiments and posts on salnikov.no. Returns matching titles, descriptions and URLs.",
      inputSchema: {
        type: "object",
        properties: { query: { type: "string", description: "Words to search for, e.g. 'webmcp' or 'birthday'." } },
        required: ["query"], additionalProperties: false
      },
      annotations: { readOnlyHint: true },
      execute: function (args) {
        var q = String((args && args.query) || "").toLowerCase();
        return json("/data/search-index.json").then(function (d) {
          var hits = d.items.filter(function (i) {
            return (i.title + " " + i.description + " " + (i.tags || []).join(" "))
              .toLowerCase().indexOf(q) !== -1;
          }).slice(0, 20);
          return text(hits.length
            ? hits.map(function (i) { return i.title + " — " + i.description + " (" + i.url + ")"; }).join("\n")
            : "No matches for: " + q);
        });
      }
    },
    {
      name: "get_sessions",
      description: "List Maxim Salnikov's 95 Sessionize session titles and 7 past events (month/year, city where known).",
      inputSchema: { type: "object", properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true },
      execute: function () {
        return json("/data/sessions.json").then(function (d) {
          var lines = d.sessions.map(function (s) { return s.title + " (" + s.type + ")"; });
          lines.push("", "Past events:");
          (d.events || []).forEach(function (e) {
            lines.push(e.when + " · " + e.name + (e.city ? ", " + e.city + ", " + e.country : ""));
          });
          return text(lines.join("\n"));
        });
      }
    }
  ];
  tools.forEach(function (t) {
    try { mc.registerTool(t); } catch (e) { /* older/newer shape: stay silent */ }
  });
})();
