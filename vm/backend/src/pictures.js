'use strict';
// Pictures made in the browser (a photo chosen, a drawing), kept in memory for a short time so that a page can show them from
// an address of this app: the page policy takes no data: or blob: pictures. Only the person who sent one can get it back.
const crypto = require('node:crypto');
const KINDS = new Set(['image/png', 'image/jpeg', 'image/webp', 'image/gif', 'image/bmp', 'image/svg+xml', 'application/pdf']);
const ONE = 50 * 1024 * 1024, ALL = 160 * 1024 * 1024, KEEP = 3600 * 1000;

function createPictures() {
  const items = new Map();
  let total = 0;
  const drop = (id) => { const x = items.get(id); if (x) { total -= x.data.length; items.delete(id); } };
  return {
    KINDS, ONE,
    put(owner, kind, data) {
      const now = Date.now();
      for (const [id, x] of items) if (now - x.at > KEEP) drop(id);
      for (const id of items.keys()) { if (total + data.length <= ALL) break; drop(id); } // the oldest make room
      const id = crypto.randomBytes(18).toString('base64url');
      items.set(id, { at: now, owner, kind, data });
      total += data.length;
      return id;
    },
    get(owner, id) {
      const x = items.get(id);
      return x && x.owner === owner && Date.now() - x.at <= KEEP ? x : null;
    },
  };
}
module.exports = { createPictures };
