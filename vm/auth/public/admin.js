'use strict';
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k !== null && k !== undefined)); return e; };
const when = (v) => (v ? new Date(v).toLocaleString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '');
const locked = (a) => a.locked_until && new Date(a.locked_until) > new Date();
let state = { accounts: [], apps: [] };

async function call(path, data) {
  const res = await fetch('/admin/api/' + path, data === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
  const d = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== 'sign-in') { show(false); throw new Error('Please sign in again.'); }
  if (!res.ok) throw new Error(res.status === 429 ? 'Too many tries. Please wait some minutes.' : d.error || 'This did not work (' + res.status + ').');
  return d;
}
function show(on) { $('signIn').hidden = on; $('screen').hidden = !on; if (!on) { $('box').close(); $('adminPassword').value = ''; $('adminPassword').focus(); } }
function say(text, good) { $('message').textContent = text; $('message').className = 'message' + (good ? ' good' : ''); }

function drawAccounts() {
  const find = $('search').value.trim().toLowerCase(), want = $('statusFilter').value;
  const rows = state.accounts.filter((a) => (!find || (a.name + ' ' + a.username + ' ' + a.email).toLowerCase().includes(find)) && (!want || (want === 'LOCKED' ? locked(a) : a.status === want)));
  $('count').textContent = rows.length + ' of ' + state.accounts.length;
  $('accountRows').replaceChildren(...rows.map((a) => el('tr', {},
    el('td', {}, a.name, el('small', { textContent: a.email })), el('td', { textContent: a.username }),
    el('td', {}, el('span', { className: 'state ' + (locked(a) ? 'LOCKED' : a.status), textContent: locked(a) ? 'Locked until ' + when(a.locked_until) : { ACTIVE: 'Active', INVITED: 'Invited', DISABLED: 'Disabled' }[a.status] }),
      a.mail === 'FAILED' ? el('small', { textContent: 'The e-mail was not sent' }) : null),
    el('td', { textContent: a.apps.join(', ') || 'none' }), el('td', { textContent: when(a.last_sign_in) || 'never' }),
    el('td', {}, el('button', { type: 'button', textContent: 'Change', onclick: () => changeAccount(a) })))));
}
function drawApps() {
  $('appRows').replaceChildren(...state.apps.map((p) => el('tr', {}, el('td', { textContent: '/' + p.name }), el('td', { textContent: p.title }), el('td', { textContent: p.people }), el('td', { textContent: when(p.created_at) }),
    el('td', {}, el('button', { type: 'button', textContent: 'New token', onclick: () => ask('New token for ' + p.name, [el('p', { textContent: 'The token it has now stops working at once. Put the new one in the .env of the app and restart its service.' })], 'Make a new token', async () => { showToken(p.name, (await call('apps/' + p.name + '/token', {})).token); return false; }) })))));
}
async function drawLog() {
  const { log } = await call('log');
  $('logRows').replaceChildren(...log.map((g) => el('tr', {}, ...[when(g.at), g.event, g.username || '', g.app || '', g.by_whom || g.address || '', g.detail || ''].map((t) => el('td', { textContent: t })))));
}
async function load() {
  state = await call('state');
  $('mailWarning').hidden = state.mail;
  drawAccounts();
  drawApps();
  show(true);
}

/** A box with fields; `done` returns false to keep it open. */
function ask(title, body, ok, done) {
  $('boxTitle').textContent = title;
  $('boxBody').replaceChildren(...body);
  $('boxMessage').textContent = '';
  $('boxOk').hidden = !ok;
  $('boxOk').textContent = ok || '';
  $('boxForm').onsubmit = async (e) => {
    e.preventDefault();
    $('boxOk').disabled = true;
    $('boxMessage').textContent = '';
    try { if (await done() !== false) { $('box').close(); await load(); } } catch (err) { $('boxMessage').textContent = err.message; } finally { $('boxOk').disabled = false; }
  };
  if (!$('box').open) $('box').showModal();
}
const field = (id, label, value = '', props = {}) => [el('label', { htmlFor: id, textContent: label }), el('input', { id, value, required: true, autocomplete: 'off', ...props })];
function showToken(app, token) {
  ask('Token of ' + app, [el('p', { textContent: 'It is shown only now. Put it in the .env of the app as AUTH_SERVICE_TOKEN, then restart the service of the app. Do not send it by e-mail or chat.' }), el('div', { className: 'token', textContent: token })], '', null);
}
function changeAccount(a) {
  const act = (text, path, data, said) => el('button', { type: 'button', textContent: text, onclick: async () => {
    try { await call('accounts/' + a.id + '/' + path, data); $('box').close(); await load(); say(said, true); } catch (e) { $('boxMessage').textContent = e.message; }
  } });
  const access = el('div', { className: 'checks' }, ...state.apps.map((p) => {
    const box = el('input', { type: 'checkbox', checked: a.apps.includes(p.name) });
    box.onchange = async () => { try { await call('accounts/' + a.id + '/access', { app: p.name, on: box.checked }); await load(); } catch (e) { box.checked = !box.checked; $('boxMessage').textContent = e.message; } };
    return el('label', {}, box, p.title + ' (/' + p.name + ')');
  }));
  ask(a.name, [...field('fName', 'Name', a.name, { maxLength: 200 }), ...field('fUser', 'Username', a.username, { maxLength: 100 }), ...field('fMail', 'E-mail', a.email, { type: 'email' }), el('label', { textContent: 'May open' }), access,
    el('div', { className: 'more' }, a.status !== 'DISABLED' ? act(a.status === 'INVITED' ? 'Send the invitation again' : 'Send a link for a new password', 'reset', {}, 'An e-mail is on its way to ' + a.email + '.') : null,
      locked(a) ? act('Unlock', 'unlock', {}, a.name + ' can try again.') : null, a.status === 'DISABLED' ? act('Switch on again', 'on', { on: true }, a.name + ' is on again.') : act('Disable', 'on', { on: false }, a.name + ' cannot sign in any more.'))],
  'Save', () => call('accounts/' + a.id, { name: $('fName').value, username: $('fUser').value, email: $('fMail').value }));
}
$('newAccount').onclick = () => {
  if (!state.apps.length) return say('Register an app first.');
  const choose = el('select', { id: 'fApp' }, ...state.apps.map((p) => el('option', { value: p.name, textContent: p.title + ' (/' + p.name + ')' })));
  return ask('New account', [...field('fName', 'Name', '', { maxLength: 200 }), ...field('fMail', 'E-mail', '', { type: 'email', oninput: () => { if (!$('fUser').dataset.own) $('fUser').value = $('fMail').value.toLowerCase(); } }),
    ...field('fUser', 'Username', '', { maxLength: 100, oninput: () => { $('fUser').dataset.own = '1'; } }), el('label', { htmlFor: 'fApp', textContent: 'First app' }), choose, el('p', { textContent: 'The person gets a link by e-mail to set a password. What they may do inside the app is set in the app itself.' })],
  'Invite', async () => { const r = await call('accounts', { name: $('fName').value, email: $('fMail').value, username: $('fUser').value, app: choose.value }); say({ INVITED: 'The invitation is on its way.', ACCESS_ADDED: 'This person had an account already and may open the app now.', ALREADY_HAS_ACCESS: 'This person could open the app already.' }[r.outcome], true); });
};
$('newApp').onclick = () => ask('Register an app', [...field('fApp', 'App (its path, for example app1)', '', { pattern: '[a-z0-9\\-]{1,40}' }), ...field('fTitle', 'Name in e-mails', '', { maxLength: 100 })], 'Register',
  async () => { const name = $('fApp').value; const { token } = await call('apps', { name, title: $('fTitle').value }); await load(); showToken(name, token); return false; });
$('boxCancel').onclick = () => $('box').close();
$('search').oninput = drawAccounts;
$('statusFilter').onchange = drawAccounts;
for (const b of document.querySelectorAll('[data-tab]')) b.onclick = () => {
  for (const o of document.querySelectorAll('[data-tab]')) { if (o === b) o.setAttribute('aria-current', 'page'); else o.removeAttribute('aria-current'); $(o.dataset.tab).hidden = o !== b; }
  say('');
  if (b.dataset.tab === 'log') drawLog().catch((e) => say(e.message));
};
$('signOut').onclick = () => call('sign-out', {}).catch(() => {}).then(() => show(false));
$('signInForm').onsubmit = async (e) => {
  e.preventDefault();
  $('signInMessage').textContent = '';
  try { await call('sign-in', { password: $('adminPassword').value }); $('adminPassword').value = ''; await load(); } catch (err) { $('signInMessage').textContent = err.message; }
};
load().catch(() => show(false));
