// Shared controls for guided review and free browsing.
const workspace = 'source-reviewer.' + page.workspace;
const head = page.head;
const fmt = n => n.toLocaleString();
const plural = (n, word) => fmt(n) + ' ' + word + (n === 1 ? '' : 's');
const shortSha = sha => sha.slice(0, 8);
const leaf = path => path.split('/').at(-1);
const nodeFor = sha => document.getElementById('commit-' + sha);
const commitSubject = (sha, fallback) => (nodeFor(sha)?.dataset.message || fallback)?.replace(/^\[AI\]\s*/, '');
const subjectOf = sha => commitSubject(sha) || shortSha(sha);
const dateLabel = time => new Date(time).toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: 'numeric'});

function element(tag, text, cls) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

function icon(id) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#' + id);
  svg.setAttribute('aria-hidden', 'true');
  svg.append(use);
  return svg;
}

function action(label, handler, cls) {
  const button = element('button', label, cls);
  button.type = 'button';
  button.onclick = handler;
  return button;
}

function sourceLink(file, rev, line, label) {
  const link = element('a', label || file);
  const query = new URLSearchParams({file});
  if (rev) query.set('rev', rev);
  link.href = '?' + query + (line ? '#L' + line : '');
  link.target = '_blank';
  link.rel = 'noopener';
  link.title = 'Open ' + file + ' in a new tab';
  link.append(icon('open'));
  return link;
}

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || 'Could not load review data. Refresh and try again.');
  }
  return response.json();
}

function setNoteCount(count) {
  $('#pending-notes').hidden = !count;
  $('#pending-notes').textContent = count;
  $('#pending-notes').title = plural(count, 'pending comment');
}

let feedbackTimer;
function feedback(text, problem = false) {
  clearTimeout(feedbackTimer);
  const bar = $('#feedback');
  bar.replaceChildren(text);
  bar.hidden = false;
  bar.classList.toggle('problem', problem);
  if (problem) {
    bar.append(action('Refresh', () => location.reload()), action('Dismiss', () => { bar.hidden = true; }));
  } else {
    feedbackTimer = setTimeout(() => { bar.hidden = true; }, 2200);
  }
}

$('#copy-path').onclick = async () => {
  if (!current) return;
  try {
    await navigator.clipboard.writeText(repositoryPrefix + current.title);
    feedback('Path copied');
  } catch {
    feedback('Clipboard unavailable. ' + current.title, true);
  }
};

function valueRanges(numbers) {
  const result = [];
  for (const n of numbers) {
    if (result.length && result.at(-1)[1] + 1 === n) result.at(-1)[1] = n;
    else result.push([n, n]);
  }
  return result;
}

let activity;
function updateActivity(data) {
  activity = data;
  const undo = $('#undo');
  undo.disabled = !data.undo;
  undo.title = data.undo ? 'Undo ' + plural(data.undo.size, 'line') + ' in ' + data.undo.file + ' (U)'
    : 'No review to undo';
  const days = Object.entries(data.days);
  const max = Math.max(...Object.values(data.days), 1);
  const spark = $('#spark');
  spark.replaceChildren();
  for (const [date, count] of days) {
    const bar = element('i');
    bar.style.setProperty('--height', (4 + 18 * count / max) + 'px');
    bar.title = date + ' · ' + plural(count, 'line');
    bar.classList.toggle('empty', !count);
    spark.append(bar);
  }
  $('#today').textContent = plural(days.at(-1)[1], 'line') + ' today';
}

function acceptVersion(data) {
  // If another tab saved just before us, let the poller pick up its changes.
  marks = data.previous === marks ? data.marks : null;
}

async function sendReview(url, payload) {
  const data = await request(url, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
  });
  acceptVersion(data);
  updateActivity(data.activity);
  if (guided) {
    for (const info of catalogs.values()) {
      info.activity = activity;
      info.marks = marks;
    }
  }
  return data.action;
}

function showMark(tag, read) {
  const row = tag.closest('.line');
  row.classList.toggle('ai', !read);
  row.classList.toggle('read', read);
  tag.setAttribute('aria-pressed', String(read));
}

function submitMarks(buttons, read, advance = false) {
  if (!buttons.length || !current) return;
  const numbers = buttons.map(tag => Number(tag.closest('.line').id.slice(1)));
  const body = {file: current.title, version: page.version, rev: revision, ranges: valueRanges(numbers), read};
  if (guided) {
    body.head = head;
    body.removal = active.removal;
  }
  for (const tag of buttons) tag.disabled = true;
  pending++;
  writes = writes.then(async () => {
    let saved = false;
    try {
      await sendReview('/decision', body);
      saved = true;
      for (const tag of buttons) showMark(tag, read);
    } catch (error) {
      feedback(error.message, true);
    } finally {
      for (const tag of buttons) tag.disabled = false;
      pending--;
      updateSelectionAction();
    }
    if (!saved) return;
    if (guided) {
      finishDecision(numbers, read, advance);
    } else {
      badge.dataset.count = source.querySelectorAll('.line.ai').length;
      renderCounts();
      updateArrows();
      if (!pending) await loadCounts();
    }
  });
}

$('#undo').onclick = async () => {
  if (!activity?.undo || pending) return;
  pending++;
  try {
    const item = await sendReview('/undo', {id: activity.undo.id});
    if (guided) {
      await reloadAfterUndo(item);
    } else {
      saveReaderPosition();
      location.reload();
    }
    feedback('Undid ' + plural(item.size, 'line') + ' in ' + leaf(item.file));
  } catch (error) {
    feedback(error.message, true);
  } finally {
    pending--;
  }
};

function renderCommitList() {
  const list = $('#commit-list');
  list.replaceChildren();
  const totals = new Map();
  for (const file of byCommit.values()) {
    for (const [sha, [left, total]] of Object.entries(file)) {
      const [n, all] = totals.get(sha) || [0, 0];
      totals.set(sha, [n + left, all + total]);
    }
  }
  for (const node of [...graph.querySelectorAll('circle')].reverse()) {
    const sha = node.id.slice(7);
    const row = action('', () => inspectCommit(node), 'commit-row');
    const meta = element('span');
    const [left, total] = totals.get(sha) || [0, 0];
    if (node.classList.contains('ai-commit')) meta.append(element('b', 'AI'));
    meta.append(element('code', shortSha(sha)), element('time', dateLabel(node.dataset.time)));
    row.append(meta, element('strong', subjectOf(sha)));
    if (total) row.append(element('small', fmt(left) + ' of ' + plural(total, 'line') + ' unreviewed'));
    list.append(row);
  }
}
$('#all-commits').hidden = $('#commit-detail').hidden;
$('#all-commits').onclick = () => {
  $('#commit-list').hidden = false;
  $('#commit-detail').hidden = true;
  $('#all-commits').hidden = true;
  gitView.scrollTop = 0;
};
$('#queue-commit').onclick = () => {
  location.href = '/?' + new URLSearchParams({commit: selectedCommit.id.slice(7)});
};

if (!guided) {
  $('#snapshot-info').textContent = revision ? 'Snapshot ' + shortSha(revision) : 'Working tree';
  $('#copy-path').disabled = $('#review-file').disabled = !current;
  request('/activity').then(updateActivity).catch(() => {});
}
for (const button of document.querySelectorAll('[data-close]')) {
  button.onclick = () => button.closest('dialog').close();
}
for (const field of document.querySelectorAll('dialog input[type=search]')) {
  field.onkeydown = event => {
    if (event.key === 'Escape' && !event.isComposing) {
      event.preventDefault();
      field.closest('dialog').close();
    }
  };
}


const finder = $('#references');
const findInput = $('#find-form input');
let finding;
$('#references-button').onclick = () => {
  const selection = window.getSelection().toString().trim();
  const text = selection && !selection.includes('\n') && selection.length <= 200 ? selection
    : (guided ? active?.symbol : '') || '';
  findInput.value = text;
  $('#result-count').textContent = 'Search tracked text at ' + shortSha(revision || head) + '. Tests appear first.';
  $('#search-results').replaceChildren();
  finder.showModal();
  findInput.focus();
  findInput.select();
  if (text) $('#find-form').requestSubmit();
};
finder.onclose = () => finding?.abort();

function matchingExcerpt(start, lines, target, text) {
  const excerpt = element('div', null, 'excerpt');
  lines.forEach((line, index) => {
    const n = start + index;
    const row = element('div');
    const code = element('code');
    if (n === target) {
      row.className = 'hit';
      const parts = line.split(text);
      code.append(parts.shift());
      for (const part of parts) code.append(element('mark', text), part);
    } else code.textContent = line;
    row.append(element('span', n), code);
    excerpt.append(row);
  });
  return excerpt;
}

$('#find-form').onsubmit = async event => {
  event.preventDefault();
  finding?.abort();
  const {signal} = finding = new AbortController();
  const text = findInput.value.trim();
  const results = $('#search-results');
  const label = $('#result-count');
  results.replaceChildren();
  if (!text) {
    label.textContent = 'Enter a name or snippet to find its uses.';
    return;
  }
  label.textContent = 'Searching…';
  const rev = revision || head;
  try {
    const query = new URLSearchParams({q: text, rev, file: current?.title || ''});
    const data = await request('/references?' + query, {signal});
    if (signal.aborted) return;
    label.textContent = (data.files > 40 ? 'First 40 of ' : '') + plural(data.files, 'file') +
      ' at ' + shortSha(rev) + ' · Case sensitive, up to 8 matches per file';
    for (const file of data.matches) {
      const group = element('details');
      const heading = element('summary');
      heading.append(element('b', file.kind), element('span', file.file), element('small', fmt(file.total)));
      const link = !guided && fileLinks.get(file.file);
      if (link) heading.append(queueToggle(file.file));
      group.append(heading);
      group.open = !results.children.length;
      for (const [line, start, lines] of file.hits) {
        const hit = element('article');
        hit.append(sourceLink(file.file, rev, line, 'Line ' + line));
        if (link && pinnedComment) {
          const here = element('a', 'Open working file');
          here.href = link.href + '#L' + line;
          here.title = 'Keep the comment pinned. Local edits may shift this line from HEAD.';
          here.onclick = () => finder.close();
          hit.append(here);
        }
        hit.append(matchingExcerpt(start, lines, line, text));
        group.append(hit);
      }
      results.append(group);
    }
  } catch {
    if (!signal.aborted) label.textContent = 'Search failed. Try a shorter phrase or refresh the page.';
  }
};

const keys = {
  'Files and guides': [
    ['A', 'Queue or remove this file'], ['Shift Enter', 'Queue first file search result'],
    ['[ / ]', 'Previous / next file or guide link'], ['Shift Enter', 'Finish file without changing marks'],
    ['G', 'Select the current guide passage'],
  ],
  'Review queue': [
    ['P', 'Plan a batch'], ['J / K', 'Next / previous section'], ['E', 'Read on or review & advance'],
    ['S', 'Leave for later'], ['F', 'Toggle full file'], ['D', 'Toggle original diff'],
  ],
  'Reading': [
    ['↑ / ↓', 'Move line cursor'], ['Shift ↑ / ↓', 'Extend selection'], ['Ctrl A', 'Select visible source'],
    ['R', 'Toggle selected lines'], ['U', 'Undo last review'], ['T', 'Find tests and references'],
    ['C', 'Add or edit comment'], ['Ctrl Enter', 'Save comment'], ['Esc', 'Clear lines, then deselect comment'],
    ['L', 'Link selection to pinned comment'], ['Shift L', 'Unlink selected lines'],
  ],
  'Workspace': [
    ['Q', 'Return to queue'], ['Ctrl Shift E', 'Files'], ['Ctrl Shift G', 'Commits'],
    ['Ctrl Shift Y', 'Comments'], ['Ctrl Shift M', 'History graph'], ['B', 'Toggle sidebar'],
    ['Z', 'Maximize reader'], ['W', 'Line wrapping'], ['H', 'Commit hashes'], ['?', 'Shortcuts'],
  ]
};
for (const [group, commands] of Object.entries(keys)) {
  const list = element('div');
  list.append(element('h3', group));
  for (const [key, command] of commands) {
    const row = element('div', null, 'row');
    row.append(element('span', command), element('kbd', key));
    list.append(row);
  }
  $('#key-list').append(list);
}
$('#help').onclick = () => $('#shortcuts').showModal();

document.addEventListener('keydown', event => {
  if (event.defaultPrevented || event.isComposing || event.metaKey || event.altKey || event.ctrlKey ||
      event.target.closest('dialog, input, select, textarea, [contenteditable]') || event.target.isContentEditable) return;
  // The reader consumes the first Escape when it has selected lines.
  if (event.key === 'Escape' && !linkBar.hidden && !event.repeat && !(narrow.matches && aside.contains(event.target))) {
    event.preventDefault();
    unpinComment();
    return;
  }
  if (event.shiftKey && event.key === 'Enter' && !$('#finish-file').hidden && !aside.contains(event.target)) {
    event.preventDefault();
    if (!event.repeat) $('#finish-file').click();
    return;
  }
  if (event.shiftKey && event.key.toLowerCase() === 'l' && !linkBar.hidden) {
    event.preventDefault();
    if (!event.repeat) $('#unlink-lines').click();
    return;
  }
  if (event.shiftKey && event.key !== '?') return;
  const key = event.key.toLowerCase();
  const commands = {
    '?': '#help', w: '#wrap', h: '#hashes', t: '#references-button',
    u: '#undo', b: '#toggle-panel', q: '#show-queue', z: '#maximize'
  };
  if (guided) {
    Object.assign(commands, {p: '#plan', j: '#next', k: '#previous', e: '#approve', s: '#later'});
    if ((key === 'f' || key === 'd') && active && !pending) {
      event.preventDefault();
      const mode = key === 'f' ? 'file' : 'diff';
      if (!event.repeat) changeMode(readMode === mode ? 'focus' : mode);
      return;
    }
  } else {
    Object.assign(commands, {j: '.arrows button:last-child', k: '.arrows button:first-child'});
    if (!$('#review-file').hidden) commands.a = '#review-file';
    if (!$('#file-stepper').hidden) Object.assign(commands, {'[': '#previous-file', ']': '#next-file'});
    if (inGuide && !$('#guide footer').hidden) {
      Object.assign(commands, {'[': '#previous-link', ']': '#next-link', g: '#guide-location'});
    }
    if (!linkBar.hidden) commands.l = '#add-link';
  }
  if (!Object.hasOwn(commands, key)) return;
  event.preventDefault();
  if (!event.repeat || ['j', 'k'].includes(key)) $(commands[key]).click();
});

const commentsReady = guided ? Promise.resolve() : loadCounts(true);
