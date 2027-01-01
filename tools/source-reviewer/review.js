const nav = document.querySelector('nav');
const input = document.querySelector('input[type=search]');
const only = document.querySelector('#only');
const unitButtons = document.querySelectorAll('.units button');
let counts = null;
let byCommit = new Map();
let commitPercentage = localStorage.getItem('review.commitPercentage') === 'true';
const folders = [...nav.querySelectorAll('details')];
const links = [...nav.querySelectorAll('a')];
const current = nav.querySelector('[aria-current]');
const badge = document.querySelector('.count');
const revision = document.body.dataset.revision;
const viewQuery = revision ? '?rev=' + revision : '';
// A snapshot switch keeps the current file when available. Canonicalize
// the fallback chosen by the server so links and refreshes keep that file.
if (new URLSearchParams(location.search).has('prefer')) {
  history.replaceState(null, '', (current?.href || '/' + viewQuery) + location.hash);
}
let percentage = localStorage.getItem('review.unit') === 'percent';
only.checked = localStorage.getItem('review.only') === 'true';

function filterTree() {
  const query = input.value.trim().toLowerCase();
  for (const file of links) {
    file.hidden = !file.title.toLowerCase().includes(query) ||
      (only.checked && !file.querySelector('.pending'));
  }
  for (const folder of folders) {
    folder.hidden = !folder.querySelector('a:not([hidden])');
    if (query) folder.open = !folder.hidden;
    else if (folder.contains(current)) folder.open = true;
  }
  document.querySelector('#empty').hidden = !!nav.querySelector('a:not([hidden])');
}

function format(count, total, asPercent = percentage) {
  if (!asPercent) return count.toLocaleString();
  const value = total ? 100 * count / total : 0;
  if (value > 0 && value < 0.1) return '<0.1%';
  if (value > 99.9 && value < 100) return '>99.9%';
  return Number(value.toFixed(1)) + '%';
}

function renderCount(item, path, sha = null) {
  const result = sha ? byCommit.get(path)?.[sha] : counts?.get(path);
  item.classList.toggle('pending', result?.[0] > 0);
  if (!result) {
    item.textContent = counts ? '—' : '…';
    item.title = sha && counts?.has(path) ? 'No AI lines from this commit in this file'
      : counts ? 'No line count available' : 'Loading line counts';
    return;
  }
  const [count, total] = result;
  item.textContent = format(count, total, !!sha || percentage);
  item.title = count.toLocaleString() + ' of ' + total.toLocaleString() +
    (sha ? ' AI lines from ' + sha.slice(0, 8) + ' unreviewed' : ' lines unreviewed');
}

function renderCounts() {
  for (const button of unitButtons) {
    const unit = commitPercentage && button.closest('#changes') ? 'commit'
      : percentage ? 'percent' : 'lines';
    button.setAttribute('aria-pressed', String(button.dataset.unit === unit));
  }
  for (const item of nav.querySelectorAll('small')) renderCount(item, item.parentElement.title);
  for (const item of document.querySelectorAll('#changes small')) {
    renderCount(item, item.dataset.path, commitPercentage ? item.dataset.sha : null);
  }
  badge.textContent = format(Number(badge.dataset.count), Number(badge.dataset.total)) + ' unreviewed';
}

input.addEventListener('input', filterTree);
only.onchange = () => {
  localStorage.setItem('review.only', only.checked);
  filterTree();
};
for (const button of unitButtons) {
  button.onclick = () => {
    if (button.closest('#changes')) {
      commitPercentage = button.dataset.unit === 'commit';
      localStorage.setItem('review.commitPercentage', commitPercentage);
    }
    if (button.dataset.unit !== 'commit') {
      percentage = button.dataset.unit === 'percent';
      localStorage.setItem('review.unit', button.dataset.unit);
    }
    renderCounts();
  };
}

async function loadCounts(initial = false) {
  if (initial) only.disabled = true;
  try {
    const response = await fetch('/counts' + viewQuery);
    if (!response.ok) throw new Error();
    const data = await response.json();
    counts = new Map(Object.entries(data.counts));
    byCommit = new Map(Object.entries(data.byCommit));
    showComments(data.comments, data.prefix, data.missing);
    only.disabled = false;
    document.querySelector('#error').hidden = true;
  } catch {
    document.querySelector('#error').hidden = false;
    only.checked = false;
    counts = new Map();
    byCommit.clear();
    showComments(null);
  }
  renderCounts();
  nav.setAttribute('aria-busy', 'false');
  filterTree();
  if (initial) current?.scrollIntoView({block: 'nearest'});
}

renderCounts();


const aside = document.querySelector('aside');
const browse = document.querySelector('#browse');
const hashes = document.querySelector('#hashes');
const divider = document.querySelector('#divider');
const narrow = matchMedia('(max-width: 760px)');

function showHashes(show) {
  document.body.classList.toggle('hide-hashes', !show);
  hashes.setAttribute('aria-pressed', String(show));
}
showHashes(localStorage.getItem('review.hashes') !== 'false');
hashes.onclick = () => {
  const show = hashes.getAttribute('aria-pressed') !== 'true';
  showHashes(show);
  localStorage.setItem('review.hashes', show);
};

const files = document.querySelector('#files');
const gitView = document.querySelector('#git');
const gitButton = document.querySelector('#show-git');
const commentView = document.querySelector('#comments');
const commentButton = document.querySelector('#show-comments');
let savedView = localStorage.getItem('review.files') === 'false' ? null
  : [files, gitView, commentView].find(view => view.id === localStorage.getItem('review.view')) || files;

function showSidebar(view, remember = true) {
  aside.hidden = !view;
  commentView.hidden = view !== commentView;
  commentButton.setAttribute('aria-expanded', String(view === commentView));
  files.hidden = view !== files;
  gitView.hidden = view !== gitView;
  browse.setAttribute('aria-expanded', String(view === files));
  gitButton.setAttribute('aria-expanded', String(view === gitView));
  if (view) updateDivider();
  if (remember && !narrow.matches) {
    savedView = view;
    localStorage.setItem('review.files', !!view);
    if (view) localStorage.setItem('review.view', view.id);
  }
  if (view === gitView) loadCommit();
  else selectedCommit?.removeAttribute('aria-current');
}

function restoreSidebar() {
  showSidebar(narrow.matches ? null : savedView, false);
}
commentButton.onclick = () => showSidebar(commentView.hidden ? commentView : null);
browse.onclick = () => showSidebar(files.hidden ? files : null);
gitButton.onclick = () => showSidebar(gitView.hidden ? gitView : null);
narrow.addEventListener('change', restoreSidebar);

function updateDivider() {
  divider.setAttribute('aria-valuenow', aside.offsetWidth);
  divider.setAttribute('aria-valuemax', Math.round(innerWidth * (narrow.matches ? .9 : .6)));
}
function resizeFiles(width) {
  aside.style.setProperty('--sidebar', width + 'px');
  updateDivider();
}
const savedWidth = Number(localStorage.getItem('review.width'));
if (savedWidth) resizeFiles(savedWidth);

window.addEventListener('resize', () => {
  if (!aside.hidden) updateDivider();
});
divider.onpointerdown = event => {
  if (event.button !== 0) return;
  event.preventDefault();
  divider.setPointerCapture(event.pointerId);
};
divider.onpointermove = event => {
  if (divider.hasPointerCapture(event.pointerId)) resizeFiles(event.clientX);
};
divider.onlostpointercapture = () => localStorage.setItem('review.width', aside.offsetWidth);
divider.onkeydown = event => {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
  event.preventDefault();
  resizeFiles(aside.offsetWidth + (event.key === 'ArrowLeft' ? -10 : 10));
  localStorage.setItem('review.width', aside.offsetWidth);
};

document.addEventListener('keydown', event => {
  if (event.target.closest('dialog')) return;
  if (event.ctrlKey && event.shiftKey && !event.altKey && !event.metaKey && !event.isComposing &&
      ['e', 'g', 'm', 'y'].includes(event.key.toLowerCase())) {
    event.preventDefault();
    if (event.repeat) return;
    if (event.key.toLowerCase() === 'e') browse.click();
    else if (event.key.toLowerCase() === 'g') gitButton.click();
    else if (event.key.toLowerCase() === 'y') {
      commentButton.click();
      if (!commentView.hidden) {
        const first = commentView.querySelector('.edit-comment') || commentView.querySelector('.compare-comment');
        (first || commentButton).focus();
      }
    } else historyPanel.open = !historyPanel.open;
  } else if (event.target.closest('select')) {
    return;
  } else if (event.key === '/' && event.target !== input && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    showSidebar(files, false);
    input.focus();
  } else if (event.key === 'Escape') {
    if (narrow.matches || event.target === input) restoreSidebar();
    input.blur();
  } else if (event.key === 'Enter' && event.target === input) {
    nav.querySelector('a:not([hidden])')?.click();
  }
});

const source = document.querySelector('.source');
source.style.setProperty('--line-number-width', badge.dataset.total.length + 'ch');
const notice = document.querySelector('#notice');
const arrows = [...document.querySelectorAll('.arrows button')];
let pending = 0;
let writes = Promise.resolve();
let marks = document.body.dataset.marks;

let cursor = null;
let cursorActive = false;

const historyPanel = document.querySelector('#history');
const graph = document.querySelector('#graph');
const tip = document.querySelector('#commit-tip');
const newest = graph.querySelector('circle:last-child');
let graphFocus = newest;
newest.tabIndex = 0;

const snapshotNode = document.getElementById('commit-' + revision);
snapshotNode?.classList.add('snapshot');
let selectedCommit = document.getElementById(sessionStorage.getItem('review.commit')) || snapshotNode || newest;
let commitRequest;

const changes = gitView.querySelector('#changes');
const fileLinks = new Map(links.map(link => [link.title, link]));
const changeLabels = {A: 'Added', M: 'Modified', D: 'Deleted', R: 'Renamed', C: 'Copied', T: 'Type changed'};

restoreSidebar();

function renderChanges(files, sha) {
  changes.querySelector('h3').textContent = files.length
    ? 'Changed files · ' + files.length : 'No changes in this directory';
  changes.querySelector('.units').hidden = !files.length;
  const list = changes.querySelector('ul');
  list.replaceChildren();
  for (const file of files) {
    const row = document.createElement('li');
    const link = fileLinks.get(file.path);
    const item = document.createElement(link ? 'a' : 'span');
    if (link) {
      item.href = link.href;
      if (link === current) item.setAttribute('aria-current', 'page');
    }
    const status = document.createElement('b');
    status.textContent = file.status;
    status.setAttribute('aria-label', changeLabels[file.status] || file.status);
    const path = file.from ? file.from + ' → ' + file.path : file.path;
    item.title = status.getAttribute('aria-label') + ' · ' + path +
      (link ? '' : ' · Unavailable in this view');
    const count = document.createElement('small');
    count.dataset.path = file.path;
    count.dataset.sha = sha;
    renderCount(count, file.path, commitPercentage ? sha : null);
    item.append(status, path, count);
    row.append(item);
    list.append(row);
  }
  changes.hidden = false;
}

async function loadCommit() {
  commitRequest?.abort();
  commitRequest = new AbortController();
  const {signal} = commitRequest;
  const node = selectedCommit;
  node.setAttribute('aria-current', 'true');
  const sha = node.id.slice(7);
  const message = gitView.querySelector('#message');
  const details = gitView.querySelector('dl');
  gitView.scrollTop = 0;
  const checkout = gitView.querySelector('#checkout');
  checkout.href = '?' + new URLSearchParams({rev: sha, prefer: current?.title || ''});
  checkout.querySelector('code').textContent = sha.slice(0, 8);
  message.textContent = 'Loading commit…';
  changes.hidden = true;
  details.replaceChildren();
  try {
    const response = await fetch('/commit?sha=' + sha, {signal});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (signal.aborted) return;
    message.textContent = data.message || '(No message)';
    renderChanges(data.files, sha);
    const fields = [
      ['Author', data.author],
      ['Authored', new Date(data.authored).toLocaleString()],
      ['Committer', data.committer],
      ['Committed', new Date(data.committed).toLocaleString()],
      ['Commit hash', sha],
      ['Parents', data.parents.replaceAll(' ', '\n') || 'None']
    ];
    for (const [name, value] of fields) {
      const label = document.createElement('dt');
      const text = document.createElement('dd');
      label.textContent = name;
      if (name === 'Commit hash') {
        const link = document.createElement('a');
        link.href = checkout.href;
        link.title = checkout.title;
        link.textContent = value;
        text.append(link);
      } else {
        text.textContent = value;
      }
      details.append(label, text);
    }
  } catch {
    if (!signal.aborted) message.textContent = 'Couldn’t load this commit. Select it to retry.';
  }
}

function inspectCommit(node) {
  tip.hidden = true;
  selectedCommit.removeAttribute('aria-current');
  selectedCommit = node;
  sessionStorage.setItem('review.commit', node.id);
  setGraphFocus(node);
  showSidebar(gitView);
  node.scrollIntoView({block: 'nearest', inline: 'nearest'});
}

graph.onpointerdown = event => {
  if (event.target.matches('circle')) event.preventDefault();
};
graph.onclick = event => {
  if (event.target.matches('circle')) inspectCommit(event.target);
};

function* selectedTextLines(range) {
  const start = range.startContainer;
  const element = start.nodeType === Node.TEXT_NODE ? start.parentElement : start;
  let line = start === source ? source.children[range.startOffset]
    : element.closest('.line') || source.querySelector('.line');
  while (line?.matches('.line') && range.intersectsNode(line)) {
    if (touchesCode(range, line.querySelector('code'))) yield line;
    line = line.nextElementSibling;
  }
}

function setGraphFocus(node) {
  graphFocus.tabIndex = -1;
  graphFocus = node;
  node.tabIndex = 0;
}

function updateGraph() {
  if (!historyPanel.open) return;
  const selection = window.getSelection();
  const range = !selection.isCollapsed && selection.getRangeAt(0);
  const lines = range && range.intersectsNode(source)
    ? selectedTextLines(range)
    : source.querySelectorAll('.selected, .cursor');
  const matches = new Set();
  for (const line of lines) {
    const node = document.getElementById('commit-' + line.dataset.sha);
    if (node) matches.add(node);
  }
  for (const node of graph.querySelectorAll('.match')) node.classList.remove('match');
  for (const node of matches) node.classList.add('match');
  document.querySelector('#matches').textContent = matches.size
    ? matches.size + (matches.size === 1 ? ' commit' : ' commits') : '';
  if (!graph.contains(document.activeElement)) {
    const current = !range && cursorActive && cursor && document.getElementById('commit-' + cursor.dataset.sha);
    const node = current || matches.values().next().value || newest;
    setGraphFocus(node);
    if (matches.size) node.scrollIntoView({block: 'nearest', inline: 'nearest'});
  }
}

historyPanel.open = localStorage.getItem('review.history') !== 'false';
graph.scrollLeft = graph.scrollWidth;
historyPanel.ontoggle = () => {
  localStorage.setItem('review.history', historyPanel.open);
  updateGraph();
};
document.addEventListener('selectionchange', updateGraph);

function showCommit(node) {
  if (!node.matches('circle')) return;
  tip.querySelector('strong').textContent = node.dataset.message || '(No subject)';
  tip.querySelector('code').textContent = node.id.slice(7, 15);
  tip.querySelector('span').textContent = node.dataset.author;
  tip.querySelector('time').textContent = new Date(node.dataset.time).toLocaleString();
  tip.hidden = false;
  const box = node.getBoundingClientRect();
  const bounds = graph.getBoundingClientRect();
  if (box.right < bounds.left || box.left > bounds.right || box.bottom < bounds.top || box.top > bounds.bottom) {
    tip.hidden = true;
    return;
  }
  const left = box.left + (box.width - tip.offsetWidth) / 2;
  tip.style.left = Math.max(12, Math.min(left, innerWidth - tip.offsetWidth - 12)) + 'px';
  tip.style.bottom = innerHeight - box.top + 10 + 'px';
}

graph.onpointerover = graph.onfocusin = event => showCommit(event.target);
graph.onpointerout = graph.onfocusout = () => { tip.hidden = true; };
graph.onscroll = () => {
  tip.hidden = true;
  if (graphFocus === document.activeElement) showCommit(graphFocus);
};
graph.onkeydown = event => {
  if ((event.key === 'Enter' || event.key === ' ') && event.target.matches('circle')) {
    event.preventDefault();
    if (!event.repeat) inspectCommit(event.target);
    return;
  }
  if (event.key === 'Escape') tip.hidden = true;
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
  event.preventDefault();
  const next = event.key === 'ArrowLeft' ? event.target.previousElementSibling : event.target.nextElementSibling;
  if (!next?.matches('circle')) return;
  setGraphFocus(next);
  next.focus();
};

// On a one-line step the old cursor either joins the range or leaves it.
function moveCursor(line, extend = false) {
  if (!line) return;
  if (extend && cursor) {
    if (!line.classList.contains('selected')) cursor.classList.add('selected');
  } else {
    for (const row of source.querySelectorAll('.selected')) row.classList.remove('selected');
  }
  cursor?.classList.remove('cursor');
  cursor = line;
  cursorActive = true;
  cursor.classList.remove('selected');
  cursor.classList.add('cursor');
  updateGraph();
}

function followLink() {
  // Deferred scripts can run before the browser applies :target on a new tab.
  const target = /^#L\d+$/.test(location.hash) && document.getElementById(location.hash.slice(1));
  moveCursor(target || source.querySelector('.line'));
  cursorActive = !!target;
}
followLink();
window.addEventListener('hashchange', followLink);

function updateArrows() {
  const starts = [...source.querySelectorAll('.line.ai')].filter(
    line => !line.previousElementSibling?.classList.contains('ai')
  );
  arrows.forEach((button, i) => {
    button.disabled = !starts.length;
    button.onclick = () => {
      const n = cursorActive ? Number(cursor.id.slice(1)) : (i ? 0 : Infinity);
      const order = i ? starts : [...starts].reverse();
      const target = order.find(line => {
        const index = Number(line.id.slice(1));
        return i ? index > n : index < n;
      }) || order[0];
      moveCursor(target);
      location.hash = target.id;
      target.scrollIntoView({block: 'center'});
    };
  });
}
updateArrows();

// Keep the native text selection alive until the tag's click handler runs.
source.addEventListener('pointerdown', event => {
  if (event.button === 0 && event.target.closest('.mark') && !window.getSelection().isCollapsed) {
    event.preventDefault();
  }
});

function touchesCode(range, code) {
  if (!range.intersectsNode(code)) return false;
  // A drag ending at the start of the next line doesn't select its text.
  // Empty lines fully inside the selection still count.
  const part = document.createRange();
  part.selectNodeContents(code);
  if (code.contains(range.startContainer)) part.setStart(range.startContainer, range.startOffset);
  if (code.contains(range.endContainer)) part.setEnd(range.endContainer, range.endOffset);
  return !code.textContent || part.toString().length > 0;
}

source.addEventListener('click', event => {
  const line = event.target.closest('.line');
  if (!line) return;
  const button = event.target.closest('.mark:enabled');
  if (button) {
    if (!line.matches('.selected, .cursor') || !cursorActive) moveCursor(line);
    toggleReview(button);
  } else if (window.getSelection().isCollapsed) {
    moveCursor(line);
  }
});

source.addEventListener('focusin', event => {
  const line = event.target.closest('.line');
  if (line && event.target.matches(':focus-visible') && (!cursorActive || line !== cursor)) moveCursor(line);
});

document.addEventListener('keydown', event => {
  if (event.target.closest('dialog, select')) return;
  if (!cursor || event.isComposing || event.ctrlKey || event.metaKey || event.altKey ||
      aside.contains(event.target) || event.target.isContentEditable) return;
  const selection = window.getSelection();
  if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
    event.preventDefault();
    selection.removeAllRanges();
    const next = event.key === 'ArrowUp' ? cursor.previousElementSibling : cursor.nextElementSibling;
    if (next || !event.shiftKey) moveCursor(next || cursor, event.shiftKey);
    const number = cursor.querySelector('.number');
    number.focus({preventScroll: true});
    number.scrollIntoView({block: 'nearest', inline: 'nearest'});
    return;
  }
  if (event.key === 'Escape') {
    moveCursor(cursor);
    cursorActive = false;
    cursor.classList.remove('cursor');
    updateGraph();
    return;
  }
  if (event.key !== 'r' || event.repeat || event.shiftKey) return;
  if (!cursorActive && selection.isCollapsed) {
    const hovered = source.querySelector('.line:hover');
    if (!hovered && !cursor.classList.contains('cursor')) return;
    moveCursor(hovered || cursor);
  }
  if (document.activeElement.matches('.mark')) {
    cursor.querySelector('.number').focus({preventScroll: true});
  }
  toggleReview();
});

function toggleReview(button) {
  const selection = window.getSelection();
  let selected;
  if (!selection.isCollapsed) {
    const range = selection.getRangeAt(0);
    selected = [...selectedTextLines(range)].map(line => line.querySelector('.mark:enabled')).filter(Boolean);
  } else {
    selected = [...source.querySelectorAll('.selected .mark:enabled, .cursor .mark:enabled')];
  }
  // R finishes a mixed selection. An explicit click chooses the direction.
  button ??= selected.find(tag => tag.closest('.ai')) || selected[0];
  if (!button) return;
  const buttons = selected.includes(button)
    ? selected.filter(tag => tag.getAttribute('aria-pressed') === button.getAttribute('aria-pressed'))
    : [button];
  const read = button.closest('.line').classList.contains('ai');
  selection.removeAllRanges();
  for (const tag of buttons) tag.disabled = true;
  pending++;
  writes = writes.then(() => saveMarks(button, buttons, read));
}

async function saveMarks(button, buttons, read) {
  const line = tag => Number(tag.closest('.line').id.slice(1));
  const selection = buttons.length > 1 ? [line(buttons[0]), line(buttons.at(-1))] : undefined;
  notice.hidden = true;
  try {
    const response = await fetch('/review', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        file: current.title, rev: revision, line: line(button), selection, version: document.body.dataset.version,
        origin: JSON.parse(button.dataset.origin), read
      })
    });
    if (!response.ok) throw new Error();
    marks = (await response.json()).marks;
    for (const tag of buttons) {
      const row = tag.closest('.line');
      tag.setAttribute('aria-pressed', String(read));
      row.classList.toggle('read', read);
      row.classList.toggle('ai', !read);
    }
    badge.dataset.count = source.querySelectorAll('.line.ai').length;
    renderCounts();
    updateArrows();
  } catch {
    notice.textContent = 'Could not save the review. Refresh and try again.';
    notice.hidden = false;
  } finally {
    for (const tag of buttons) tag.disabled = false;
    pending--;
    if (!pending) await loadCounts();
  }
}

// Refresh on source edits or marks from another tab, preserving the reading position.
const position = sessionStorage.getItem('review.position');
if (position) {
  sessionStorage.removeItem('review.position');
  const [url, top, left, lineId] = JSON.parse(position);
  if (url === location.href) {
    if (lineId) moveCursor(document.getElementById(lineId));
    source.scrollTo(left, top);
  }
}
setInterval(async () => {
  if (document.hidden || pending || document.querySelector('dialog[open]')) return;
  const before = marks;
  try {
    const response = await fetch('/version' + location.search);
    if (!response.ok) return;
    const state = await response.json();
    if (pending || before !== marks || document.querySelector('dialog[open]')) return;
    if (state.version !== document.body.dataset.version || state.marks !== marks) {
      if (current && !state.exists) {
        location.replace('/' + viewQuery);
        return;
      }
      sessionStorage.setItem('review.position', JSON.stringify([
        location.href, source.scrollTop, source.scrollLeft, cursorActive ? cursor.id : null
      ]));
      location.reload();
    }
  } catch {
    // A stopped server leaves the last view usable.
  }
}, 1500);
