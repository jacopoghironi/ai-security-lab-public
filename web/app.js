// Small client for the local API. It never decides access: the server checks
// the session cookie (HttpOnly, not readable here) and permissions on every call.
// All server text is shown with textContent, never parsed as HTML.
'use strict';

const API_HEADERS = { 'X-Lab-Request': '1' };

const STATUS_TEXT = {
  ok: ['Answer from your authorized documents.', 'ok'],
  abstained: ['The authorized sources do not contain enough information to answer.', 'warn'],
  insufficient_information: ['No authorized document matches this question.', 'warn'],
  context_changed: ['Your documents changed while answering. Please ask again.', 'warn'],
  invalid_adapter_response: ['The answer was rejected by the safety checks.', 'error'],
  unverified: ['The answer could not be checked against your documents, so it is not shown.', 'warn'],
  adapter_unavailable: ['The answering service is not available right now.', 'error'],
  context_unavailable: ['The documents are not available right now.', 'error'],
};

const MODE_TEXT = {
  simulated: 'Mode: offline simulator (quotes an excerpt, not an AI answer).',
  local_model: 'Mode: local model on this computer.',
};

function $(id) { return document.getElementById(id); }

async function callApi(method, path, body) {
  const options = { method, headers: { ...API_HEADERS }, credentials: 'same-origin', cache: 'no-store' };
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  let data = null;
  if (response.status !== 204) {
    try { data = await response.json(); } catch { data = null; }
  }
  // Seconds the server asks us to wait after a 429; bounded so a bad value cannot lock the page.
  const retry = parseInt(response.headers.get('Retry-After') || '', 10);
  const retryAfter = Number.isFinite(retry) ? Math.min(Math.max(retry, 1), 60) : 60;
  return { status: response.status, data, retryAfter };
}

// The server's limit is the real protection; this only keeps the button off
// and shows how long is left, so the user does not keep clicking.
const cooldowns = new Map();

function coolingDown(button) { return cooldowns.has(button); }

function startCooldown(button, idleLabel, seconds, showMessage) {
  clearInterval(cooldowns.get(button));
  let left = seconds;
  const tick = () => {
    if (left <= 0) {
      clearInterval(cooldowns.get(button));
      cooldowns.delete(button);
      button.disabled = false;
      button.textContent = idleLabel;
      showMessage('You can try again now.');
      return;
    }
    button.disabled = true;
    button.textContent = 'Wait ' + left + ' s';
    showMessage('Too many requests in the last minute. This is a safety limit. Try again in ' + left + ' seconds.');
    left -= 1;
  };
  cooldowns.set(button, setInterval(tick, 1000));
  tick();
}

function show(view) {
  $('login-view').hidden = view !== 'login';
  $('ask-view').hidden = view !== 'ask';
}

function clearChildren(element) {
  while (element.firstChild) element.removeChild(element.firstChild);
}

function renderDocuments(titles) {
  const list = $('document-list');
  clearChildren(list);
  for (const title of titles) {
    const item = document.createElement('li');
    item.textContent = String(title);
    list.appendChild(item);
  }
  $('document-count').textContent = String(titles.length);
}

function renderResult(status, answer, mode, sources) {
  const [text, kind] = STATUS_TEXT[status] || ['The request could not be completed.', 'error'];
  const statusElement = $('result-status');
  statusElement.textContent = text;
  statusElement.className = 'status ' + kind;
  // Only a validated 'ok' answer is shown; other statuses carry fixed server text.
  $('result-answer').textContent = status === 'ok' && typeof answer === 'string' ? answer : '';
  $('result-mode').textContent = MODE_TEXT[mode] || '';
  const list = $('sources');
  clearChildren(list);
  const valid = Array.isArray(sources) ? sources : [];
  for (const source of valid) {
    const item = document.createElement('li');
    const title = document.createElement('span');
    title.className = 'source-title';
    title.textContent = String(source.id) + ' - ' + String(source.title);
    const excerpt = document.createElement('span');
    excerpt.className = 'source-excerpt';
    excerpt.textContent = String(source.excerpt);
    item.append(title, excerpt);
    list.appendChild(item);
  }
  $('sources-heading').hidden = valid.length === 0;
  $('result').hidden = false;
}

function renderError(message) {
  renderResult('__error__', '', '', []);
  $('result-status').textContent = message;
}

// Display only: the server sends the user of the current session; the page
// never decides identity or access.
function renderUser(user) {
  const known = user && typeof user.id === 'string' && typeof user.department === 'string';
  const labels = { engineering: 'Engineering', customer_support: 'Customer Support', hr: 'HR' };
  const department = known ? (labels[user.department] || user.department.replace(/_/g, ' ')) : '';
  $('signed-in').textContent = known
    ? 'Signed in as ' + user.id + ' (' + department + ' department).'
    : 'Signed in.';
}

async function loadSession() {
  const { status, data } = await callApi('GET', '/api/documents');
  if (status === 200 && data && Array.isArray(data.titles)) {
    renderUser(data.user);
    renderDocuments(data.titles);
    show('ask');
    $('question').focus();
  } else {
    show('login');
    $('user-id').focus();
  }
}

function signedOut(message) {
  $('result').hidden = true;
  $('question').value = '';
  renderDocuments([]);
  renderUser(null);
  $('login-message').textContent = message || '';
  show('login');
}

async function onLogin(event) {
  event.preventDefault();
  const button = $('login-button');
  if (coolingDown(button)) return;
  button.disabled = true;
  $('login-message').textContent = '';
  let cooling = false;
  try {
    const { status, retryAfter } = await callApi('POST', '/api/login', {
      user_id: $('user-id').value, password: $('password').value,
    });
    $('password').value = '';
    if (status === 200) {
      await loadSession();
    } else if (status === 429) {
      cooling = true;
      startCooldown(button, 'Sign in', retryAfter, (text) => { $('login-message').textContent = text; });
    } else {
      $('login-message').textContent = 'Sign-in failed. Check user ID and password.';
    }
  } catch {
    $('login-message').textContent = 'The local server is not reachable.';
  } finally {
    if (!cooling) button.disabled = false;
  }
}

async function onAsk(event) {
  event.preventDefault();
  const question = $('question').value.trim();
  if (!question) return;
  if (question.split(/\s+/).length > 16) {
    renderError('Please use at most 16 words.');
    return;
  }
  const button = $('ask-button');
  if (coolingDown(button)) return;
  button.disabled = true;
  button.textContent = 'Asking...';
  let cooling = false;
  try {
    const { status, data, retryAfter } = await callApi('POST', '/api/ask', { question });
    if (status === 401) {
      signedOut('Your session ended. Please sign in again.');
    } else if (status === 422) {
      renderError('This question is not accepted (length or characters).');
    } else if (status === 429) {
      cooling = true;
      startCooldown(button, 'Ask', retryAfter, renderError);
    } else if (data && typeof data.status === 'string') {
      renderResult(data.status, data.answer, data.mode, data.sources);
    } else {
      renderError('The request could not be completed.');
    }
  } catch {
    renderError('The local server is not reachable.');
  } finally {
    if (!cooling) {
      button.disabled = false;
      button.textContent = 'Ask';
    }
  }
}

async function onLogout() {
  try { await callApi('POST', '/api/logout', {}); } catch { /* the cookie expires anyway */ }
  signedOut('You are signed out.');
}

document.addEventListener('DOMContentLoaded', () => {
  $('login-form').addEventListener('submit', onLogin);
  $('ask-form').addEventListener('submit', onAsk);
  $('logout-button').addEventListener('click', onLogout);
  loadSession().catch(() => show('login'));
});
