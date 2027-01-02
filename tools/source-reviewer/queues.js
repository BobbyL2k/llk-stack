// File queues collect paths in reading order. They never change the automated
// planner or grant review credit. Historical lists belong to their snapshot.
const queueKey = (page.revision ? workspace + '.snapshot.' + page.revision : branchKey) + '.fileQueues';
const choiceKey = queueKey + '.choice';
const queueEditor = $('#queue-editor');
const queueName = $('#queue-name');
const queueList = $('#session-list');
const queueFile = $('#review-file');
let queueData;
let fileQueues;
let fileQueue;
let readingId = page.panel === 'session' ? params.get('queue') : null;
let manualMode = !guided && (page.panel === 'session' || sessionStorage.getItem(queueKey + '.manual') === 'true');

function loadQueues(selected) {
  queueData = localStorage.getItem(queueKey);
  fileQueues = readSetting(queueKey, []);
  if (!fileQueues.length) fileQueues = [{id: 'reading', name: 'Reading list', files: []}];
  fileQueue = fileQueues.find(queue => queue.id === selected) || fileQueues[0];
}

loadQueues(readingId || sessionStorage.getItem(choiceKey) || localStorage.getItem(choiceKey));
if (!guided && !sessionStorage.getItem(queueKey + '.manual') && fileQueue.files.length) manualMode = true;
if (guided) sessionStorage.setItem(queueKey + '.manual', 'false');

function chooseManual() {
  manualMode = true;
  sessionStorage.setItem(queueKey + '.manual', 'true');
  sessionStorage.setItem(choiceKey, fileQueue.id);
  localStorage.setItem(choiceKey, fileQueue.id);
}

function saveQueues() {
  try {
    if (localStorage.getItem(queueKey) !== queueData) {
      throw new Error('Another tab changed the queues. Check the updated list and try again.');
    }
    const data = JSON.stringify(fileQueues);
    localStorage.setItem(queueKey, data);
    queueData = data;
    chooseManual();
  } catch (error) {
    loadQueues(fileQueue.id);
    renderQueues();
    feedback(error.name === 'QuotaExceededError' ? 'Browser storage is full. Could not save the file queue.'
      : error.message, true);
    return false;
  }
  renderQueues();
  return true;
}

// Keep bookmarks apart from the lists so a tab closing can't restore removed files.
const bookmarkKey = id => queueKey + '.bookmark.' + id;
const available = file => fileLinks.has(file);
const readingQueuedFile = () => readingId === fileQueue.id && current && fileQueue.files.includes(current.title);

function bookmark() {
  const value = readSetting(bookmarkKey(fileQueue.id), null);
  return value && available(value.file) && fileQueue.files.includes(value.file) ? value : null;
}

function rememberFile() {
  if (!readingQueuedFile()) return;
  const data = {file: current.title, line: cursorActive ? cursor.id : null, top: reader.scrollTop, left: reader.scrollLeft};
  localStorage.setItem(bookmarkKey(readingId), JSON.stringify(data));
}
window.addEventListener('pagehide', rememberFile);

function stopFileReview() {
  if (!readingId) return;
  rememberFile();
  readingId = null;
  const url = new URL(location.href);
  url.searchParams.delete('queue');
  url.searchParams.set('view', sessionView.hidden ? 'files' : 'session');
  history.replaceState(null, '', url);
}

function openQueuedFile(file) {
  if (!file || !available(file) || pending) return;
  const query = new URLSearchParams({view: 'session', queue: fileQueue.id, file});
  if (page.revision) query.set('rev', page.revision);
  location.href = '/?' + query;
}

function openQueue() {
  chooseManual();
  if (inGuide) {
    const query = new URLSearchParams({view: 'session'});
    if (revision) query.set('rev', revision);
    if (current) query.set('prefer', current.title);
    location.href = '/?' + query;
    return;
  }
  sessionStorage.removeItem(activeGuideKey);
  if (guided) {
    const saved = bookmark();
    if (saved) return openQueuedFile(saved.file);
    location.href = browseURL('session');
    return;
  }
  showSidebar(sessionView);
  renderQueues();
  queueList.querySelector('[aria-current]')?.scrollIntoView({block: 'nearest'});
}

queueButton.onclick = () => {
  if (guided) showSidebar(queueView.hidden ? queueView : null);
  else if (inGuide) showSidebar(guideView.hidden ? guideView : null);
  else if (activeGuide()) resumeGuide(activeGuide());
  else if (!manualMode) location.href = '/';
  else if (sessionView.hidden) openQueue();
  else showSidebar(null);
};
$('#open-file-queue').onclick = $('#file-step').onclick = openQueue;
$('#collect-files').onclick = $('#find-files').onclick = () => {
  showSidebar(files);
  input.focus();
  input.select();
};

function switchQueue(event) {
  const id = event.target.value;
  const collecting = event.target.id === 'collect-queue';
  event.target.blur();
  if (id === 'guides') {
    location.href = '/?view=guide';
    return;
  }
  const guide = guideCatalog.find(item => 'guide-' + item.id === id);
  if (guide) {
    resumeGuide(guide);
    return;
  }
  if (id === 'auto') {
    location.href = '/';
    return;
  }
  stopFileReview();
  fileQueue = fileQueues.find(queue => queue.id === id);
  chooseManual();
  const saved = bookmark();
  if (collecting) renderQueues();
  else if (saved) openQueuedFile(saved.file);
  else openQueue();
}

function renderSelectors() {
  for (const select of document.querySelectorAll('.queue-switch select')) {
    select.replaceChildren();
    if (select.id !== 'collect-queue') select.append(new Option('Automated · HEAD', 'auto'));
    for (const queue of fileQueues) {
      select.append(new Option(queue.name + ' (' + queue.files.length + ')', queue.id));
    }
    if (select.id !== 'collect-queue') guideOptions(select);
    select.value = select.id === 'auto-selector' ? 'auto' : select.id === 'guide-selector'
      ? (tour?.id ? 'guide-' + tour.id : 'guides') : fileQueue.id;
    select.title = select.selectedOptions[0].text;
    select.onchange = switchQueue;
  }
}

function editQueue(mode) {
  const creating = mode === 'new';
  const naming = creating || mode === 'rename';
  const title = {new: 'New file queue', rename: 'Rename queue', clear: 'Clear queue?', delete: 'Delete queue?'};
  const submit = {new: 'Create queue', rename: 'Save name', clear: 'Clear queue', delete: 'Delete queue'};
  const target = fileQueue;
  const sourceData = queueData;
  $('#queue-title').textContent = title[mode];
  $('#save-queue').textContent = submit[mode];
  queueEditor.querySelector('p').textContent = naming ? ''
    : (mode === 'delete' ? 'Delete “' + target.name + '” and its ' + plural(target.files.length, 'file')
      : 'Remove ' + plural(target.files.length, 'file') + ' from “' + target.name + '”') +
      '? Files on disk, other queues and review marks stay unchanged.';
  queueName.parentElement.hidden = !naming;
  queueName.disabled = !naming;
  queueName.value = creating ? '' : target.name;
  const error = queueEditor.querySelector('[role=alert]');
  error.textContent = '';
  queueEditor.querySelector('form').onsubmit = event => {
    event.preventDefault();
    if (sourceData !== localStorage.getItem(queueKey)) {
      error.textContent = 'The queues changed in another tab. Close this dialog and try again.';
      return;
    }
    const name = queueName.value.trim();
    if (naming && (!name || fileQueues.some(q => (creating || q !== target) &&
        q.name.toLowerCase() === name.toLowerCase()))) {
      error.textContent = name ? 'That name is already in use.' : 'Enter a queue name.';
      queueName.focus();
      return;
    }
    if (mode !== 'rename') stopFileReview();
    if (creating) {
      fileQueue = {id: crypto.randomUUID(), name, files: []};
      fileQueues.push(fileQueue);
    } else if (mode === 'rename') target.name = name;
    else if (mode === 'clear') target.files = [];
    else {
      fileQueues = fileQueues.filter(q => q !== target);
      fileQueue = fileQueues[0];
    }
    queueEditor.close();
    if (!saveQueues()) return;
    if (!naming) localStorage.removeItem(bookmarkKey(target.id));
    if (creating) {
      if (guided) location.href = browseURL('files');
      else if (files.hidden) $('#collect-files').click();
    }
  };
  queueEditor.showModal();
  if (naming) queueName.select();
  else queueEditor.querySelector('[data-close]').focus();
}
for (const button of document.querySelectorAll('.new-queue')) button.onclick = () => editQueue('new');
for (const mode of ['rename', 'clear', 'delete']) $('#' + mode + '-queue').onclick = () => editQueue(mode);

function queueFiles(paths) {
  const before = fileQueue.files.length;
  fileQueue.files = [...new Set([...fileQueue.files, ...paths.filter(available)])];
  const added = fileQueue.files.length - before;
  if (!saveQueues()) return;
  feedback((added ? 'Added ' + plural(added, 'file') + ' to ' : 'Already in ') +
    fileQueue.name + ' · ' + fileQueue.files.length);
}

function removeQueuedFile(file, advance = false) {
  if (advance && pending) return;
  const index = fileQueue.files.indexOf(file);
  if (index < 0) return;
  fileQueue.files.splice(index, 1);
  if (!saveQueues()) return;
  if (file === current?.title) stopFileReview();
  const saved = readSetting(bookmarkKey(fileQueue.id), null);
  if (saved?.file === file) localStorage.removeItem(bookmarkKey(fileQueue.id));
  const remaining = fileQueue.files;
  const next = remaining.slice(index).find(available) || remaining.find(available);
  if (advance && next) openQueuedFile(next);
  else feedback('Removed from ' + fileQueue.name + ' · ' + remaining.length + ' left');
}

function moveQueuedFile(index, delta) {
  const paths = fileQueue.files;
  const [path] = paths.splice(index, 1);
  paths.splice(index + delta, 0, path);
  if (!saveQueues()) return;
  const row = queueList.children[index + delta];
  row.querySelector('.queued-path').focus({preventScroll: true});
  row.scrollIntoView({block: 'nearest'});
}

function toggleQueuedFile(path) {
  if (fileQueue.files.includes(path)) removeQueuedFile(path);
  else queueFiles([path]);
}

queueFile.onpointerdown = event => event.preventDefault();
queueFile.onclick = () => { if (current) toggleQueuedFile(current.title); };
$('#finish-file').onclick = () => removeQueuedFile(current.title, true);
$('#start-session').onclick = () => openQueuedFile(bookmark()?.file || fileQueue.files.find(available));

function updateToggle(button, queued) {
  const path = button.dataset.file;
  const included = queued ? queued.has(path) : fileQueue.files.includes(path);
  button.setAttribute('aria-pressed', String(included));
  button.title = included ? 'Remove ' + path + ' from ' + fileQueue.name : 'Add ' + path + ' to ' + fileQueue.name;
  button.setAttribute('aria-label', button.title);
  button.textContent = included ? '✓' : '+';
}

function addTreeButtons() {
  for (const link of links) {
    const wrapper = element('div', null, 'file-entry');
    link.replaceWith(wrapper);
    wrapper.append(link, queueToggle(link.title));
  }
}

function renderQueueCounts() {
  let unread = 0;
  let unavailable = 0;
  for (const item of queueList.querySelectorAll('.queued-path')) {
    const path = item.title;
    const count = item.querySelector('small');
    if (!available(path)) {
      unavailable++;
      count.textContent = 'Missing';
      count.title = 'This path is no longer tracked here';
    } else {
      renderCount(count, path);
      unread += counts?.get(path)?.[0] || 0;
    }
  }
  const summary = [plural(fileQueue.files.length, 'file')];
  if (counts && $('#error').hidden) summary.push(plural(unread, 'unreviewed line'));
  if (unavailable) summary.push(unavailable + ' missing');
  $('#session-summary').textContent = summary.join(' · ');
}

function renderQueueList() {
  const paths = fileQueue.files;
  const scroll = queueList.scrollTop;
  queueList.replaceChildren();
  const saved = bookmark();
  const reading = readingQueuedFile();
  $('#start-session').hidden = !paths.length || reading;
  $('#start-session').disabled = !paths.some(available);
  $('#start-session').textContent = saved ? 'Resume · ' + leaf(saved.file) : 'Start review';
  $('#start-session').title = saved?.file || 'Read the first available file';
  $('.queue-empty').hidden = !!paths.length;
  queueList.hidden = !paths.length;
  $('#clear-queue').disabled = !paths.length;
  $('#delete-queue').disabled = fileQueues.length === 1;
  $('#delete-queue').title = fileQueues.length === 1 ? 'Keep one file queue for collecting files' : 'Delete this queue';

  paths.forEach((path, index) => {
    const row = element('div', null, 'queued-row');
    const open = action('', () => openQueuedFile(path), 'queued-path');
    open.title = path;
    open.disabled = !available(path);
    const where = element('span');
    where.append(element('strong', leaf(path)));
    const dir = path.slice(0, path.lastIndexOf('/') + 1);
    if (dir) where.append(element('span', dir));
    open.append(element('code', index + 1), where, element('small'));
    if (reading && current.title === path) open.setAttribute('aria-current', 'page');
    else if (!reading && saved?.file === path) open.classList.add('bookmarked');
    row.append(open);
    for (const [label, delta] of [['Move up', -1], ['Move down', 1], ['Remove', 0]]) {
      const button = action('', () => delta ? moveQueuedFile(index, delta) : removeQueuedFile(path));
      button.title = label + ' · ' + path;
      button.setAttribute('aria-label', button.title);
      button.append(icon(delta ? 'up' : 'cross'));
      button.disabled = index + delta < 0 || index + delta >= paths.length;
      row.append(button);
    }
    queueList.append(row);
  });
  renderQueueCounts();
  queueList.scrollTop = scroll;
}

function renderQueues() {
  renderSelectors();
  if (guided) return;
  const paths = fileQueue.files;
  const included = new Set(paths);
  const reading = readingQueuedFile();
  const index = paths.indexOf(current?.title);
  const queued = index >= 0;
  $('#queued-count').textContent = paths.length;
  const guide = activeGuide();
  $('#queued-count').hidden = inGuide || !!guide || !manualMode;
  queueButton.title = guide ? 'Reading guide · ' + guide.title + ' (Q)' : inGuide ? 'Reading guides (Q)'
    : manualMode ? fileQueue.name + ' · ' + plural(paths.length, 'file') + ' (Q)' : 'Automated queue (Q)';
  $('#open-file-queue span').textContent = 'View queue · ' + paths.length;
  queueFile.hidden = !!reading;
  queueFile.setAttribute('aria-pressed', String(queued));
  queueFile.classList.toggle('primary', !queued);
  queueFile.classList.toggle('bordered', queued);
  queueFile.querySelector('span').textContent = queued ? 'Queued' : 'Queue file';
  queueFile.querySelector('use').setAttribute('href', queued ? '#tick' : '#layers');
  queueFile.title = (queued ? 'Remove from ' : 'Add to ') + fileQueue.name + ' (A)';
  $('#file-stepper').hidden = $('#finish-file').hidden = !reading;
  if (reading) {
    $('#file-step').textContent = (index + 1) + ' / ' + paths.length;
    $('#file-step').title = fileQueue.name + ' (Q)';
    const prev = paths.slice(0, index).findLast(available);
    const next = paths.slice(index + 1).find(available);
    $('#previous-file').disabled = !prev;
    $('#next-file').disabled = !next;
    $('#previous-file').onclick = () => openQueuedFile(prev);
    $('#next-file').onclick = () => openQueuedFile(next);
    $('#finish-file span').textContent = prev || next ? 'Done & next' : 'Finish file';
  }
  for (const button of document.querySelectorAll('.queue-toggle')) updateToggle(button, included);
  renderQueueList();
  if ($('#linked-dialog').open) renderLinkedFiles();
}

// Match Markdown links, reference definitions and inline code paths against
// the actual tree. Never fetch or navigate to a URL taken from source code.
function linkedPaths() {
  if (!current || !/\.(?:md|markdown|mdx)$/i.test(current.title)) return [];
  const found = new Set();
  const directory = current.title.split('/').slice(0, -1);
  const pattern = /\]\(\s*(?:<([^>\n]+)>|([^\s)]+))(?:\s+["'][^"']*["'])?\s*\)|^\s*\[[^\]]+\]:\s+<?([^>\s]+)>?|\x60([^\x60]+)\x60/g;
  for (const code of source.querySelectorAll('.line code')) {
    for (const [, angle, link, ref, literal] of code.textContent.matchAll(pattern)) {
      let path = literal || (angle || link || ref).split(/[?#]/, 1)[0];
      if (!path || /^(?:[a-z][\w+.-]*:|\/\/)/i.test(path)) continue;
      if (!literal) {
        try { path = decodeURIComponent(path); } catch { continue; }
      }
      const parts = path.startsWith('/') ? [] : [...directory];
      let valid = true;
      for (const part of path.split('/')) {
        if (part === '..') {
          if (!parts.length) { valid = false; break; }
          parts.pop();
        } else if (part && part !== '.') parts.push(part);
      }
      if (!valid) continue;
      const name = parts.join('/');
      const options = [name, name + '/README.md'];
      if (literal) options.push(literal);
      const file = options.find(available);
      if (file && file !== current.title) found.add(file);
    }
  }
  return [...found];
}

let related = [];
function renderLinkedFiles() {
  $('#linked-dialog p').textContent = 'Add files from ' + leaf(current.title) + ' to “' + fileQueue.name + '”.';
  const container = $('#related-paths');
  container.replaceChildren();
  const remaining = related.filter(file => !fileQueue.files.includes(file));
  $('#queue-linked').disabled = !remaining.length;
  $('#queue-linked').textContent = remaining.length ? 'Queue all · ' + remaining.length : 'All queued';
  for (const file of related) {
    const row = element('div', null, 'row');
    const link = element('a', file);
    link.href = fileLinks.get(file).href;
    row.append(link, queueToggle(file));
    container.append(row);
  }
}

function updateLinkedFiles() {
  related = linkedPaths();
  $('#linked-files').hidden = !related.length;
  $('#linked-files').textContent = 'Linked files · ' + related.length;
}
$('#linked-files').onclick = () => {
  renderLinkedFiles();
  $('#linked-dialog').showModal();
};
$('#queue-linked').onclick = () => {
  queueFiles(related);
  $('#linked-dialog').close();
};

function refreshQueues() {
  if (queueData === localStorage.getItem(queueKey)) return;
  loadQueues(fileQueue.id);
  renderQueues();
}
window.addEventListener('storage', event => {
  if (event.key === queueKey || event.key === null) refreshQueues();
});
window.addEventListener('pageshow', refreshQueues);
document.addEventListener('reviewcounts', renderQueueCounts);
if (!guided) {
  updateLinkedFiles();
  addTreeButtons();
  if (readingQueuedFile()) {
    chooseManual();
    const saved = bookmark();
    if (saved?.file === current.title && !location.hash && !position) {
      if (saved.line) moveCursor(document.getElementById(saved.line));
      reader.scrollTo(saved.left, saved.top);
    }
    rememberFile();
  }
}
renderQueues();
if (!sessionView.hidden) queueList.querySelector('[aria-current]')?.scrollIntoView({block: 'nearest'});
