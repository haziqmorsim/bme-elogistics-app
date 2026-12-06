/* 1C52 · Review — shared by Quotation, AI Verification, Work Orders, Request and Quote records.
   Anyone with the Review right (User Management → Review records; COO accounts have it unless it was taken away)
   marks a record as reviewed. Everyone sees who reviewed it, as what and when: a green "Reviewed" tag in the lists
   and the names in the record. Older records reviewed by the COO before 1C52 show that review too. */
(() => {
  'use strict';
  if (window.BMReview) return;
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = s => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || '')); return m ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : ''; };
  const user = () => { try { return window.BM_CURRENT_USER || (window.parent && window.parent !== window && window.parent.BM_CURRENT_USER) || {}; } catch (_) { return window.BM_CURRENT_USER || {}; } };

  /** every review of a record, oldest first (older single COO reviews included) */
  function list(rec) {
    rec = rec || {};
    const out = (Array.isArray(rec.reviews) ? rec.reviews : []).filter(r => r && r.at).map(r => ({ ...r }));
    const legacy = rec.cooReview && rec.cooReview.at ? rec.cooReview : null;
    if (legacy && !out.some(r => r.at === legacy.at)) out.unshift({ by: legacy.by || 'COO', role: legacy.role || 'COO', at: legacy.at, note: legacy.note || '' });
    if (rec.cooReviewedAt && !out.some(r => r.at === rec.cooReviewedAt)) out.unshift({ by: rec.cooReviewedBy || 'COO', role: rec.cooReviewedRole || 'COO', at: rec.cooReviewedAt });
    if (!out.length && rec.cooReviewed) out.push({ by: rec.cooReviewedBy || 'COO', role: 'COO', at: '' });
    return out.sort((a, b) => String(a.at).localeCompare(String(b.at)));
  }
  /** may this account review? (administrators always; COO unless taken away; others when given) */
  function can(u) {
    u = u || user();
    if (!u || !u.role) return false;
    if (u.role === 'admin') return true;
    const p = u.permissions || {};
    return (p.review || (u.role === 'coo' ? 'edit' : 'none')) === 'edit';
  }
  /** has this account already reviewed it? */
  function mine(rec, u) {
    u = u || user();
    const name = u.displayName || u.username || '';
    return list(rec).some(r => (u.id != null && r.userId === u.id) || (name && r.by === name));
  }
  const who = r => `${r.by || 'Someone'}${r.role ? ' (' + r.role + ')' : ''}`;
  /** "Reviewed by Example COO (COO) · 6 Dec 2026, Example Manager (Manager) · 7 Dec 2026" */
  function text(rec) {
    const l = list(rec);
    return l.length ? 'Reviewed by ' + l.map(r => who(r) + (r.at ? ' · ' + day(r.at) : '')).join(', ') : '';
  }
  /** the green tag for a list row ('' when nobody reviewed it) */
  function badge(rec, opts = {}) {
    const l = list(rec);
    if (!l.length) return opts.pending ? '<span class="bmr-tag bmr-wait" title="Not reviewed yet">○ Not reviewed</span>' : '';
    const first = l[0];
    const more = l.length > 1 ? ` +${l.length - 1}` : '';
    return `<span class="bmr-tag" title="${esc(text(rec))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5 10 17l9-10"/></svg>Reviewed · ${esc(first.by || 'Someone')}${first.role ? ' <i>' + esc(first.role) + '</i>' : ''}${more}</span>`;
  }
  /** the block in a record: who reviewed it + the button for a reviewer who has not reviewed it yet */
  function block(rec, opts = {}) {
    const l = list(rec);
    const may = opts.allowed !== false && can() && !mine(rec);
    const rows = l.map(r => `<li><span class="bmr-dot" aria-hidden="true">✓</span><div><b>${esc(who(r))}</b><small>${esc(day(r.at))}${r.note ? ' — ' + esc(r.note) : ''}</small></div></li>`).join('');
    const hint = !l.length ? `<p class="bmr-none">${esc(opts.empty || 'Not reviewed yet.')}</p>` : '';
    // one review is enough: once someone reviewed it, another reviewer may still add his own (it says so)
    const btn = may ? `<button type="button" class="bmr-btn ${l.length ? 'more' : ''}" data-bm-review="${esc(opts.id || '')}">${l.length ? '✓ Add my review' : '✓ Mark as reviewed'}</button>` : '';
    const why = !may && opts.allowed === false && can() && !mine(rec) && opts.notYet ? `<p class="bmr-none">${esc(opts.notYet)}</p>` : '';
    return `<section class="bmr-block" aria-label="Review"><div class="bmr-head"><b>Review</b>${l.length ? `<span class="bmr-count">${l.length} review${l.length > 1 ? 's' : ''}</span>` : ''}</div>${rows ? `<ol class="bmr-list">${rows}</ol>` : ''}${hint}${why}${btn}</section>`;
  }
  /** one line under a record's title: who reviewed it (names, roles, dates) and the button for a reviewer who has not
   *  reviewed it yet — visible on every tab of the record ('' when nobody reviewed it and this account may not) */
  function strip(rec, opts = {}) {
    const l = list(rec);
    const may = opts.allowed !== false && can() && !mine(rec);
    if (!l.length && !may) return '';
    const tick = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5 10 17l9-10"/></svg>';
    const chips = l.map(r => `<span class="bmr-chip" title="${esc(r.note || '')}">${tick}${esc(who(r))}${r.at ? '<small>' + esc(day(r.at)) + '</small>' : ''}</span>`).join('');
    return `<div class="bmr-strip ${l.length ? '' : 'wait'}" aria-label="Review">${l.length ? '<b>Reviewed</b>' + chips : '<span class="bmr-strip-wait">Not reviewed yet</span>'}${may ? `<button type="button" class="bmr-btn sm ${l.length ? 'more' : ''}" data-bm-review="${esc(opts.id || '')}">${l.length ? '✓ Add my review' : '✓ Mark as reviewed'}</button>` : ''}</div>`;
  }
  const css = `.bmr-tag{display:inline-flex;align-items:center;gap:4px;padding:2px 8px 2px 6px;border-radius:999px;font-size:11px;font-weight:800;line-height:1.5;white-space:nowrap;
 color:#047857;background:#d1fae5;border:1px solid #a7f3d0;vertical-align:middle}
.bmr-tag svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
.bmr-tag i{font-style:normal;font-weight:700;opacity:.75}
.bmr-tag.bmr-wait{color:#64748b;background:#f1f5f9;border-color:#e2e8f0}
html[data-theme="dark"] .bmr-tag{color:#6ee7b7;background:rgba(16,185,129,.14);border-color:rgba(110,231,183,.3)}
html[data-theme="dark"] .bmr-tag.bmr-wait{color:#94a3b8;background:rgba(148,163,184,.12);border-color:rgba(148,163,184,.25)}
.bmr-block{margin:12px 0;padding:12px 14px;border-radius:14px;border:1px solid #bbf7d0;background:linear-gradient(180deg,#f0fdf4,#fff)}
html[data-theme="dark"] .bmr-block{border-color:rgba(110,231,183,.25);background:rgba(16,185,129,.07)}
.bmr-head{display:flex;align-items:center;gap:8px;margin-bottom:6px}.bmr-head b{font-size:13px}
.bmr-count{font-size:11px;font-weight:800;color:#047857;background:#d1fae5;border-radius:999px;padding:1px 8px}
html[data-theme="dark"] .bmr-count{color:#6ee7b7;background:rgba(16,185,129,.16)}
.bmr-list{list-style:none;margin:0 0 8px;padding:0;display:grid;gap:6px}
.bmr-list li{display:flex;gap:8px;align-items:flex-start}.bmr-list b{display:block;font-size:13px}.bmr-list small{font-size:12px;opacity:.75}
.bmr-dot{flex:none;display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;background:#10b981;color:#fff;font-size:12px;font-weight:900}
.bmr-none{margin:0 0 8px;font-size:12.5px;opacity:.75}
.bmr-btn{border:0;border-radius:10px;padding:8px 14px;font:inherit;font-weight:800;cursor:pointer;color:#fff;background:linear-gradient(135deg,#059669,#10b981);box-shadow:0 6px 16px -8px #059669}
.bmr-btn:hover{filter:brightness(1.05)}.bmr-btn:disabled{opacity:.6;cursor:wait}
.bmr-strip{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin:10px 0 4px;padding:7px 8px 7px 12px;border-radius:12px;border:1px solid #bbf7d0;background:#f0fdf4;font-size:12.5px}
.bmr-strip>b{color:#047857;font-size:12px;letter-spacing:.02em}
.bmr-strip.wait{border-color:#e2e8f0;background:#f8fafc}.bmr-strip-wait{opacity:.7;font-weight:600}
.bmr-chip{display:inline-flex;align-items:center;gap:5px;padding:2px 9px 2px 6px;border-radius:999px;background:#fff;border:1px solid #bbf7d0;font-weight:700}
.bmr-chip svg{width:12px;height:12px;fill:none;stroke:#059669;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
.bmr-chip small{font-weight:600;opacity:.65;margin-left:2px}
.bmr-btn.sm{margin-left:auto;padding:6px 12px;font-size:12.5px}
.bmr-btn.more{color:#047857;background:#fff;border:1px solid #a7f3d0;box-shadow:none}
html[data-theme="dark"] .bmr-btn.more{color:#6ee7b7;background:transparent;border-color:rgba(110,231,183,.35)}
html[data-theme="dark"] .bmr-strip{border-color:rgba(110,231,183,.25);background:rgba(16,185,129,.07)}
html[data-theme="dark"] .bmr-strip>b{color:#6ee7b7}
html[data-theme="dark"] .bmr-strip.wait{border-color:rgba(148,163,184,.22);background:rgba(148,163,184,.06)}
html[data-theme="dark"] .bmr-chip{background:rgba(15,23,42,.6);border-color:rgba(110,231,183,.3)}
html[data-theme="dark"] .bmr-chip svg{stroke:#6ee7b7}`;
  function style() { if (document.getElementById('bmReviewStyle')) return; const s = document.createElement('style'); s.id = 'bmReviewStyle'; s.textContent = css; document.head.appendChild(s); }
  if (document.head) style(); else document.addEventListener('DOMContentLoaded', style);
  window.BMReview = { list, can, mine, text, badge, block, strip, day };
})();
