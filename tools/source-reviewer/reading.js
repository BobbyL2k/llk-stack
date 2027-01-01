// Read the exact snapshot used for planning. Only the current section's
// highlighted points are ever eligible for a guided review action.
const documents = new Map();
let readingGeneration = 0;
let diffRequest;
let diffReady = false;
let readMode = 'focus';
let firstShown, lastShown;
let currentRows = [];
let displayedDocument;
const approve = $('#approve');
const deferButton = $('#later');

function clearDocuments() {
  documents.clear();
  displayedDocument = null;
}

function sectionDocument(item) {
  const query = new URLSearchParams({rev: item.rev, file: item.file, removal: item.removal});
  const key = query.toString();
  if (!documents.has(key)) {
    if (documents.size >= 4) documents.delete(documents.keys().next().value);
    const data = request('/document?' + query).catch(error => {
      documents.delete(key);
      throw error;
    });
    documents.set(key, data);
  }
  return documents.get(key);
}

function stopReading() {
  readingGeneration++;
  diffRequest?.abort();
  current = cursor = null;
  cursorActive = false;
  reader.hidden = true;
  updateSelectionAction();
  for (const id of ['reading', 'diff', 'finish', 'loading']) document.getElementById(id).hidden = true;
  for (const button of [approve, deferButton, addButton, $('#copy-path')]) button.disabled = true;
}

function renderProvenance() {
  const shas = [...new Set(active.targets.map(point => point.sha))];
  const first = shas[0];
  const heading = $('#provenance');
  const button = action('', inspectOrigins, 'commit-link');
  button.title = 'See the commits behind this section';
  button.append(icon('commit-icon'), element('code', shortSha(first)), element('span', subjectOf(first)));
  if (shas.length > 1) button.append(element('small', '+' + (shas.length - 1) + ' more'));
  heading.replaceChildren(button);
  if (shas.length === 1 && nodeFor(first)) {
    heading.append(element('time', dateLabel(nodeFor(first).dataset.time)));
  }
  if (active.removal) {
    heading.prepend(element('b', 'Removed by'));
    if (active.newFile) heading.append(sourceLink(active.newFile, first, Math.max(1, active.after), 'After deletion'));
    else heading.append(element('span', 'File deleted'));
  }
}

async function inspectOrigins() {
  if (!active) return;
  const list = $('#origin-list');
  list.replaceChildren();
  const shas = [...new Set(active.targets.map(p => p.sha))];
  $('#origins').showModal();
  for (const sha of shas) {
    const record = element('article');
    const meta = element('div', null, 'row');
    const link = element('a', shortSha(sha));
    link.href = browseURL('git', {sha});
    link.title = 'Open commit details';
    link.append(icon('forward'));
    meta.append(link, element('span', plural(active.targets.filter(p => p.sha === sha).length, 'line')));
    const message = element('div', nodeFor(sha)?.dataset.message, 'message');
    record.append(meta, message);
    list.append(record);
    request('/commit?sha=' + sha).then(data => {
      message.textContent = data.message;
      record.append(element('small', data.author + ' · ' + dateLabel(data.committed)));
    }).catch(() => {});
  }
}

function renderInlineNotes(notes) {
  comments = notes;
  const list = $('#inline-notes');
  list.replaceChildren();
  for (const row of source.querySelectorAll('.commented')) row.classList.remove('commented');
  for (const comment of notes) {
    if (comment.resolved) continue;
    for (const [start, end] of comment.ranges) {
      for (let n = start; n <= end; n++) currentRows[n - 1]?.classList.add('commented');
    }
    if (!comment.ranges.some(([a, b]) => a <= active.last && b >= active.first)) continue;
    const entry = action('', () => openEditor(comment));
    entry.append(icon('chat'), element('b', (comment.important ? '★ ' : '') + locationLabel('L', comment.ranges).replace(':', '')),
      element('span', comment.text));
    entry.title = 'Edit comment';
    list.append(entry);
  }
  list.hidden = !list.children.length;
}

async function queueCommentSaved() {
  clearDocuments();
  renderInlineNotes((await sectionDocument(active)).comments);
  refreshNotes().catch(() => {});
}

function updateActions() {
  const count = active ? left(active) : 0;
  $('#stepper').hidden = !active;
  deferButton.hidden = approve.hidden = !active;
  if (guided) {
    addButton.disabled = !active || !ready || readMode === 'diff';
    $('#copy-path').disabled = !active;
  }
  if (!active) return;
  approve.disabled = !ready || (readMode === 'diff' && !diffReady);
  deferButton.disabled = !count || !ready;
  deferButton.querySelector('span').textContent = isSaved(active) ? 'Resume' : 'Later';
  approve.querySelector('span').textContent = count ? 'Review ' + plural(count, 'line') : 'Continue';
  approve.title = count ? 'Mark only the ' + plural(count, 'highlighted line') + ' reviewed and advance (E)'
    : 'Continue to the next pending section (E)';
  updateReadingAction();
}

// A wrapped line can be taller than the viewport. Do not turn a request
// to read the next screen into a mark on lines still below the fold.
function nextScreen() {
  if (!guided || !ready || !active || !left(active)) return null;
  const diff = readMode === 'diff';
  const viewport = diff ? $('#diff') : reader;
  const end = diff ? [...viewport.querySelectorAll('.matched')].at(-1)
    : currentRows[active.targets.findLast(p => !p.read).line - 1];
  if (!end || end.hidden || viewport.hidden) return null;
  const box = viewport.getBoundingClientRect();
  const last = end.getBoundingClientRect();
  if (readMode === 'file' && (last.bottom < box.top || last.top > box.bottom)) return 'focus';
  if (last.bottom > box.top + viewport.clientHeight + 1) return viewport;
  return null;
}

function updateReadingAction() {
  if (!guided || !active || !ready || !left(active)) return;
  const next = nextScreen();
  approve.querySelector('span').textContent = next === 'focus' ? 'Back to section' :
    next ? 'Read on' : 'Review ' + plural(left(active), 'line');
  approve.title = next ? 'Show the rest of this section without marking it (E)'
    : 'Review the highlighted lines and advance (E)';
  approve.querySelector('use').setAttribute('href', next ? '#forward' : '#tick');
}
if (guided) {
  reader.addEventListener('scroll', updateReadingAction);
  $('#diff').addEventListener('scroll', updateReadingAction);
  const readingSize = new ResizeObserver(updateReadingAction);
  for (const container of [source, reader, $('#diff')]) readingSize.observe(container);
}

approve.onclick = () => {
  if (!active || !ready || pending) return;
  const next = nextScreen();
  if (next === 'focus') return changeMode('focus');
  if (next) {
    next.scrollBy(0, Math.max(50, next.clientHeight - 42));
    updateReadingAction();
    return;
  }
  const points = active.targets.filter(p => !p.read);
  if (!points.length) return advance();
  const buttons = points.map(p => currentRows[p.line - 1]?.querySelector('.mark:enabled'));
  if (buttons.some(button => !button)) return feedback('The section changed. Refresh before reviewing.', true);
  submitMarks(buttons, true, true);
};

function renderRows(data) {
  // Moving through the same file should only repaint the old and new targets.
  if (data !== displayedDocument) {
    // Only the escaped, syntax-highlighted HTML produced by server.source enters here.
    source.innerHTML = data.html;
    currentRows = [...source.children];
    source.style.setProperty('--line-number-width', String(data.total).length + 'ch');
    for (const row of currentRows) {
      row.hidden = true;
      row.classList.add('context');
      const tag = row.querySelector('.mark');
      if (tag) tag.disabled = true;
    }
    displayedDocument = data;
  } else {
    for (const row of source.querySelectorAll('.cursor, .selected')) row.classList.remove('cursor', 'selected');
    for (const row of source.querySelectorAll('.target')) {
      row.classList.remove('target');
      row.classList.add('context');
      row.querySelector('.mark').disabled = true;
    }
  }
  for (const point of active.targets) {
    const row = currentRows[point.line - 1];
    const button = row?.querySelector('.mark');
    if (!button || point.sha !== row.dataset.sha) throw new Error('The file and queue no longer match.');
    button.disabled = false;
    showMark(button, point.read);
    row.classList.replace('context', 'target');
  }
  renderInlineNotes(data.comments);
}

async function selectSection(item) {
  if (!item || (pending && !switching)) return;
  stopReading();
  if (narrow.matches) showSidebar(null, false);
  if (aside.contains(document.activeElement)) document.activeElement.blur();
  window.getSelection().removeAllRanges();
  const generation = readingGeneration;
  active = item;
  ready = false;
  readMode = 'focus';
  revision = item.rev;
  page.version = revision;
  current = {title: item.file};
  const path = item.file.split('/');
  $('.path strong').textContent = path.pop();
  $('.path span').textContent = path.length ? path.join(' / ') + ' / ' : '';
  $('.path').title = item.file;
  const position = item.first === item.last ? 'Line ' + item.first : 'Lines ' + item.first + '–' + item.last;
  $('#section-title').textContent = item.title;
  $('#section-title').title = item.title;
  $('#range').textContent = position;
  $('#snapshot-info').textContent = (item.removal ? 'Parent ' : 'HEAD ') + shortSha(item.rev);
  $('#snapshot-info').title = item.removal ? 'The original file just before this removal' : 'Committed code, independent of local edits';
  document.title = leaf(item.file) + ' · Review queue';
  $('#reading').hidden = false;
  renderProvenance();
  renderItinerary();
  remember();
  updateActions();
  $('#loading strong').textContent = 'Loading section';
  $('#loading span').textContent = item.file;
  const loading = setTimeout(() => {
    if (generation === readingGeneration) $('#loading').hidden = false;
  }, 150);
  try {
    const data = await sectionDocument(item);
    if (generation !== readingGeneration) return;
    renderRows(data);
    $('#loading').hidden = true;
    ready = true;
    // Give a one-line change enough surrounding code to evaluate its effect.
    const span = item.last - item.first + 1;
    const context = Math.max(3, Math.ceil((17 - span) / 2));
    firstShown = Math.max(1, Math.min(item.first - context, currentRows.length - 16));
    lastShown = Math.min(currentRows.length, Math.max(item.last + context, 17));
    changeMode('focus');
    const focus = item.targets.find(p => !p.read) || item.targets[0];
    moveCursor(currentRows[focus.line - 1]);
    reader.scrollTo(0, 0);
    updateReadingAction();
    const next = batch[batch.indexOf(item) + 1];
    if (next) sectionDocument(next).catch(() => {});
  } catch (error) {
    if (generation !== readingGeneration) return;
    $('#loading strong').textContent = 'Unable to load this section';
    $('#loading span').textContent = error.message;
    $('#loading').hidden = false;
    feedback(error.message, true);
  } finally {
    clearTimeout(loading);
  }
}

function renderContext() {
  const focus = readMode === 'focus';
  for (const [index, row] of currentRows.entries()) {
    const hide = focus && (index + 1 < firstShown || index + 1 > lastShown);
    if (hide !== row.hidden) row.hidden = hide;
  }
  const above = $('#more-above');
  const below = $('#more-below');
  above.hidden = !focus || firstShown <= 1;
  below.hidden = !focus || lastShown >= currentRows.length;
  for (const [button, count, word] of [[above, firstShown - 1, 'above'], [below, currentRows.length - lastShown, 'below']]) {
    button.replaceChildren(icon('up'), 'Show ' + plural(Math.min(count, 12), 'more line') + ' ' + word);
  }
}

function expandContext(above) {
  if (readMode !== 'focus') return;
  const old = currentRows[firstShown - 1];
  const y = old.offsetTop;
  if (above) firstShown = Math.max(1, firstShown - 12);
  else lastShown = Math.min(currentRows.length, lastShown + 12);
  renderContext();
  if (above && reader.scrollTop > 0) reader.scrollTop += old.offsetTop - y;
}
$('#more-above').onclick = () => expandContext(true);
$('#more-below').onclick = () => expandContext(false);

function changeMode(mode) {
  if (!ready || !active) return;
  diffRequest?.abort();
  diffReady = false;
  readMode = mode;
  for (const button of document.querySelectorAll('#modes button')) {
    button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
  }
  if (mode !== 'diff') renderContext();
  reader.hidden = mode === 'diff';
  $('#diff').hidden = !reader.hidden;
  updateSelectionAction();
  updateActions();
  if (reader.hidden) return showDiff();
  if (mode === 'file') {
    (cursor || currentRows[active.first - 1]).scrollIntoView({block: 'center', inline: 'nearest'});
  } else {
    if (cursor?.hidden) moveCursor(currentRows[active.first - 1]);
    reader.scrollTo(0, 0);
  }
  updateReadingAction();
}
for (const button of document.querySelectorAll('#modes button')) {
  button.onclick = () => changeMode(button.dataset.mode);
}

function followDiffLine(n) {
  const row = currentRows[n - 1];
  if (!row?.classList.contains('target')) return;
  changeMode('focus');
  moveCursor(row);
  row.querySelector('.number').focus({preventScroll: true});
  row.scrollIntoView({block: 'center', inline: 'nearest'});
}

async function showDiff() {
  approve.disabled = true;
  const {signal} = diffRequest = new AbortController();
  const panel = $('#diff');
  panel.textContent = 'Loading original change…';
  panel.scrollTop = 0;
  const query = new URLSearchParams({
    file: active.file, rev: active.rev, removal: active.removal,
    lines: active.targets.map(p => p.line).join(',')
  });
  try {
    const changes = await request('/delta?' + query, {signal});
    if (signal.aborted) return;
    panel.replaceChildren();
    if (!changes.length) {
      panel.textContent = 'No matching diff in this directory. Use Focus to inspect the current lines.';
      approve.disabled = true;
      return;
    }
    panel.append(element('p', 'Select an underlined line number to jump to the code ' +
      (active.removal ? 'before deletion.' : 'at HEAD.'), 'patch-hint'));
    const linked = new Set();
    for (const change of changes) {
      const heading = element('div', null, 'diff-heading');
      heading.append(element('strong', subjectOf(change.commit)));
      const [, oldTarget, newTarget] = change.rows.find(row => row[4]);
      const before = oldTarget || change.rows[0][1];
      const after = newTarget || change.rows[0][2];
      if (change.oldFile) heading.append(sourceLink(change.oldFile, change.parent, before || 1, 'Before ' + shortSha(change.parent)));
      if (change.file) heading.append(sourceLink(change.file, change.commit, after || 1, 'After ' + shortSha(change.commit)));
      const block = element('div', null, 'patch');
      for (const [sign, oldLine, newLine, text, matched] of change.rows) {
        const row = element('div', null, sign === '+' ? 'add' : sign === '-' ? 'del' : sign === ' ' ? '' : 'omit');
        const number = oldLine || newLine;
        const location = matched && change.locations[number];
        const jump = location && action(number, () => followDiffLine(location), 'jump-line');
        if (jump) {
          linked.add(location);
          row.classList.add('matched');
          jump.title = 'Go to ' + active.file + ':' + location + ' to review or comment';
          jump.setAttribute('aria-label', jump.title);
        }
        row.append(jump && oldLine ? jump : element('span', oldLine),
          jump && newLine ? jump : element('span', newLine),
          element('b', sign === '@' ? '' : sign), element('code', text));
        block.append(row);
      }
      panel.append(heading, block);
    }
    diffReady = active.targets.every(point => linked.has(point.line));
    approve.disabled = !diffReady;
    updateReadingAction();
    if (!diffReady) panel.prepend(element('p', 'Some origins are unavailable. Review the full section in Focus.'));
  } catch {
    if (!signal.aborted) {
      panel.textContent = 'Could not load this diff. Switch to Focus to inspect the source.';
      approve.disabled = true;
    }
  }
}
