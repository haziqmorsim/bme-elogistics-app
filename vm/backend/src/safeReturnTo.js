'use strict';
// The page to open after signing in: only a page of this app, never the sign-in page or the API (VM-REQUIREMENTS.md 6.4).
function safeReturnTo(value, base) {
  const home = base + '/';
  if (typeof value !== 'string' || value.length > 1500 || !value.startsWith(home) || value.includes('\\') || /[\x00-\x20\x7f]/.test(value)) return home;
  let url, path;
  try {
    url = new URL(value, 'https://check.invalid');
    path = decodeURIComponent(url.pathname);
  } catch { return home; }
  if (url.origin !== 'https://check.invalid' || !url.pathname.startsWith(home) || !path.startsWith(home)) return home;
  if (path.includes('\\') || path.includes('//') || path.split('/').includes('..')) return home;
  const inside = path.slice(base.length);
  if (/^\/(login|activate|api|login-api|activate-api)(\.html)?(\/|$)/.test(inside)) return home; // avoids loops
  return url.pathname + url.search + url.hash;
}
module.exports = { safeReturnTo };
