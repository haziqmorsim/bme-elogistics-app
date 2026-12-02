'use strict';
const byId = id => document.getElementById(id);
const detailsForm = byId('detailsForm');
const passwordForm = byId('passwordForm');
const profileFields = ['displayName', 'department', 'jobTitle'];
let csrf = '';
let savedProfile;

async function accountRequest(path, changes) {
  const options = {cache: 'no-store', credentials: 'same-origin'};
  if (changes) {
    options.method = 'POST';
    options.headers = {'Content-Type': 'application/json', 'X-BM-CSRF': csrf};
    options.body = JSON.stringify(changes);
  }
  const response = await fetch('/api/auth/' + path, options);
  if (response.status === 401) location.replace('/login.html');
  const data = await response.json();
  if (!response.ok) throw Error(data.error || 'Account request failed. Please retry.');
  return data;
}

function status(id, message, isError = false) {
  const element = byId(id);
  element.textContent = message;
  element.dataset.error = isError;
}

function showProfile(user) {
  savedProfile = user;
  byId('accountTitle').textContent = user.displayName;
  byId('profileBadge').textContent = user.displayName.trim().split(/\s+/).slice(0,2)
    .map(part => Array.from(part)[0]).join('').toUpperCase() || 'BM';
  byId('loginName').textContent = user.username;
  byId('recoveryEmail').textContent = user.email || 'Not set';
  byId('accountRole').textContent = {user: 'User', manager: 'Manager', coo: 'COO', admin: 'Administrator'}[user.role];
  for (const key of profileFields) detailsForm.elements[key].value = user[key] || '';
}

async function submit(form, statusId, action) {
  const button = form.querySelector('button[type="submit"]');
  button.disabled = true;
  status(statusId, '');
  try {
    await action(Object.fromEntries(new FormData(form)));
  } catch (error) {
    status(statusId, error.message, true);
  } finally {
    button.disabled = false;
  }
}

detailsForm.addEventListener('submit', event => {
  event.preventDefault();
  submit(detailsForm, 'detailsStatus', async values => {
    const changes = Object.fromEntries(profileFields
      .map(key => [key, values[key].trim()])
      .filter(([key, value]) => value !== (savedProfile[key] || '')));
    if (Object.keys(changes).length) {
      const data = await accountRequest('profile', changes);
      showProfile(data.user);
      status('detailsStatus', 'Profile saved.');
    } else {
      status('detailsStatus', 'No changes to save.');
    }
  });
});

passwordForm.addEventListener('submit', event => {
  event.preventDefault();
  submit(passwordForm, 'passwordStatus', async ({currentPassword, newPassword, confirmation}) => {
    if (newPassword !== confirmation) throw Error('New passwords do not match.');
    if (newPassword === currentPassword) throw Error('Choose a different password.');
    await accountRequest('change-password', {currentPassword, newPassword});
    passwordForm.reset();
    location.replace('/login.html?password_changed=1');
  });
});

(async () => {
  try {
    const [session, profile] = await Promise.all([accountRequest('me'), accountRequest('profile')]);
    csrf = session.csrf;
    byId('manageUsers').hidden = !session.canManageUsers;
    showProfile(profile.user);
    byId('loadStatus').hidden = true;
    byId('profileLayout').hidden = false;
  } catch (error) {
    status('loadStatus', error.message, true);
  }
})();
