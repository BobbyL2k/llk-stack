// The server assigns stable section IDs from Git origins. A browser plan stores
// only those IDs and offsets into the section, never source text or read marks.
const defaults = {kind: 'All', order: 'changed', path: '', exact: false, commit: '', since: '', limit: 100};
const catalogs = new Map();
const fetching = new Map();
const planner = $('#planner');
const filters = $('#filters');
const itinerary = $('#itinerary');
const planKey = branchKey + '.plan.';
const positionKey = branchKey + '.position';
let lane = params.has('commit') || params.has('path') ? 'live' :
  localStorage.getItem(branchKey + '.lane') === 'removed' ? 'removed' : 'live';
let catalog;
let batch = [];
let filter = {...defaults};
let later = new Map();
let previousPlan;
let planningKind = 'All';
let planningExact = false;
let switching = false;
let reviewingLater = false;

function readSetting(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function normalize(entry, targetLane) {
  const points = [];
  for (const [start, end, sha, read] of entry.runs) {
    for (let line = start; line <= end; line++) {
      points.push({line, sha, read, index: points.length});
    }
  }
  return {
    ...entry, points, rev: entry.rev || head,
    removal: targetLane === 'removed' ? points[0].sha : ''
  };
}

function left(item) {
  return item.targets.filter(point => !point.read).length;
}

function slot(item, targets) {
  return {...item, targets, first: targets[0].line, last: targets.at(-1).line};
}

function pendingLines(items) {
  return items.reduce((sum, item) => sum + left(item), 0);
}

// A filtered batch can contain just one commit's lines from a mixed section.
// Deferring that subset must leave the rest available in the normal queue.
function isSaved(item) {
  const saved = later.get(item.id);
  return saved && left(item) > 0 && item.targets.every(p => p.read || saved.has(p.index));
}

function defer(item, save) {
  const saved = later.get(item.id) || new Set();
  for (const point of item.targets) {
    if (save && !point.read) saved.add(point.index);
    else saved.delete(point.index);
  }
  if (saved.size) later.set(item.id, saved);
  else later.delete(item.id);
}

function inventory(data) {
  const items = data.items.map(entry => normalize(entry, data.lane));
  const all = items.flatMap(item => item.points);
  return {
    ...data, items, all, byId: new Map(items.map(item => [item.id, item])),
    get unread() { return this.all.reduce((n, p) => n + Number(!p.read), 0); }
  };
}

function renderLane(key) {
  const button = document.querySelector('#lanes [data-lane="' + key + '"]');
  button.setAttribute('aria-pressed', String(key === lane));
  if (catalogs.has(key)) button.querySelector('small').textContent = fmt(catalogs.get(key).unread);
}

async function loadCatalog(key) {
  if (catalogs.has(key)) return catalogs.get(key);
  if (!fetching.has(key)) {
    const work = request('/queue?lane=' + key).then(data => {
      if (data.warning) throw new Error(data.warning);
      if (data.head !== head) throw new Error('The branch moved. Refresh to review the latest commit.');
      const result = inventory(data);
      if (fetching.get(key) === work) {
        catalogs.set(key, result);
        renderLane(key);
        if (arrivalsPanel.open) previewCheckpoint();
        if ($('#stats').open) showActivity();
      }
      return result;
    }).finally(() => {
      if (fetching.get(key) === work) fetching.delete(key);
    });
    fetching.set(key, work);
  }
  return fetching.get(key);
}

// Group files first to minimize context switching. Within a file, read in
// source order even if a newer commit has split an older function in two.
function matching(criteria, deferredOnly = false) {
  const groups = new Map();
  const path = criteria.path.trim().toLowerCase();
  const commits = criteria.since ? commitsSince(criteria.since) : criteria.commit ? new Set([criteria.commit]) : null;
  for (const item of catalog.items) {
    if (criteria.kind !== 'All' && item.kind !== criteria.kind) continue;
    if (criteria.exact ? item.file !== criteria.path : !item.file.toLowerCase().includes(path)) continue;
    const saved = later.get(item.id);
    const targets = item.points.filter(point => !point.read && (!commits || commits.has(point.sha)) &&
      !!saved?.has(point.index) === deferredOnly);
    if (!targets.length) continue;
    const key = item.removal + '/' + item.file;
    if (!groups.has(key)) groups.set(key, {
      name: item.file, kind: item.kind, entries: [], commits: new Set(), lines: 0,
      oldest: Infinity, newest: -Infinity
    });
    const group = groups.get(key);
    group.entries.push(slot(item, targets));
    group.lines += targets.length;
    for (const p of targets) {
      if (group.commits.has(p.sha)) continue;
      group.commits.add(p.sha);
      const date = Date.parse(nodeFor(p.sha)?.dataset.time) || 0;
      group.oldest = Math.min(group.oldest, date);
      group.newest = Math.max(group.newest, date);
    }
  }
  const rank = {Source: 0, Config: 1, Tests: 2, Docs: 3};
  const compare = {
    changed: (a, b) => rank[a.kind] - rank[b.kind] || b.commits.size - a.commits.size || b.lines - a.lines,
    newest: (a, b) => b.newest - a.newest,
    oldest: (a, b) => a.oldest - b.oldest,
    short: (a, b) => a.lines - b.lines,
    path: () => 0
  }[criteria.order] || (() => 0);
  return [...groups.values()].sort((a, b) => compare(a, b) || a.name.localeCompare(b.name));
}

function nextBatch(groups, limit) {
  const selected = [];
  let size = 0;
  for (const group of groups) {
    for (const part of group.entries) {
      selected.push(part);
      size += part.targets.length;
      if (limit && size >= limit) return selected;
    }
  }
  return selected;
}

function currentPlan(current = active) {
  return {
    head, filter, current: current?.id || null, reviewingLater,
    entries: batch.map(item => [item.id, item.targets.map(p => p.index)])
  };
}

function remember() {
  if (!catalog) return;
  try {
    localStorage.setItem(planKey + lane, JSON.stringify(currentPlan()));
    const saved = Array.from(later, ([id, indexes]) => [id, [...indexes]]);
    localStorage.setItem(planKey + lane + '.later', JSON.stringify(saved));
    localStorage.setItem(branchKey + '.lane', lane);
  } catch {
    feedback('Browser storage is full. Marks are saved, but this batch may not resume.', true);
  }
}

// An automatic refresh can move the whole section. Restore a cursor by
// origin offset only if the same target group survives. Never reselect
// intervening context that may have changed since the last page.
window.addEventListener('pagehide', () => {
  if (!guided || !ready || !active) return;
  const line = cursorActive ? Number(cursor.id.slice(1)) : null;
  const point = active.targets.find(p => p.line === line);
  const position = {id: active.id, index: point?.index, mode: readMode};
  sessionStorage.setItem(positionKey, JSON.stringify(position));
});

function restorePosition() {
  const saved = sessionStorage.getItem(positionKey);
  sessionStorage.removeItem(positionKey);
  if (!saved || !ready || !active) return;
  const position = JSON.parse(saved);
  if (active.id !== position.id) return;
  const point = active.targets.find(p => p.index === position.index);
  if (point) moveCursor(currentRows[point.line - 1]);
  if (position.mode === 'file' || position.mode === 'diff') changeMode(position.mode);
  else if (point) cursor.scrollIntoView({block: 'nearest'});
}

function restoreEntries(plan, excludeSaved = false) {
  const restored = [];
  for (const [id, indexes] of plan?.entries || []) {
    const item = catalog.byId.get(id);
    if (!item) continue;
    const saved = excludeSaved && later.get(id);
    const targets = indexes.filter(i => !saved || !saved.has(i)).map(i => item.points[i]).filter(Boolean);
    if (targets.length) restored.push(slot(item, targets));
  }
  return restored;
}

function restorePlan(plan, excludeSaved = false) {
  filter = {...defaults, ...plan?.filter};
  reviewingLater = !!plan?.reviewingLater;
  const restored = restoreEntries(plan, excludeSaved);
  if (plan && head !== plan.head) {
    const replaced = plan.entries.length - restored.length;
    feedback('Updated to ' + shortSha(head) + (replaced ? ' · ' + plural(replaced, 'section') + ' changed' : ''));
  }
  if (!restored.length) {
    reviewingLater = false;
    batch = nextBatch(matching(filter), filter.limit);
  } else {
    batch = restored;
  }
  return batch.find(item => item.id === plan?.current) || batch.find(isPending);
}

// Keep a single unfinished batch available while investigating a different
// file or commit. A detour never creates a second copy of any review mark.
function parkBatch(current = active) {
  if (!batch.some(isPending)) return;
  previousPlan = currentPlan(current);
  try {
    localStorage.setItem(planKey + lane + '.previous', JSON.stringify(previousPlan));
  } catch {
    feedback('Browser storage is full. The previous batch is available in this tab only.', true);
  }
}

$('#previous-plan').onclick = () => {
  if (!ready || pending || !previousPlan) return;
  const plan = previousPlan;
  previousPlan = null;
  localStorage.removeItem(planKey + lane + '.previous');
  parkBatch();
  const item = restorePlan(plan, true);
  selectSection(item && isPending(item) ? item : batch.find(isPending));
};

function orderLabel(order) {
  return [...$('#sort').options].find(item => item.value === order)?.textContent || 'File path';
}

function planDescription() {
  if (reviewingLater) return 'Saved for later';
  const text = [orderLabel(filter.order)];
  if (filter.kind !== 'All') text.push(filter.kind);
  if (filter.path) text.push(filter.path);
  if (filter.commit) text.push(shortSha(filter.commit));
  if (filter.since) text.push('Since ' + shortSha(filter.since));
  return text.join(' · ');
}

let renderedBatch, renderedStep;
const stepButtons = new WeakMap();

function renderItinerary(refreshAll = false) {
  if (!catalog) return;
  renderLane(lane);
  updateArrivals();
  const count = batch.reduce((n, item) => n + item.targets.length, 0);
  const done = count - pendingLines(batch);
  $('#batch-count').textContent = fmt(done) + ' / ' + plural(count, 'line');
  $('#batch-progress').max = count || 1;
  $('#batch-progress').value = done;
  const summary = $('#plan-summary');
  summary.textContent = planDescription();
  summary.title = summary.textContent + ' · Change plan (P)';
  summary.append(icon('forward'));
  const rebuild = renderedBatch !== batch;
  if (rebuild) itinerary.replaceChildren();
  const redraw = rebuild || refreshAll ? batch : new Set([renderedStep, active]);
  let prev;
  for (const item of redraw) {
    if (!item) continue;
    if (rebuild && (!prev || prev.file !== item.file || prev.removal !== item.removal)) {
      const heading = element('div', null, 'batch-file');
      heading.title = item.file;
      heading.append(icon('code-icon'), element('strong', leaf(item.file)));
      if (item.removal) heading.append(element('code', shortSha(item.removal)));
      itinerary.append(heading);
    }
    prev = item;
    if (rebuild) {
      const button = action('', () => selectSection(item), 'item');
      stepButtons.set(item, button);
      itinerary.append(button);
    }
    const row = stepButtons.get(item);
    const n = left(item);
    const saved = isSaved(item);
    row.classList.toggle('completed', !n);
    row.classList.toggle('deferred', !!saved);
    if (item === active) row.setAttribute('aria-current', 'step');
    else row.removeAttribute('aria-current');
    const status = element('span', null, 'indicator');
    if (!n || saved) status.append(icon(!n ? 'tick' : 'clock'));
    const title = element('span', null, 'item-title');
    const location = item.first === item.last ? 'Line ' + item.first : 'Lines ' + item.first + '–' + item.last;
    title.append(element('strong', item.title), element('small', location + (n && saved ? ' · Later' : '')));
    row.title = item.file + ' · ' + item.title + ' · ' + (n ? plural(n, 'pending line') : 'Reviewed');
    row.replaceChildren(status, title, element('span', n || '✓', 'item-count'));
  }
  renderedBatch = batch;
  renderedStep = active;
  stepButtons.get(active)?.scrollIntoView({block: 'nearest'});
  const deferred = $('#saved-later');
  deferred.hidden = !later.size;
  deferred.textContent = plural(later.size, 'section') + ' saved for later';
  const resume = $('#previous-plan');
  const previous = restoreEntries(previousPlan, true).filter(isPending);
  const visible = previous.length && new Set(batch.flatMap(item => item.targets));
  resume.hidden = !previous.some(item => item.targets.some(p => !p.read && !visible.has(p)));
  if (!resume.hidden) {
    resume.querySelector('span').textContent = 'Resume ' + leaf(previous[0].file);
    resume.title = 'Previous batch · ' + plural(pendingLines(previous), 'pending line');
  }
  const unavailable = $('#unavailable');
  unavailable.hidden = !catalog.unavailable.length;
  unavailable.textContent = plural(catalog.unavailable.length, 'file') + ' without preview';
  $('#previous').disabled = !active || batch.indexOf(active) <= 0;
  $('#next').disabled = !active || batch.indexOf(active) >= batch.length - 1;
  $('#step').textContent = active ? (batch.indexOf(active) + 1) + ' / ' + batch.length : '';
}

function isPending(item) {
  return left(item) && !isSaved(item);
}

function advance() {
  const i = batch.indexOf(active);
  const candidate = [...batch.slice(i + 1), ...batch.slice(0, i)].find(isPending);
  if (candidate) selectSection(candidate);
  else showFinish();
}

function finishDecision(numbers, read, moveOn) {
  const changed = new Set(numbers);
  for (const point of active.points) {
    if (changed.has(point.line)) point.read = read;
  }
  if (!left(active)) defer(active, false);
  remember();
  renderItinerary();
  updateActions();
  if (moveOn) advance();
}

function startBatch(criteria, deferredOnly = false) {
  if (pending || !ready) return;
  parkBatch();
  filter = {...criteria};
  reviewingLater = deferredOnly;
  batch = nextBatch(matching(filter, deferredOnly), filter.limit);
  if (deferredOnly) for (const item of batch) defer(item, false);
  if (batch.length) selectSection(batch[0]);
  else showFinish();
}

$('#previous').onclick = () => selectSection(batch[batch.indexOf(active) - 1]);
$('#next').onclick = () => selectSection(batch[batch.indexOf(active) + 1]);
$('#later').onclick = () => {
  if (!active || pending || !ready) return;
  if (isSaved(active)) defer(active, false);
  else {
    defer(active, true);
    feedback('Saved for later · No lines marked');
    advance();
  }
  remember();
  renderItinerary();
  updateActions();
};
$('#saved-later').onclick = () => openPlanner(true);
$('#unavailable').onclick = () => showActivity();
for (const button of document.querySelectorAll('#lanes button')) {
  button.onclick = () => {
    if (lane !== button.dataset.lane && !pending && !switching) openLane(button.dataset.lane);
  };
}

function plannerCriteria() {
  const choice = $('#filter-commit').value;
  const since = choice.startsWith('since:') ? choice.slice(6) : '';
  return {
    kind: planningKind, order: $('#sort').value, path: $('#filter-path').value,
    exact: planningExact, commit: since ? '' : choice, since, limit: Number($('#limit').value)
  };
}

function configurePlanner(values, saved) {
  planningKind = values.kind;
  planningExact = values.exact;
  $('#plan-title').textContent = lane === 'live' ? 'Plan a batch' : 'Plan a batch of removals';
  $('#later-filter').hidden = !later.size;
  $('#filter-later').checked = saved;
  $('#filter-path').value = values.path;
  $('#sort').value = values.order;
  $('#limit').value = values.limit;
  const commits = $('#filter-commit');
  commits.replaceChildren(new Option('All AI commits', ''));
  for (const base of new Set([checkpoint, values.since])) {
    if (!base || (base === head && base !== values.since)) continue;
    const label = 'Since ' + shortSha(base) + (!nodeFor(base) ? ' · Unavailable' :
      base === checkpoint ? ' · Branch checkpoint' : '');
    commits.append(new Option(label, 'since:' + base));
  }
  const counts = new Map();
  for (const p of catalog.all) {
    if (!p.read) counts.set(p.sha, (counts.get(p.sha) || 0) + 1);
  }
  for (const node of [...graph.querySelectorAll('.ai-commit')].reverse()) {
    const sha = node.id.slice(7);
    if (!counts.has(sha) && sha !== values.commit) continue;
    commits.append(new Option(shortSha(sha) + ' · ' + fmt(counts.get(sha) || 0) + ' · ' + subjectOf(sha), sha));
  }
  if (values.commit && !nodeFor(values.commit)) commits.append(new Option('Unavailable commit', values.commit));
  commits.value = values.since ? 'since:' + values.since : values.commit;
  previewPlan();
}

function previewPlan() {
  const criteria = plannerCriteria();
  const saved = $('#filter-later').checked;
  const groups = matching(criteria, saved);
  const items = nextBatch(groups, criteria.limit);
  const total = groups.reduce((n, group) => n + group.lines, 0);
  for (const button of $('#categories').children) {
    button.setAttribute('aria-pressed', String(button.textContent === criteria.kind));
  }
  const labels = {
    changed: 'Source files first, then config, tests and docs. Files touched by more pending AI commits come first.',
    oldest: 'Start with files holding the oldest unreviewed changes.',
    newest: 'Start with files holding the most recent unreviewed changes.',
    short: 'Start with files that have the fewest pending lines.',
    path: 'Read files alphabetically, in line order.'
  };
  $('#ordering').textContent = labels[criteria.order] + ' Batches keep sections intact.';
  $('#plan-total').textContent = plural(total, 'matching line') + ' across ' +
    plural(new Set(groups.map(g => g.name)).size, 'file');
  const list = $('#plan-files');
  list.replaceChildren();
  for (const group of groups.slice(0, 80)) {
    const row = action('', () => {
      $('#filter-path').value = group.name;
      planningExact = true;
      previewPlan();
    });
    row.title = 'Limit to ' + group.name;
    row.append(icon('file'), element('span', group.name), element('small', fmt(group.lines)));
    list.append(row);
  }
  if (groups.length > 80) list.append(element('p', 'Showing the first 80 files. Type a path to narrow the list.'));
  if (!items.length) list.append(element('p', 'No matches. Try a different filter or clear the current ones.'));
  $('#start').disabled = !items.length;
  $('#start').textContent = 'Start batch · ' + plural(pendingLines(items), 'line');
}

for (const kind of ['All', 'Source', 'Tests', 'Docs', 'Config']) {
  $('#categories').append(action(kind, () => { planningKind = kind; previewPlan(); }));
}
function openPlanner(saved = false) {
  if (!catalog || pending || !ready) return;
  configurePlanner(saved ? defaults : filter, saved);
  planner.showModal();
  $('#filter-path').focus();
  $('#filter-path').select();
}
$('#filter-path').oninput = () => { planningExact = false; };
filters.oninput = previewPlan;
filters.onsubmit = event => {
  event.preventDefault();
  if ($('#start').disabled) return;
  planner.close();
  startBatch(plannerCriteria(), $('#filter-later').checked);
};
$('#reset-plan').onclick = () => configurePlanner(defaults, false);
$('#plan').onclick = $('#plan-summary').onclick = () => openPlanner();

function showFinish() {
  stopReading();
  active = null;
  ready = true;
  const finish = $('#finish');
  const done = batch.reduce((sum, item) => sum + item.targets.length - left(item), 0);
  const laterCount = batch.filter(isSaved).length;
  const remaining = matching(filter);
  const anyFilters = filter.path || filter.commit || filter.since || filter.kind !== 'All';
  const nextItems = nextBatch(remaining, filter.limit);
  const title = finish.querySelector('h1');
  title.textContent = batch.length ? (laterCount ? 'Batch finished with items for later' : 'Batch complete')
    : anyFilters ? 'No pending lines match this plan' : later.size ? 'Your remaining sections are saved for later'
    : catalog.unavailable.length ? 'No more previewable lines'
    : catalog.all.length ? 'All caught up' : lane === 'live' ? 'No AI lines at HEAD' : 'No standalone deletions';
  const message = [];
  if (batch.length) message.push(plural(done, 'line') + ' reviewed in this batch.');
  if (laterCount) message.push(plural(laterCount, 'section') + ' saved for later.');
  if (catalog.unread) message.push(plural(catalog.unread, 'line') + ' still pending across this queue.');
  else if (!catalog.all.length && lane === 'live') message.push('Commits with subjects starting with [AI] will appear here.');
  else if (lane === 'removed') message.push('Removals are tracked separately from surviving lines.');
  if (catalog.unavailable.length) message.push(plural(catalog.unavailable.length, 'file') + ' excluded from coverage.');
  finish.querySelector('p').textContent = message.join(' ');
  const actions = finish.querySelector('.finish-actions');
  actions.replaceChildren();
  if (nextItems.length) {
    actions.append(action('Next batch · ' + plural(pendingLines(nextItems), 'line'), () => startBatch(filter), 'primary'));
  } else if (anyFilters && catalog.unread) {
    actions.append(action('Review all paths', () => startBatch(defaults), 'primary'));
  } else if (!later.size) {
    const other = lane === 'live' ? 'removed' : 'live';
    actions.append(action(other === 'live' ? 'Review live code' : 'Check removals', () => openLane(other), 'primary'));
  }
  if (later.size) actions.append(action('Revisit later items', () => openPlanner(true), 'bordered'));
  actions.append(action('Change plan', () => openPlanner(), 'bordered'));
  finish.hidden = false;
  document.title = 'Review queue · Source Reviewer';
  $('.path strong').textContent = 'Review queue';
  $('.path span').textContent = '';
  remember();
  renderItinerary();
  updateActions();
}

function restoreLater() {
  later = new Map();
  const entries = readSetting(planKey + lane + '.later', []);
  for (const item of restoreEntries({entries})) defer(item, true);
}

async function openLane(key, launch = false, undoItem = null) {
  switching = true;
  ready = false;
  stopReading();
  active = null;
  lane = key;
  document.body.dataset.lane = lane;
  renderLane('live');
  renderLane('removed');
  $('#loading').hidden = false;
  $('#loading strong').textContent = 'Building your queue';
  $('#loading span').textContent = key === 'live' ? 'Checking which AI changes are still at HEAD…'
    : 'Finding standalone deletions in AI commits…';
  try {
    catalog = await loadCatalog(lane);
    if (!activity || launch || undoItem) {
      marks = catalog.marks;
      updateActivity(catalog.activity);
    }
    restoreLater();
    previousPlan = readSetting(planKey + lane + '.previous', null);
    const plan = readSetting(planKey + lane, null);
    let candidate = restorePlan(plan);
    if (launch && (params.has('path') || params.has('commit'))) {
      if (plan) parkBatch(candidate);
      const path = params.get('path') || '';
      filter = {...defaults, path, exact: !!path, commit: params.get('commit') || ''};
      reviewingLater = false;
      batch = nextBatch(matching(filter), filter.limit);
      candidate = batch[0];
      history.replaceState(null, '', '/');
    }
    if (undoItem) {
      const match = item => item.file === undoItem.file && item.targets.some(p => p.line === undoItem.line);
      candidate = batch.find(match) || candidate;
    }
    ready = true;
    $('#loading').hidden = true;
    if (candidate) await selectSection(candidate);
    else showFinish();
    if (launch) restorePosition();
  } catch (error) {
    $('#loading strong').textContent = 'Unable to build the queue';
    $('#loading span').textContent = error.message;
    feedback(error.message, true);
  } finally {
    switching = false;
  }
}

function invalidateCatalogs() {
  fetching.clear();
  catalogs.clear();
  clearDocuments();
}

// Merge an external mark into the current batch in place. Reopening the
// browser's last saved plan here would steal another tab's place and selection.
let refreshing = false;
async function refreshDesk() {
  if (switching || !ready || refreshing) return;
  refreshing = true;
  const previous = marks;
  const visible = catalog;
  try {
    const data = await request('/queue?lane=' + lane);
    if (data.warning) return feedback(data.warning, true);
    if (catalog !== visible || previous !== marks || pending || !ready ||
        document.querySelector('dialog[open]') || data.head !== head) return;
    const updated = inventory(data);
    invalidateCatalogs();
    for (const item of catalog.items) {
      const fresh = updated.byId.get(item.id);
      for (const point of item.points) point.read = fresh.points[point.index].read;
    }
    catalog.marks = marks = data.marks;
    catalog.activity = data.activity;
    catalogs.set(lane, catalog);
    updateActivity(data.activity);
    restoreLater();
    fetchBackground();
    if (!active) return showFinish();
    for (const point of active.targets) {
      showMark(currentRows[point.line - 1].querySelector('.mark'), point.read);
    }
    updateSelectionAction();
    renderItinerary(true);
    updateActions();
    const section = active;
    const notes = await sectionDocument(section);
    if (section === active) renderInlineNotes(notes.comments);
  } finally {
    refreshing = false;
  }
}

async function reloadAfterUndo(item) {
  invalidateCatalogs();
  await openLane(item.lane, false, item);
  fetchBackground();
}

let noteGeneration = 0;
async function refreshNotes() {
  const currentNotes = ++noteGeneration;
  const info = await request('/counts');
  if (currentNotes !== noteGeneration) return;
  repositoryPrefix = info.prefix;
  const lost = info.missing.filter(c => !c.resolved);
  const count = new Set([...info.comments, ...lost].filter(c => !c.resolved).map(c => c.id)).size;
  setNoteCount(count);
  $('#verify-link').hidden = !lost.length;
  $('#verify-link span').textContent = plural(lost.length, 'comment') + ' to verify';
}
$('#verify-link').onclick = () => { location.href = browseURL('comments', {scope: 'missing'}); };

function fetchBackground() {
  const other = lane === 'live' ? 'removed' : 'live';
  loadCatalog(other).catch(() => { $('#lanes [data-lane="' + other + '"] small').textContent = 'Retry'; });
  refreshNotes().catch(() => { $('#pending-notes').title = 'Open comments to retry loading'; });
}

if (guided) openLane(lane, true).then(fetchBackground);
