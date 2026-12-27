// The in-browser SQL panel. Nothing in this file runs until the button
// is clicked. On click it tries to dynamically import DuckDB-WASM from the one pinned jsDelivr
// URL below, load demo/data/orders.parquet into it as a table named `orders`, and let the five
// queries in demo/data/panel_queries.js run live, editably, in the browser. If any step of that
// fails - offline, the CDN blocked, or (under a plain file:// open) the browser refusing to fetch
// a local file - the panel falls back to showing each query's SQL text next to the result that
// Python DuckDB already recorded for it (olist/sqlpanel.py), with a one-line notice. The cards
// above never depend on this file succeeding.
window.Demo = window.Demo || {};

(function (Demo) {
  // The only external URL this project loads, and only from here, only on click.
  // jsDelivr's "+esm" entry re-exports the package as a single importable ES module; that module
  // is documented to expose getJsDelivrBundles()/selectBundle() for fetching the actual
  // worker/wasm assets, which is the route used below. Written defensively (shape-checked at
  // every step) so an API change falls back cleanly instead of breaking the page.
  const WASM_MODULE_URL = "https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@1.32.0/+esm";

  const state = { conn: null, loaded: false };

  function queries() {
    return window.PANEL_QUERIES || [];
  }

  function clear(el) {
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function renderTable(host, rows, caption) {
    clear(host);
    const cap = document.createElement("p");
    cap.className = "card-footnote";
    cap.textContent = caption;
    host.appendChild(cap);
    if (!rows || rows.length === 0) {
      const p = document.createElement("p");
      p.className = "card-note";
      p.textContent = "(no rows)";
      host.appendChild(p);
      return;
    }
    const table = document.createElement("table");
    table.className = "hwk-table sql-result-table";
    const tbody = document.createElement("tbody");
    rows.forEach((row) => {
      const tr = document.createElement("tr");
      row.forEach((cell) => {
        const td = document.createElement("td");
        td.textContent = cell === null || cell === undefined ? "NULL" : String(cell);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    host.appendChild(table);
  }

  function buildQueryBlock(q, live) {
    const wrap = document.createElement("div");
    wrap.className = "sql-query-block";

    const h = document.createElement("h4");
    h.textContent = q.title;
    wrap.appendChild(h);

    const ta = document.createElement("textarea");
    ta.className = "sql-textarea";
    ta.value = q.sql;
    ta.readOnly = !live;
    ta.rows = Math.min(12, q.sql.split("\n").length + 1);
    ta.setAttribute("aria-label", q.title + ": SQL");
    wrap.appendChild(ta);

    const tableHost = document.createElement("div");
    tableHost.className = "sql-result";

    if (live) {
      const runRow = document.createElement("div");
      runRow.className = "sql-run-row";
      const runBtn = document.createElement("button");
      runBtn.type = "button";
      runBtn.textContent = "Run";
      runRow.appendChild(runBtn);
      wrap.appendChild(runRow);
      wrap.appendChild(tableHost);

      renderTable(tableHost, q.expected, "recorded result (press Run for a live result)");

      runBtn.addEventListener("click", async () => {
        runBtn.disabled = true;
        clear(tableHost);
        const note = document.createElement("p");
        note.className = "card-note";
        note.textContent = "Running…";
        tableHost.appendChild(note);
        try {
          const result = await state.conn.query(ta.value);
          const rows = result.toArray().map((r) => {
            const obj = typeof r.toJSON === "function" ? r.toJSON() : r;
            return Object.values(obj);
          });
          renderTable(tableHost, rows, "live result, run just now in your browser");
        } catch (err) {
          console.error(err);
          renderTable(tableHost, q.expected,
            "that query failed in the browser engine (" + err.message + "); showing the recorded result instead");
        } finally {
          runBtn.disabled = false;
        }
      });
    } else {
      wrap.appendChild(tableHost);
      renderTable(tableHost, q.expected, "recorded result (the in-browser SQL engine did not load)");
    }

    return wrap;
  }

  function renderQueries(container, live) {
    clear(container);
    queries().forEach((q) => container.appendChild(buildQueryBlock(q, live)));
  }

  // Everything that can fail lives in here: the dynamic import, the worker/wasm bootstrap, and
  // fetching the local parquet file. A single try/catch around the call to this function is what
  // produces the "show the SQL and the recorded rows" fallback for any of those failures.
  async function loadEngine(status) {
    status.textContent = "Loading the in-browser SQL engine…";

    const mod = await import(/* webpackIgnore: true */ WASM_MODULE_URL);
    const duckdb = mod && mod.AsyncDuckDB ? mod : mod && mod.default;
    if (!duckdb || typeof duckdb.AsyncDuckDB !== "function" ||
        typeof duckdb.getJsDelivrBundles !== "function" || typeof duckdb.selectBundle !== "function") {
      throw new Error("duckdb-wasm module did not have the expected shape");
    }

    const bundles = duckdb.getJsDelivrBundles();
    const bundle = await duckdb.selectBundle(bundles);
    if (!bundle || !bundle.mainWorker || !bundle.mainModule) {
      throw new Error("duckdb-wasm did not return a usable bundle");
    }

    const workerUrl = URL.createObjectURL(
      new Blob([`importScripts(${JSON.stringify(bundle.mainWorker)});`], { type: "text/javascript" })
    );
    let db;
    try {
      const worker = new Worker(workerUrl);
      const logger = new duckdb.ConsoleLogger();
      db = new duckdb.AsyncDuckDB(logger, worker);
      await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
    } finally {
      URL.revokeObjectURL(workerUrl);
    }

    const resp = await fetch("data/orders.parquet");
    if (!resp || !resp.ok) {
      throw new Error("could not fetch data/orders.parquet (status " + (resp && resp.status) + ")");
    }
    const buf = new Uint8Array(await resp.arrayBuffer());
    await db.registerFileBuffer("orders.parquet", buf);

    const conn = await db.connect();
    await conn.query("CREATE VIEW orders AS SELECT * FROM parquet_scan('orders.parquet')");

    state.conn = conn;
    state.loaded = true;
  }

  function initSqlPanel() {
    const button = document.getElementById("sql-panel-button");
    const status = document.getElementById("sql-panel-status");
    const container = document.getElementById("sql-panel-queries");
    if (!button || !status || !container) return;

    renderQueries(container, false);

    button.addEventListener("click", async () => {
      if (state.loaded) return;
      button.disabled = true;
      try {
        await loadEngine(status);
        status.textContent = "Loaded. Edit any query below and press Run.";
        renderQueries(container, true);
      } catch (err) {
        console.error(err);
        status.textContent = "Could not load the in-browser SQL engine here (offline, the CDN " +
          "is blocked, or this page was opened as a local file). Showing the SQL and the recorded " +
          "results below instead.";
        renderQueries(container, false);
      } finally {
        button.disabled = false;
      }
    });
  }

  Demo.initSqlPanel = initSqlPanel;
})(window.Demo);
