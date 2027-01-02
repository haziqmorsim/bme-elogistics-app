/* 1C26 — big uploads on a cloud host (Vercel allows 4.5 MB per request).
   Every page loads this first. A request whose body is over 4 MB asks the server for a one-time upload slot; on a
   cloud host the body is sent in 3 MB pieces (kept in the database for a moment), then the request itself is sent
   empty with the header X-BM-Upload-Ref (the server puts the pieces back together). On a PC the server answers {active:false} and
   the request is sent exactly as before. */
(function () {
  if (window.__bmBigUpload) return;
  window.__bmBigUpload = true;
  var LIMIT = 4000000;
  var orig = window.fetch.bind(window);
  var hosted = null;                       // null = not asked yet; false = this server takes big bodies itself

  function roughSize(b) {
    if (!b) return 0;
    if (typeof b === 'string') return b.length * (b.length > LIMIT / 3 ? 3 : 1);
    if (typeof Blob !== 'undefined' && b instanceof Blob) return b.size;
    if (b instanceof ArrayBuffer) return b.byteLength;
    if (ArrayBuffer.isView && ArrayBuffer.isView(b)) return b.byteLength;
    if (typeof FormData !== 'undefined' && b instanceof FormData) {
      var n = 0;
      b.forEach(function (v, k) { n += k.length + 200 + (typeof Blob !== 'undefined' && v instanceof Blob ? v.size : String(v).length * 3); });
      return n;
    }
    if (typeof URLSearchParams !== 'undefined' && b instanceof URLSearchParams) return b.toString().length;
    return 0;
  }
  function sameOrigin(u) {
    try { return new URL(u, location.href).origin === location.origin; } catch (e) { return false; }
  }

  function bigFetch(input, init) {
    init = init || {};
    var url = typeof input === 'string' ? input : (input && input.url) || String(input || '');
    var method = String(init.method || (input && input.method) || 'GET').toUpperCase();
    if (method === 'GET' || method === 'HEAD' || hosted === false || !init.body || !sameOrigin(url) ||
        roughSize(init.body) <= LIMIT) return orig(input, init);
    return (async function () {
      var packed = new Request(new URL(url, location.href).href, { method: method, body: init.body, headers: init.headers });
      var type = packed.headers.get('content-type') || '';
      var buf = await packed.arrayBuffer();
      if (buf.byteLength <= LIMIT) return orig(input, init);
      var headers = new Headers(init.headers || {});
      var slotHeaders = { 'Content-Type': 'application/json' };
      var csrf = headers.get('X-BM-CSRF') || window.BM_CSRF;
      if (csrf) slotHeaders['X-BM-CSRF'] = csrf;
      var slot;
      try {
        var r = await orig('/api/upload/slot', { method: 'POST', credentials: 'same-origin', headers: slotHeaders,
                                                 body: JSON.stringify({ size: buf.byteLength }) });
        slot = await r.json().catch(function () { return {}; });
        if (!r.ok) throw new Error(slot.error || ('Upload slot refused (' + r.status + ')'));
      } catch (e) {
        if (hosted === null) hosted = false;   // older server without the slot: send as before
        return orig(input, init);
      }
      if (!slot.active) { hosted = false; return orig(input, init); }
      hosted = true;
      if (slot.mode === 'chunks') {   // 1C26b: 3 MB pieces to the server itself (kept in the database)
        var size = slot.chunk || 3000000, parts = Math.ceil(buf.byteLength / size);
        for (var i = 0; i < parts; i++) {
          var ph = { 'Content-Type': 'application/octet-stream' };
          if (slotHeaders['X-BM-CSRF']) ph['X-BM-CSRF'] = slotHeaders['X-BM-CSRF'];
          var pr = await orig('/api/upload/chunk?ref=' + encodeURIComponent(slot.ref) + '&i=' + i + '&n=' + parts,
                              { method: 'POST', credentials: 'same-origin', headers: ph, body: buf.slice(i * size, (i + 1) * size), signal: init.signal });
          if (!pr.ok) {
            var pj = await pr.json().catch(function () { return {}; });
            throw new Error('Upload stopped at part ' + (i + 1) + ' of ' + parts + ': ' + (pj.error || ('HTTP ' + pr.status)));
          }
        }
        if (type) headers.set('Content-Type', type);
        headers.set('X-BM-Upload-Ref', slot.ref);
        return orig(url, Object.assign({}, init, { headers: headers, body: null }));
      }
      throw new Error('This server cannot take a file over 4 MB (unknown upload mode)');
    })();
  }

  /* 1C26 — long scans on a cloud host. One cloud request has one CPU and at most 300 s, so a scanned PDF is read
     page by page: the PDF is handed over once (…/scan-parts/source), the pages are read by several requests at the
     same time (…/page — the cloud runs them side by side), then the server puts the pages together exactly like a
     whole-PDF scan (…/finish). The scan progress the pages ask for is answered here. On a PC nothing changes. */
  var SCAN = /^\/api\/(?:invoice|invoice-verification)\/scan$/;
  var mode = null, progress = {};
  function getMode() {
    if (!mode) mode = orig('/api/upload/mode', { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; });
    return mode;
  }
  async function json(r) {
    var j = await r.json().catch(function () { return {}; });
    if (!r.ok) throw new Error(j.error || ('HTTP ' + r.status));
    return j;
  }
  async function pagedScan(path, init, parallel, batch) {
    var h = new Headers(init.headers || {});
    var csrf = h.get('X-BM-CSRF') || window.BM_CSRF || '';
    var job = h.get('X-Scan-Job') || '';
    var base = path + '-parts/';
    var jh = { 'Content-Type': 'application/json' };
    if (csrf) jh['X-BM-CSRF'] = csrf;
    var sh = { 'Content-Type': h.get('Content-Type') || 'application/pdf', 'X-Pages': h.get('X-Pages') || '',
               'X-Original-Filename': h.get('X-Original-Filename') || '' };
    if (csrf) sh['X-BM-CSRF'] = csrf;
    if (job) progress[job] = { stage: 'reading', page: 0, pages: 1 };
    var src = await json(await window.fetch(base + 'source', { method: 'POST', credentials: 'same-origin', headers: sh, body: init.body, signal: init.signal }));
    var pages = src.pages || [], done = 0, next = 0;
    if (src.look) {
      // 1D81: a PDF of several pages is looked through first, a few pages at a time; only the pages of the invoice are read then
      var total = src.pageCount || src.look.length, seen = total - src.look.length, groups = [], g = 0;
      for (var q = 0; q < src.look.length; q += 5) groups.push(src.look.slice(q, q + 5));
      var ask = async function (path, body) {
        for (var attempt = 0; ; attempt++) {
          try { return await json(await orig(base + path, { method: 'POST', credentials: 'same-origin', headers: jh, body: JSON.stringify(body), signal: init.signal })); }
          catch (e) { if (attempt >= 1 || (init.signal && init.signal.aborted)) throw e; }
        }
      };
      if (job) progress[job] = { stage: 'looking', page: seen, pages: total };
      var looker = async function () {
        while (g < groups.length) {
          var some = groups[g++];
          await ask('look', { ref: src.ref, pages: some });
          seen += some.length;
          if (job) progress[job] = { stage: 'looking', page: seen, pages: total };
        }
      };
      var lookers = [];
      for (var z = 0; z < Math.max(1, Math.min(parallel, groups.length)); z++) lookers.push(looker());
      await Promise.all(lookers);
      pages = (await ask('choose', { ref: src.ref })).pages || [];
    }
    if (job) progress[job] = { stage: 'ocr', page: 0, pages: pages.length };
    async function one(p) {
      for (var attempt = 0; ; attempt++) {
        try {
          return await json(await orig(base + 'page', { method: 'POST', credentials: 'same-origin', headers: jh,
                                                        body: JSON.stringify({ ref: src.ref, page: p }), signal: init.signal }));
        } catch (e) {
          if (attempt >= 1 || (init.signal && init.signal.aborted)) throw new Error('Page ' + p + ': ' + e.message);
        }
      }
    }
    async function lane() {
      while (next < pages.length) {
        var p = pages[next++];
        await one(p);
        done++;
        if (job) progress[job] = { stage: 'ocr', page: done, pages: pages.length };
      }
    }
    if (batch > 0) {
      // 1C57: the pages in groups, one request after the other — one server copy reads a group side by side
      // 1D10: up to 12 in a group; how many of them are read is asked meanwhile, so the page counts on
      var asking = false, over = false, tick = job && batch > 2 ? setInterval(function () {
        if (asking || over) return; asking = true;
        orig(base + 'state', { method: 'POST', credentials: 'same-origin', headers: jh, body: JSON.stringify({ ref: src.ref }), signal: init.signal })
          .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (!over && j && j.done > done) progress[job] = { stage: 'ocr', page: Math.min(pages.length, j.done), pages: pages.length }; })
          .catch(function () {}).then(function () { asking = false; });
      }, 2500) : 0;
      try {
      for (var at = 0; at < pages.length; at += batch) {
        var group = pages.slice(at, at + batch);
        for (var attempt = 0; ; attempt++) {
          try {
            var got = await json(await orig(base + 'pages', { method: 'POST', credentials: 'same-origin', headers: jh,
                                                    body: JSON.stringify({ ref: src.ref, pages: group }), signal: init.signal }));
            for (var k = 0; k < (got.pages || []).length; k++) if (got.pages[k].needsFull) await one(got.pages[k].page);
            break;
          } catch (e) {
            if (attempt >= 1 || (init.signal && init.signal.aborted)) throw new Error('Pages ' + group.join(', ') + ': ' + e.message);
          }
        }
        done += group.length;
        if (job) progress[job] = { stage: 'ocr', page: done, pages: pages.length };
      }
      } finally { over = true; if (tick) clearInterval(tick); }
    } else {
      var lanes = [];
      for (var i = 0; i < Math.max(1, Math.min(parallel, pages.length)); i++) lanes.push(lane());
      await Promise.all(lanes);
    }
    if (job) progress[job] = { stage: 'checking', page: pages.length, pages: pages.length };
    try {
      return await orig(base + 'finish', { method: 'POST', credentials: 'same-origin', headers: jh,
                                           body: JSON.stringify({ ref: src.ref }), signal: init.signal });
    } finally {
      if (job) setTimeout(function () { delete progress[job]; }, 60000);
    }
  }

  window.fetch = function (input, init) {
    init = init || {};
    var url = typeof input === 'string' ? input : (input && input.url) || String(input || '');
    var method = String(init.method || (input && input.method) || 'GET').toUpperCase();
    var path = '';
    try { var u = new URL(url, location.href); if (u.origin === location.origin) path = u.pathname; } catch (e) {}
    if (method === 'GET' && path === '/api/scan/progress') {
      var job = new URL(url, location.href).searchParams.get('job');
      if (job && progress[job]) return Promise.resolve(new Response(JSON.stringify(progress[job]), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    }
    if (method === 'POST' && SCAN.test(path) && init.body) {
      return getMode().then(function (m) {
        return m && m.parallelPages > 0 ? pagedScan(path, init, m.parallelPages, m.batchPages || 0) : bigFetch(input, init);
      });
    }
    return bigFetch(input, init);
  };
})();
/* 1D19 · a file dropped beside the box it was meant for: the browser opened it in place of the page, and what was being
   typed was lost. A place that takes files says so itself; anywhere else a dropped file now does nothing. */
(function () {
  if (window.__bmDropGuard) return;
  window.__bmDropGuard = true;
  function stray(e) {
    var t = e.dataTransfer && e.dataTransfer.types, files = false;
    for (var i = 0; t && i < t.length; i++) if (t[i] === 'Files') files = true;
    if (!files || e.defaultPrevented) return;
    var el = e.target;
    if (el && el.matches && el.matches('input[type="file"]')) return;      // the browser's own drop into a file box
    e.preventDefault();
    if (e.type === 'dragover') e.dataTransfer.dropEffect = 'none';
  }
  window.addEventListener('dragover', stray);
  window.addEventListener('drop', stray);
})();
