const $ = selector => document.querySelector(selector);
const page = document.body.dataset;
const guided = page.panel === 'review';
// Event handlers in the reader can run before the last deferred script
// arrives. Keep the initial "no section" state available from first paint.
let active = null;
let ready = false;
const params = new URLSearchParams(location.search);
const nav = document.querySelector('nav');
const input = document.querySelector('input[type=search]');
const only = document.querySelector('#only');
const unitButtons = document.querySelectorAll('.units button');
let counts = null;
let byCommit = new Map();
let commitPercentage = localStorage.getItem('review.commitPercentage') === 'true';
const folders = [...nav.querySelectorAll('details')];
const links = [...nav.querySelectorAll('a')];
let current = nav.querySelector('[aria-current]');
const badge = document.querySelector('.count');
let revision = page.revision;
const viewQuery = revision ? '?rev=' + revision : '';
// A snapshot switch keeps the current file when available. Canonicalize
// the fallback chosen by the server so links and refreshes keep that file.
if (new URLSearchParams(location.search).has('prefer')) {
  const actual = new URL(location.href);
  actual.searchParams.delete('prefer');
  if (current) actual.searchParams.set('file', current.title);
  history.replaceState(null, '', actual);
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
  document.dispatchEvent(new Event('reviewcounts'));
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
    renderCommitList();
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
showHashes(localStorage.getItem('review.hashes') === 'true');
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
const queueView = $('#queue');
const sessionView = $('#session');
const guideView = $('#guide');
const inGuide = page.panel === 'guide';
const queueButton = $('#show-queue');
const initialView = guided ? queueView : document.getElementById(page.panel);
const panelPref = guided ? 'review.queueOpen' : 'review.files';
let savedView = !params.has('view') && localStorage.getItem(panelPref) === 'false' ? null : initialView;
let lastView = initialView;
const maximize = $('#maximize');

function maximizeReader(expand) {
  document.body.classList.toggle('maximized', expand);
  maximize.setAttribute('aria-pressed', String(expand));
  maximize.title = expand ? 'Restore navigation (Z)' : 'Maximize reader (Z)';
  maximize.querySelector('path').setAttribute('d', expand
    ? 'M10 4v6H4M10 10 3 3M20 14h-6v6M14 14l7 7'
    : 'M14 4h6v6M20 4l-7 7M4 14v6h6M4 20l7-7');
}

maximize.onclick = () => {
  const expand = maximize.getAttribute('aria-pressed') !== 'true';
  maximizeReader(expand);
  if (expand) showSidebar(null, false);
  else restoreSidebar();
};

function showSidebar(view, remember = true) {
  if (view && document.body.classList.contains('maximized')) maximizeReader(false);
  if (view) lastView = view;
  aside.hidden = !view;
  queueView.hidden = view !== queueView;
  sessionView.hidden = view !== sessionView;
  guideView.hidden = view !== guideView;
  queueButton.setAttribute('aria-expanded', String(view === queueView || view === sessionView || view === guideView));
  commentView.hidden = view !== commentView;
  commentButton.setAttribute('aria-expanded', String(view === commentView));
  files.hidden = view !== files;
  gitView.hidden = view !== gitView;
  browse.setAttribute('aria-expanded', String(view === files));
  gitButton.setAttribute('aria-expanded', String(view === gitView));
  if (view) updateDivider();
  if (view === guideView) guideView.dispatchEvent(new Event('guideshow'));
  if (remember && !narrow.matches) {
    savedView = view;
    localStorage.setItem(panelPref, !!view);
  }
  if (view === gitView && !$('#commit-detail').hidden) loadCommit();
  else selectedCommit?.removeAttribute('aria-current');
}

function restoreSidebar() {
  if (document.body.classList.contains('maximized')) return;
  showSidebar(narrow.matches ? null : savedView, false);
}
function browseURL(panel, options = {}) {
  const query = new URLSearchParams({view: panel, ...options});
  if (current) query.set('prefer', current.title);
  return '/?' + query;
}
for (const [button, view] of [[browse, files], [gitButton, gitView], [commentButton, commentView]]) {
  button.onclick = () => {
    if (guided) location.href = browseURL(view.id);
    else showSidebar(view.hidden ? view : null);
  };
}
$('#toggle-panel').onclick = () => showSidebar(aside.hidden ? lastView : null);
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
  if (event.target.closest('dialog') || event.defaultPrevented) return;
  if (event.ctrlKey && event.shiftKey && !event.altKey && !event.metaKey && !event.isComposing &&
      ['e', 'g', 'm', 'y'].includes(event.key.toLowerCase())) {
    event.preventDefault();
    if (event.repeat) return;
    if (event.key.toLowerCase() === 'e') browse.click();
    else if (event.key.toLowerCase() === 'g') gitButton.click();
    else if (event.key.toLowerCase() === 'y') {
      commentButton.click();
      if (!commentView.hidden) {
        const first = commentView.querySelector(scope.value === 'missing' ? '.compare-comment' : '.edit-comment');
        (first || commentButton).focus();
      }
    } else historyPanel.open = !historyPanel.open;
  } else if (event.target.closest('select')) {
    return;
  } else if (event.key === '/' && event.target !== input && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    if (guided) return $('#plan').click();
    showSidebar(files, false);
    input.focus();
  } else if (event.key === 'Escape') {
    if (narrow.matches || event.target === input) restoreSidebar();
    input.blur();
  } else if (event.key === 'Enter' && event.target === input) {
    const match = nav.querySelector('a:not([hidden])');
    if (event.shiftKey && match) {
      queueFiles([match.title]);
      input.select();
    } else match?.click();
  }
});

const source = document.querySelector('.source');
const reader = $('#reader');
source.style.setProperty('--line-number-width', badge.dataset.total.length + 'ch');
const notice = document.querySelector('#notice');
const arrows = [...document.querySelectorAll('.arrows button')];
let pending = 0;
let writes = Promise.resolve();
let marks = document.body.dataset.marks;
let workingVersion = page.version;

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
let selectedCommit = document.getElementById('commit-' + params.get('sha')) ||
  document.getElementById(sessionStorage.getItem('review.commit')) || snapshotNode || newest;
let commitRequest;

const changes = gitView.querySelector('#changes');
const fileLinks = new Map(links.map(link => [link.title, link]));
const changeLabels = {A: 'Added', M: 'Modified', D: 'Deleted', R: 'Renamed', C: 'Copied', T: 'Type changed'};

restoreSidebar();
if (narrow.matches && !guided && params.has('view') && !params.has('queue') && !(inGuide && params.has('step'))) {
  showSidebar(initialView, false);
}
if (params.has('sha') && !guided) inspectCommit(selectedCommit);

function queueToggle(path) {
  const button = document.createElement('button');
  button.className = 'queue-toggle';
  button.type = 'button';
  button.dataset.file = path;
  button.onpointerdown = event => event.preventDefault();
  button.onclick = event => {
    event.preventDefault();
    toggleQueuedFile(path);
  };
  // Initial commit details can arrive before the last deferred script.
  if (typeof updateToggle === 'function') updateToggle(button);
  return button;
}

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
    if (link) row.append(queueToggle(file.path));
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
  $('#queue-commit').hidden = !node.classList.contains('ai-commit');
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
  if (guided) {
    location.href = browseURL('git', {sha: node.id.slice(7)});
    return;
  }
  $('#commit-list').hidden = true;
  $('#commit-detail').hidden = false;
  $('#all-commits').hidden = false;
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
    if (!line.hidden && touchesCode(range, line.querySelector('code'))) yield line;
    line = line.nextElementSibling;
  }
}

function setGraphFocus(node) {
  graphFocus.tabIndex = -1;
  graphFocus = node;
  node.tabIndex = 0;
}

function updateGraph() {
  updateSelectionAction();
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

historyPanel.open = localStorage.getItem('review.history') === 'true';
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
function moveCursor(line, extend = false, start = null) {
  if (!line) return;
  if (extend && cursor) {
    if (!line.classList.contains('selected')) cursor.classList.add('selected');
  } else {
    for (const row of source.querySelectorAll('.selected')) row.classList.remove('selected');
    const forward = start && start.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING;
    for (let row = start; row && row !== line; row = forward ? row.nextElementSibling : row.previousElementSibling) {
      row.classList.add('selected');
    }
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
  const match = /^#L(\d+)(?:-L(\d+))?$/.exec(location.hash);
  const first = match && document.getElementById('L' + match[1]);
  if (!first) {
    moveCursor(source.querySelector('.line'));
    cursorActive = false;
    return;
  }
  const last = Number(match[2]) > Number(match[1]) && document.getElementById('L' + match[2]);
  window.getSelection().removeAllRanges();
  moveCursor(last || first, false, first);
  cursor.querySelector('.number').focus({preventScroll: true});
  first.scrollIntoView({block: 'center'});
}
if (!guided) {
  followLink();
  window.addEventListener('hashchange', followLink);
}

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
  if (guided && event.target.closest('.number')) event.preventDefault();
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
  if (!cursor || reader.hidden || event.isComposing || event.ctrlKey || event.metaKey || event.altKey ||
      aside.contains(event.target) || event.target.isContentEditable) return;
  const selection = window.getSelection();
  if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
    event.preventDefault();
    selection.removeAllRanges();
    const next = event.key === 'ArrowUp' ? cursor.previousElementSibling : cursor.nextElementSibling;
    if (next?.hidden && guided) expandContext(event.key === 'ArrowUp');
    if (next || !event.shiftKey) moveCursor(next || cursor, event.shiftKey);
    const number = cursor.querySelector('.number');
    number.focus({preventScroll: true});
    number.scrollIntoView({block: 'nearest', inline: 'nearest'});
    return;
  }
  if (event.key === 'Escape') {
    if (cursorActive || !selection.isCollapsed) event.preventDefault();
    selection.removeAllRanges();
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

function selectedMarks() {
  const selection = window.getSelection();
  if (!selection.isCollapsed) {
    const range = selection.getRangeAt(0);
    if (!range.intersectsNode(source)) return [];
    return [...selectedTextLines(range)].map(line => line.querySelector('.mark:enabled')).filter(Boolean);
  }
  return [...source.querySelectorAll('.selected .mark:enabled, .cursor .mark:enabled')];
}

function updateSelectionAction() {
  if (!$('#link-bar').hidden) updateLinkTarget();
  const button = $('#review-selection');
  const selecting = !reader.hidden && (!window.getSelection().isCollapsed || source.querySelector('.selected'));
  const selected = selecting ? selectedMarks() : [];
  button.hidden = !selected.length;
  if (button.hidden) return;
  const unread = selected.filter(tag => tag.getAttribute('aria-pressed') === 'false').length;
  button.querySelector('span').textContent = (unread ? 'Review ' : 'Reopen ') + (unread || selected.length) + ' selected';
  button.title = 'Toggle just these lines and stay here (R). Press Esc to clear the selection.';
}
$('#review-selection').onpointerdown = event => event.preventDefault();
$('#review-selection').onclick = () => toggleReview();

function toggleReview(button) {
  const selected = selectedMarks();
  // R finishes a mixed selection. An explicit click chooses the direction.
  button ??= selected.find(tag => tag.closest('.ai')) || selected[0];
  if (!button) return;
  const buttons = selected.includes(button)
    ? selected.filter(tag => tag.getAttribute('aria-pressed') === button.getAttribute('aria-pressed'))
    : [button];
  const read = button.closest('.line').classList.contains('ai');
  window.getSelection().removeAllRanges();
  submitMarks(buttons, read);
}

// Refresh on source edits or marks from another tab, preserving the reading position.
function saveReaderPosition() {
  const saved = {url: location.href, top: reader.scrollTop, left: reader.scrollLeft, line: cursorActive ? cursor.id : null};
  if (inGuide && tour?.id) {
    const selected = source.querySelectorAll('.selected, .cursor');
    const anchor = cursor === selected[0] ? selected[selected.length - 1] : selected[0];
    saved.guide = {edition: tour.edition, revision, anchor: anchor?.id, accepted: !!(tour.candidate && tour.focus)};
  }
  sessionStorage.setItem('review.position', JSON.stringify(saved));
}
const position = JSON.parse(sessionStorage.getItem('review.position'));
sessionStorage.removeItem('review.position');
if (position?.url === location.href && !position.guide) {
  if (position.line) moveCursor(document.getElementById(position.line));
  reader.scrollTo(position.left, position.top);
}
setInterval(async () => {
  if (document.hidden || pending || document.querySelector('dialog[open]')) return;
  const before = marks;
  try {
    const query = inGuide ? '' : location.search;
    const response = await fetch('/version' + query);
    if (!response.ok) return;
    const state = await response.json();
    if (pending || before !== marks || document.querySelector('dialog[open]')) return;
    if (guided) {
      if (state.head !== page.head || (state.branch || 'Detached HEAD') !== $('.branch').textContent) {
        if (ready) remember();
        location.reload();
      } else if (state.marks !== marks) {
        await Promise.all([refreshGuideList(), refreshDesk()]);
      } else if (state.version !== workingVersion) {
        await refreshNotes();
        workingVersion = state.version;
      }
      return;
    }
    const changed = inGuide && revision ? state.head !== page.head : state.version !== page.version;
    if (changed || state.marks !== marks) {
      if (current && !state.exists && !inGuide) {
        location.replace(viewQuery ? '/' + viewQuery : '/?view=files');
        return;
      }
      saveReaderPosition();
      location.reload();
    }
  } catch {
    // A stopped server leaves the last view usable.
  }
}, 1500);
