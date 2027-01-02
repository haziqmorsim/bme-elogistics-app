'use strict';
const byId = id => document.getElementById(id);
const roles = {user: 'User', manager: 'Manager', coo: 'COO', admin: 'Administrator'};
/* 1C95: the same names, order and headings as the menu on the left. Quote Data, Work Orders, Packing List and Deliveries
   have a right of their own (they followed Jobs; an account saved before keeps the level it had for Jobs). */
const groups = [
  ['Procurement', {
    quotation: ['Jobs', 'Build, compare and send jobs for approval'],
    verification: ['AI Verification', 'Check supplier invoices against the job'],
    quotedata: ['Quote Data', 'Quote records, Local Quotes, Compare and Price Requests (Jobs can still read the rates it compares)']
  }],
  ['Shipping', {
    workorder: ['Work Orders', 'Subcontract work orders (Jobs still shows the status of its own)'],
    packing: ['Packing List', 'Packing lists, 3D packing and lorry loading'],
    delivery: ['Deliveries', 'The lorry, its times and photos']
  }],
  ['Journey, data and analysis', {
    journey: ['Journey', 'The route stage by stage, with its fee records'],
    insights: ['Insights', 'Costs by stage, supplier and project'],
    table: ['Data Table', 'Every fee record, one line each'],
    invoice: ['Invoice Intelligence', 'Invoices read and matched, and the PDF library'],
    excel: ['Excel Import Center', 'Bring Excel files in, and the Excel library']
  }],
  ['Tools and admin', {
    manage: ['Manage Fees', 'Fees, tax settings and the change log'],
    master: ['Master List', 'The master list and fee name mapping'],
    supplier: ['Supplier Quotes', 'The older supplier form and its quotes'],
    assistant: ['AI assistant', 'Ollie, the chat in the corner of every page'],
    users: ['User Management', 'This page (COO accounts only)']
  }],
  ['Rights', {
    review: ['Review records', 'Mark jobs, work orders and quote records as reviewed'],
    approve: ['Approve', 'Approve or return jobs and invoices \u2014 the manager\u2019s step; need not be a manager. An invoice goes to the COO after it']
  }]
];
const modules = Object.assign({}, ...groups.map(group => group[1]));
const levels = {none: 'No access', view: 'View only', edit: 'Edit'};
const editor = byId('editor');
let csrf = '';
let actor;
let original;
let accounts = [];
let defaults = {};
let mailConfigured;
let resetTimer;

function element(tag, text) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  return node;
}

let toastTimer;
function notice(message = '') {
  const line = byId('notice');
  line.textContent = message;
  // 1D21: that line is at the top of the page. Further down, the same words are shown at the bottom of the screen for a moment.
  let toast = byId('noticeToast');
  if (!toast) {
    toast = element('div');
    toast.id = 'noticeToast';
    toast.className = 'notice-toast';
    toast.setAttribute('aria-hidden', 'true');
    document.body.append(toast);
  }
  const at = line.getBoundingClientRect();
  toast.textContent = message;
  toast.hidden = !message || (at.bottom > 0 && at.top < window.innerHeight);
  clearTimeout(toastTimer);
  if (!toast.hidden) toastTimer = setTimeout(() => { toast.hidden = true; }, 7000);
}

async function api(path, method = 'GET', body) {
  const options = {method, cache: 'no-store', credentials: 'same-origin'};
  if (method !== 'GET') options.headers = {'X-BM-CSRF': csrf};
  if (body) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch('/api/auth/' + path, options);
  } catch {
    throw Error('Cannot reach the account service. Check the server and try again.');
  }
  if (response.status === 401) location.replace('/login.html');
  const data = await response.json();
  if (!response.ok) throw Error(data.error || 'Account request failed.');
  return data;
}

function manageable(user) {
  return actor.role === 'admin' || ['user', 'manager'].includes(user.role);
}

function setRoleOptions(select, options) {
  select.replaceChildren(...options.map(role => new Option(roles[role], role)));
}

function actionButton(label, action, cssClass = '') {
  const button = element('button', label);
  button.className = cssClass;
  button.type = 'button';
  button.onclick = async () => {
    button.disabled = true;
    try {
      await action();
    } catch (error) {
      notice(error.message);
    } finally {
      button.disabled = false;
    }
  };
  return button;
}

/* 1C89: a comma is the next thing looked for ("sample co, j-12") — every part must be found; the same search as every list (bm_smart_search.js) */
function tm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=typeof window!=='undefined'?window.BMSmartSearch:null;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
/* 1C96: 20 accounts a page; the last sign-in in Malaysia time (the time every e-mail of the system uses) */
const PAGE_SIZE = 20;
let accountPage = 1;
const signInDay = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Kuala_Lumpur', day: '2-digit', month: 'short', year: 'numeric'});
const signInTime = new Intl.DateTimeFormat('en-GB', {timeZone: 'Asia/Kuala_Lumpur', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'});
function signInCell(cell, seconds) {
  cell.className = 'last-sign-in';
  if (!seconds) {
    cell.append(element('small', 'Not yet'));
    cell.title = 'No sign-in since this is recorded (22 Dec 2026)';
    return;
  }
  const at = new Date(seconds * 1000);
  cell.append(element('span', signInDay.format(at)), element('small', signInTime.format(at)));
  cell.title = 'Signed in ' + signInDay.format(at) + ', ' + signInTime.format(at) + ' (Malaysia time)';
}
function showPager(total) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  accountPage = Math.min(Math.max(1, accountPage), pages);
  const pager = byId('accountPager');
  pager.hidden = pages < 2;
  pager.replaceChildren();
  if (pages < 2) return;
  const first = (accountPage - 1) * PAGE_SIZE + 1;
  const go = page => { accountPage = page; showAccounts(); byId('accountsPanel').scrollIntoView({block: 'start'}); };
  const step = (label, page, off) => {
    const button = element('button', label);
    button.type = 'button';
    button.disabled = off;
    button.onclick = () => go(page);
    return button;
  };
  const where = element('span', first + '\u2013' + Math.min(total, accountPage * PAGE_SIZE) + ' of ' + total + ' \u00b7 page ' + accountPage + ' of ' + pages);
  where.setAttribute('role', 'status');
  pager.append(step('Previous', accountPage - 1, accountPage === 1), where, step('Next', accountPage + 1, accountPage === pages));
}
function showAccounts() {
  const host = byId('users');
  const search = byId('accountSearch').value.trim().toLowerCase();
  const role = byId('roleFilter').value;
  const status = byId('statusFilter').value;
  const results = accounts.filter(user =>
    (!role || user.role === role) &&
    (!status || user.active === (status === 'active')) &&
    tm([user.username, user.email, user.displayName], search)
  );
  byId('accountCount').textContent = results.length + ' of ' + accounts.length + ' accounts';
  host.replaceChildren();
  showPager(results.length);
  if (!results.length) {
    const cell = host.insertRow().insertCell();
    cell.colSpan = 5;
    cell.textContent = 'No accounts match your filters.';
    return;
  }
  for (const user of results.slice((accountPage - 1) * PAGE_SIZE, accountPage * PAGE_SIZE)) {
    const row = host.insertRow();
    const identity = row.insertCell();
    identity.className = 'account-name';
    identity.append(element('strong', user.displayName + (user.id === actor.id ? ' (you)' : '')),
                    element('small', user.username));
    if (user.email && user.email !== user.username) identity.append(element('small', 'Recovery: ' + user.email));
    const rolePill = element('span', roles[user.role]);
    rolePill.className = 'role-pill';
    row.insertCell().append(rolePill);
    const statusPill = element('span', user.active ? 'Active' : 'Inactive');
    statusPill.className = 'status-pill' + (user.active ? '' : ' off');
    row.insertCell().append(statusPill);
    signInCell(row.insertCell(), user.lastSignIn);
    const actions = row.insertCell();
    actions.className = 'actions';
    if (!manageable(user)) {
      actions.textContent = user.id === actor.id ? 'Use My Profile' : 'Admin only';
      continue;
    }
    actions.append(actionButton('Edit', () => openEditor(user)));
    if (user.id === actor.id) continue;
    actions.append(actionButton(user.active ? 'Deactivate' : 'Activate', () => toggleAccount(user)));
    if (user.active && user.email) {   // V1C·20: also when e-mail is set up (a mail filter may hold the e-mailed code back)
      actions.append(actionButton('Reset code', () => issueResetCode(user)));
    }
    if (actor.role === 'admin') actions.append(actionButton('Delete', () => deleteAccount(user), 'danger'));
  }
}

async function toggleAccount(user) {
  if (user.active && !confirm('Deactivate ' + user.username + '? This signs them out immediately.')) return;
  await api('users/' + user.id, 'POST', {active: !user.active});
  if (original?.id === user.id) closeEditor();
  await afterChange(user.active ? 'Account deactivated.' : 'Account activated.');
}

async function deleteAccount(user) {
  if (!confirm('Permanently delete ' + user.username + '? To keep the account, use Deactivate.')) return;
  await api('users/' + user.id, 'DELETE');
  if (original?.id === user.id) closeEditor();
  await afterChange('Account deleted.');
}

function clearResetCode() {
  clearTimeout(resetTimer);
  byId('resetResult').hidden = true;
  byId('resetDigits').textContent = '';
  byId('resetUser').textContent = '';
}

async function issueResetCode(user) {
  if (!confirm('Confirm the identity of ' + user.username + ' before issuing a reset code.')) return;
  clearResetCode();
  const result = await api('users/' + user.id + '/reset-code', 'POST', {});
  byId('resetUser').textContent = result.email;
  byId('resetDigits').textContent = result.code;
  byId('resetInstructions').textContent = 'Give the code privately. The employee can enter it in Forgot password. It expires in ' + result.expiresInMinutes + ' minutes.';
  byId('resetResult').hidden = false;
  byId('resetResult').scrollIntoView({block: 'nearest'});
  resetTimer = setTimeout(clearResetCode, result.expiresInMinutes * 60000);
}

function showRegistrations(requests) {
  const host = byId('registrationRequests');
  // 1D02: someone who has not entered the e-mail code yet is listed too, and says so
  const pending = requests.filter(request => request.status === 'pending');
  const unconfirmed = request => !request.emailVerified && request.verificationMode !== 'admin';
  byId('statPending').textContent = pending.length;
  host.replaceChildren();
  if (!pending.length) {
    host.append(element('p', 'No registrations are ready for review.'));
    return;
  }
  for (const request of pending) {
    const card = element('article');
    card.className = 'reset-request';
    const identity = element('div');
    identity.className = 'reset-request-info';
    identity.append(element('strong', request.displayName), element('small', request.email),
                    element('small', request.emailVerified ? 'Email verified' : unconfirmed(request)
                      ? 'E-mail code not entered yet \u00b7 registered ' + new Date(request.requestedAt * 1000).toLocaleString('en-GB', {day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit'})
                      : 'Verify identity directly'));
    const actions = element('div');
    actions.className = 'console-actions';
    const select = element('select');
    select.setAttribute('aria-label', 'Role for ' + request.email);
    setRoleOptions(select, actor.role === 'admin' ? ['user', 'manager', 'coo'] : ['user', 'manager']);
    const decide = async (approved) => {
      const verb = approved ? 'Approve' : 'Reject';
      const skip = approved && unconfirmed(request);
      if (!confirm(skip ? request.email + ' has not entered the code we e-mailed, so nobody has proved this address is theirs. Approve only if you know this person and the address is right. Approve?'
        : verb + ' registration for ' + request.email + '?')) return;
      const buttons = [...actions.querySelectorAll('button')];
      buttons.forEach(button => { button.disabled = true; });
      try {
        await api('registration-requests/' + request.id + (approved ? '/approve' : '/reject'),
                  'POST', approved ? {role: select.value, identityConfirmed: skip} : {note: 'Application not approved'});
        await afterChange('Registration ' + (approved ? 'approved.' : 'rejected.'));
      } finally {
        buttons.forEach(button => { button.disabled = false; });
      }
    };
    const canApprove = !unconfirmed(request) || actor.role === 'admin';
    if (canApprove) actions.append(select, actionButton('Approve & activate', () => decide(true), 'primary'));
    actions.append(actionButton('Reject', () => decide(false), 'danger'));
    card.append(identity, actions);
    host.append(card);
  }
}

async function refresh() {
  const [staff, registrations, status] = await Promise.all([
    api('users'), api('registration-requests'), api('status')
  ]);
  accounts = staff.users;
  defaults = staff.defaults;
  mailConfigured = status.mailConfigured;
  byId('statTotal').textContent = accounts.length;
  byId('statActive').textContent = accounts.filter(user => user.active).length;
  byId('recoveryHelp').textContent = mailConfigured
    ? 'Employees can request a recovery code by email from the sign-in page.'
    : 'Use Reset code to help an active employee with a recovery email.';
  showAccounts();
  showRegistrations(registrations.requests);
  byId('addUserJump').disabled = false;
  showInvitations().catch(error => { byId('invitationList').textContent = error.message; });
  showSupabase().catch(error => { byId('supabaseState').textContent = error.message; });
}



// V1C22: invitations — the administrator gives e-mail, name and role; the person chooses the password
function when(seconds) {
  return seconds ? new Date(seconds * 1000).toLocaleString('en-GB', {day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}) : '';
}

async function showInvitations() {
  const host = byId('invitationList');
  const data = await api('invitations');
  const list = data.invitations || [];
  if (!list.length) {
    host.replaceChildren(element('p', 'No invitations waiting. Use + Add user to invite someone.'));
    host.firstChild.className = 'invite-empty';
    return;
  }
  host.replaceChildren(...list.map(inv => {
    const row = element('div');
    row.className = 'invite-row';
    const who = element('div');
    who.append(element('b', inv.displayName), element('small', inv.email));
    const state = element('div');
    const sent = inv.mailStatus === 'sent';
    state.append(element('span', roles[inv.role] || inv.role),
                 element('small', inv.status === 'expired' ? 'Expired ' + when(inv.expiresAt)
                   : (sent ? 'E-mailed ' + when(inv.sentAt) : (inv.mailStatus || 'Not e-mailed')) + ' · valid until ' + when(inv.expiresAt)));
    if (!sent || inv.status === 'expired') state.lastChild.className = 'bad';
    const resend = actionButton(inv.status === 'expired' ? 'Send again' : 'Resend', async () => {
      resend.disabled = true;
      try {
        const out = await api('invitations/' + inv.id + '/resend', 'POST', {});
        showLink(out.link);
        await afterChange(out.message);
      } catch (error) { notice(error.message); } finally { resend.disabled = false; }
    }, 'primary');
    const cancel = actionButton('Cancel', async () => {
      if (!confirm('Cancel the invitation for ' + inv.email + '? The link stops working.')) return;
      try {
        await api('invitations/' + inv.id + '/cancel', 'POST', {});
        await afterChange('Invitation cancelled.');
      } catch (error) { notice(error.message); }
    }, 'danger');
    row.append(who, state, resend, cancel);
    return row;
  }));
}

function showLink(link) {
  const box = byId('inviteLinkBox');
  byId('inviteLink').textContent = link || '';
  box.hidden = !link;
  if (link) {
    byId('editorPanel').hidden = false;
    box.scrollIntoView({block: 'nearest'});
  }
}

// V1C22: Supabase → Authentication → Users kept the same as Team accounts
async function showSupabase() {
  const state = byId('supabaseState');
  const extra = byId('supabaseExtra');
  const button = byId('supabaseSync');
  const info = await api('supabase-users');
  extra.replaceChildren();
  button.disabled = !info.enabled || actor.role !== 'admin';
  if (!info.enabled || info.error) {
    state.className = 'mail-state off';
    state.textContent = info.enabled ? info.reason : 'Not connected yet: ' + info.reason + '. Then restart BoilerMech.';
    return;
  }
  const missing = info.missingInSupabase || [];
  state.className = 'mail-state ' + (missing.length ? 'off' : 'ok');
  state.textContent = missing.length
    ? missing.length + ' of ' + info.accounts + ' accounts are not in Supabase yet (' + missing.join(', ') + '). Press Sync with Supabase.'
    : 'In step: all ' + info.accounts + ' accounts are Supabase users. New, invited and deleted accounts follow automatically.';
  for (const other of info.onlyInSupabase || []) {
    const row = element('div');
    row.className = 'invite-row';
    const who = element('div');
    who.append(element('b', other.email), element('small', other.registering
      ? 'Registering now — waiting in the registration queue'
      : 'Only in Supabase — no BoilerMech account'));
    row.append(who, element('span'), element('span'), element('span'));
    if (!other.registering && actor.role === 'admin') {
      const remove = actionButton('Remove from Supabase', async () => {
        if (!confirm('Remove ' + other.email + ' from Supabase Authentication? BoilerMech accounts are not touched.')) return;
        remove.disabled = true;
        try {
          await api('supabase-users/remove', 'POST', {email: other.email});
          await afterChange(other.email + ' removed from Supabase.');
        } catch (error) { notice(error.message); remove.disabled = false; }
      }, 'danger');
      row.lastChild.replaceWith(remove);
    }
    extra.append(row);
  }
}

byId('supabaseSync').onclick = async () => {
  const button = byId('supabaseSync');
  button.disabled = true;
  try {
    const out = await api('supabase-users/sync', 'POST', {});
    const parts = [];
    if (out.created.length) parts.push(out.created.length + ' added');
    if (out.updated.length) parts.push(out.updated.length + ' updated');
    if (out.failed.length) parts.push(out.failed.length + ' failed (' + out.failed.join('; ') + ')');
    await afterChange('Supabase synchronised: ' + (parts.join(', ') || 'nothing to change') + '.');
  } catch (error) {
    notice(error.message);
  } finally {
    button.disabled = false;
  }
};
byId('copyInviteLink').onclick = async () => {
  try {
    await navigator.clipboard.writeText(byId('inviteLink').textContent);
    notice('Invitation link copied.');
  } catch {
    notice('Select the link to copy it manually.');
  }
};

async function afterChange(message) {
  try {
    await refresh();
    notice(message);
  } catch (error) {
    notice(message + ' Could not refresh the list. ' + error.message);
  }
}

function applyPermissions(role, values = defaults[role]) {
  for (const key of Object.keys(modules)) {
    const select = byId('perm_' + key);
    select.value = values[key] || 'none';
    select.disabled = role === 'admin' || (key === 'users' && role !== 'coo');
    select.parentElement.hidden = key === 'users' && role !== 'coo';
  }
}

function openEditor(user) {
  original = user;
  editor.reset();
  const login = byId('username');
  login.type = user?.username.includes('@') || !user ? 'email' : 'text';
  login.value = user?.username || '';
  byId('display').value = user?.displayName || '';
  byId('accountEmail').value = user?.email || '';
  if (user && user.email !== user.username) byId('accountEmail').dataset.auto = 'off';
  byId('active').checked = user?.active ?? true;
  const inviting = !user;
  byId('recoveryLabel').hidden = inviting;
  byId('activeLabel').hidden = inviting;
  byId('inviteExplain').hidden = !inviting;
  byId('inviteLinkBox').hidden = true;
  byId('loginText').textContent = inviting ? 'Email (the invitation goes here)' : 'Login';
  byId('loginHelp').textContent = inviting ? 'Their work email — they sign in with it.' : 'Use a work email for new accounts.';
  const self = user?.id === actor.id;
  byId('active').disabled = self;
  byId('passwordLabel').hidden = self || inviting;
  byId('password').disabled = self || inviting;
  byId('password').required = false;
  byId('passwordHint').textContent = 'Leave blank to keep the current password.';
  setRoleOptions(byId('role'), actor.role === 'admin' ? Object.keys(roles) : ['user', 'manager']);
  byId('role').disabled = self;
  byId('role').value = user?.role || 'user';
  applyPermissions(byId('role').value, user?.permissions);
  byId('formTitle').textContent = user ? 'Edit ' + user.displayName : 'Invite a new user';
  byId('save').textContent = user ? 'Save changes' : 'Send invitation email';
  byId('editorNotice').textContent = '';
  byId('save').disabled = false;
  byId('editorPanel').hidden = false;
  login.focus();
}

function closeEditor() {
  byId('editorPanel').hidden = true;
  byId('inviteLinkBox').hidden = true;
  editor.reset();
  original = undefined;
}

async function saveAccount(event) {
  event.preventDefault();
  editor.inert = true;   // 1D21: what would be typed while it is being saved would be lost when the form closes
  try { await sendAccount(); } finally { editor.inert = false; }
}

async function sendAccount() {
  const button = byId('save');
  button.disabled = true;
  byId('editorNotice').textContent = '';
  const user = original;
  const permissions = Object.fromEntries(Object.keys(modules).map(key => [key, byId('perm_' + key).value]));
  if (!user) {
    try {
      const out = await api('invitations', 'POST', {
        email: byId('username').value.trim(), displayName: byId('display').value.trim(),
        role: byId('role').value, permissions
      });
      if (out.link) {
        byId('editorNotice').textContent = out.message;
        showLink(out.link);
        byId('save').disabled = true;
        await refresh();
        return;
      }
      closeEditor();
      await afterChange(out.message);
    } catch (error) {
      byId('editorNotice').textContent = error.message;
      button.disabled = false;
    }
    return;
  }
  const changes = {
    username: byId('username').value.trim(),
    displayName: byId('display').value.trim(),
    email: byId('accountEmail').value.trim(),
    role: byId('role').value,
    active: byId('active').checked
  };
  const payload = Object.fromEntries(Object.entries(changes)
    .filter(([key, value]) => !user || value !== (user[key] ?? '')));
  if (!user || Object.keys(permissions).some(key => permissions[key] !== (user.permissions[key] || 'none'))) {
    payload.permissions = permissions;
  }
  if (byId('password').value) payload.password = byId('password').value;
  const identityChanged = Object.hasOwn(payload, 'username') || Object.hasOwn(payload, 'email');
  try {
    if (user && !Object.keys(payload).length) {
      byId('editorNotice').textContent = 'No changes to save.';
      return;
    }
    if (user?.id === actor.id && identityChanged && !confirm('Changing your email signs you out. Continue?')) return;
    await api(user ? 'users/' + user.id : 'users', 'POST', payload);
    if (user?.id === actor.id && identityChanged) {
      location.replace('/login.html');
      return;
    }
    closeEditor();
    await afterChange(user ? 'Account updated.' : 'Account created.');
  } catch (error) {
    byId('editorNotice').textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

for (const [heading, list] of groups) {
 const box = element('section');
 box.className = 'module-group';
 box.append(element('h4', heading));
 const grid = element('div');
 grid.className = 'modules';
 box.append(grid);
 byId('modules').append(box);
 for (const [key, [label, hint]] of Object.entries(list)) {
  const field = element('label');
  const words = element('span');
  words.className = 'module-words';
  words.append(element('b', label), element('small', hint));
  field.append(words);
  field.className = 'module';
  const select = element('select');
  select.id = 'perm_' + key;
  // 1C52: the Review right is a yes / no — everybody sees the reviews; only these accounts can add one
  // 1C91: the Approve right too — who approves jobs and invoice reviews (managers by default; anyone it is given to)
  select.replaceChildren(...(key === 'review' ? [['none', 'No'], ['edit', 'Yes — can mark as reviewed']]
    : key === 'approve' ? [['none', 'No'], ['edit', 'Yes — can approve']] : Object.entries(levels))
    .map(([value, text]) => new Option(text, value)));
  if (key === 'review' || key === 'approve') field.classList.add('module-review');
  field.append(select);
  grid.append(field);
 }
}

byId('addUserJump').onclick = () => openEditor();
byId('cancel').onclick = closeEditor;
byId('role').onchange = () => applyPermissions(byId('role').value);
byId('dismissResetCode').onclick = clearResetCode;
byId('copyResetCode').onclick = async () => {
  try {
    await navigator.clipboard.writeText(byId('resetDigits').textContent);
    notice('Reset code copied.');
  } catch {
    notice('Select the code to copy it manually.');
  }
};
// a new search or filter starts from the first page
const refilter = () => { accountPage = 1; if (actor) showAccounts(); };
byId('accountSearch').oninput = refilter;
byId('roleFilter').onchange = refilter;
byId('statusFilter').onchange = refilter;
byId('username').oninput = () => {
  const recovery = byId('accountEmail');
  if (recovery.dataset.auto !== 'off') recovery.value = byId('username').value.trim();
};
editor.addEventListener('reset', () => {
  byId('accountEmail').dataset.auto = '';
});
byId('accountEmail').oninput = () => { byId('accountEmail').dataset.auto = 'off'; };
editor.onsubmit = saveAccount;

async function connect() {
  const button = byId('refreshAccounts');
  button.disabled = true;
  try {
    const session = await api('me');
    if (!session.canManageUsers) throw Error('User Management permission required.');
    actor = session.user;
    csrf = session.csrf;
    byId('scope').textContent = actor.role === 'admin'
      ? 'Manage all account roles and module permissions.'
      : 'Manage User and Manager accounts and review their registrations.';
    await refresh();
    notice();
  } catch (error) {
    notice(error.message);
  } finally {
    button.disabled = false;
  }
}
byId('refreshAccounts').onclick = connect;
connect();
