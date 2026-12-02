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

  window.fetch = function (input, init) {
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
  };
})();
