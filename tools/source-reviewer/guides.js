// A guide orders passages, including repeat visits to one file. The regular
// reader owns selections, comments, decisions and undo throughout the tour.
let guideCatalog = JSON.parse(guideView.dataset.catalog);
const tour = JSON.parse(guideView.dataset.document);
const guideDocument = $('#guide-document');
const guideKey = workspace + '.guide.';
const activeGuideKey = guideKey + 'active';
// Each worktree sees the same guide ID and publishing workspace. Reuse its
// original bookmark even if that worktree has since been removed.
const guideBookmarkKey = item => 'source-reviewer.' + item.workspace + '.guide.' + item.id;
const guideBookmark = item => readSetting(guideBookmarkKey(item), {});
const guideURL = (id, step, at) => {
  const query = new URLSearchParams({view: 'guide', guide: id});
  if (step) query.set('step', step);
  if (at) query.set('at', at);
  return '/?' + query;
};
const guideRevision = () => revision !== tour.base ? revision : '';

function resumeStep(item) {
  const saved = guideBookmark(item);
  return saved.edition === item.edition && saved.step <= item.steps ? saved.step : null;
}

function resumeGuide(item) {
  const step = resumeStep(item);
  if (!pending) location.href = guideURL(item.id, step, step && guideBookmark(item).at);
}

function activeGuide() {
  const key = sessionStorage.getItem(activeGuideKey);
  return guideCatalog.find(item => guideBookmarkKey(item) === key);
}

function guideOptions(select) {
  if (select.id === 'guide-selector') select.append(new Option('All reading guides', 'guides'));
  if (!guideCatalog.length) return;
  const group = element('optgroup');
  group.label = 'Reading guides';
  for (const item of guideCatalog) group.append(new Option(item.title + ' · #' + item.id, 'guide-' + item.id));
  select.append(group);
}

function renderGuideButtons() {
  for (const button of document.querySelectorAll('.browse-guides')) {
    button.querySelector('small').textContent = guideCatalog.length || '';
    button.onclick = () => { location.href = '/?view=guide'; };
  }
}

async function refreshGuideList() {
  const items = await request('/guides');
  if (JSON.stringify(items) === JSON.stringify(guideCatalog)) return;
  guideCatalog = items;
  renderGuideButtons();
  renderSelectors();
}

function renderGuideLibrary() {
  const library = $('#guide-library');
  library.hidden = false;
  library.replaceChildren();
  // A reader open in another tab can save its position just before it
  // refreshes and learns that the guide was deleted.
  const activeKey = sessionStorage.getItem(activeGuideKey);
  if (tour?.missing && activeKey?.endsWith('.guide.' + tour.missing)) localStorage.removeItem(activeKey);
  if (tour?.problem) library.append(element('p', tour.problem, 'guide-warning'));
  for (const item of guideCatalog) {
    const step = resumeStep(item);
    const open = element('a', null, 'guide-card');
    const at = step && guideBookmark(item).at;
    open.href = guideURL(item.id, step, at);
    const label = step ? 'Resume ' + step + ' / ' + item.steps : plural(item.steps, 'passage');
    open.append(element('strong', item.title), element('small', '#' + item.id + ' · ' + label + ' · ' +
      (at ? 'Reading ' + shortSha(at) : 'Pinned to ' + shortSha(item.revision))));
    if (step) {
      const bar = element('progress');
      bar.max = item.steps;
      bar.value = step;
      bar.setAttribute('aria-label', 'Last position');
      open.append(bar);
    }
    const entry = element('div', null, 'guide-entry');
    const remove = action('', () => confirmGuideDelete(item), 'delete-guide');
    remove.append(icon('trash'));
    remove.title = 'Delete guide';
    remove.setAttribute('aria-label', 'Delete guide #' + item.id + ' “' + item.title + '”');
    entry.append(open, remove);
    library.append(entry);
  }
  if (!guideCatalog.length) {
    library.append(element('h3', 'Your first guide'),
      element('p', 'Ask an agent to explain a feature with the source-reviewer-guide skill. Each link opens the code beside the explanation.'),
      element('p', 'To add a Markdown guide from this review directory, run'),
      element('code', 'uv run tools/source-reviewer/guide.py add guide.md'));
  }
}

function confirmGuideDelete(item) {
  const dialog = $('#delete-guide');
  const confirm = $('#confirm-delete-guide');
  const cancel = dialog.querySelector('[data-close]');
  const error = dialog.querySelector('[role=alert]');
  const {id, edition} = item;
  $('#delete-guide-name').textContent = item.title;
  $('#delete-guide-details').textContent = 'Guide #' + id + ' · ' +
    plural(item.steps ?? item.links.length, 'passage') + ' · Pinned to ' + shortSha(item.revision || item.base);
  error.textContent = '';
  dialog.oncancel = event => { if (confirm.disabled) event.preventDefault(); };
  confirm.onclick = async () => {
    confirm.disabled = cancel.disabled = true;
    pending++;
    try {
      const data = await request('/guides/delete', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id, edition, workspace: page.workspace})
      });
      acceptVersion(data);
    } catch (failure) {
      error.textContent = failure.message;
      return;
    } finally {
      pending--;
      confirm.disabled = cancel.disabled = false;
      // Disabling the pressed button releases focus. Keep Escape in the
      // dialog after a failed request, away from the reader's selection.
      if (error.textContent) cancel.focus();
    }
    dialog.close();
    window.removeEventListener('pagehide', rememberGuide);
    localStorage.removeItem(guideBookmarkKey(item));
    if (tour) {
      sessionStorage.removeItem(activeGuideKey);
      location.replace('/?view=guide');
      return;
    }
    const index = guideCatalog.findIndex(guide => guide.id === id);
    guideCatalog = guideCatalog.filter(guide => guide.id !== id);
    renderGuideButtons();
    renderSelectors();
    renderGuideLibrary();
    const remaining = guideView.querySelectorAll('.guide-card');
    (remaining[index] || remaining[remaining.length - 1] || $('#guide-selector')).focus();
  };
  dialog.showModal();
}

// Only these formatting elements are accepted. Text is always a text node,
// and the reader generates all URLs from local guide and step numbers.
const guideTags = new Set(['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'em',
  'strong', 'blockquote', 'pre', 'code', 'br', 'hr', 'a']);
function passageName(link, active = false) {
  const file = active && current ? current.title : link.file;
  if (!link.first) return file;
  const range = active ? tour.focus || tour.candidate : [link.first, link.last];
  return range ? locationLabel(file, [range]) : file;
}

function renderProse(parent, nodes) {
  for (const node of nodes) {
    if (typeof node === 'string') {
      parent.append(node);
      continue;
    }
    if (!guideTags.has(node.tag)) continue;
    const part = element(node.tag);
    if (node.tag === 'a') {
      const step = node.index + 1;
      const selected = step === tour.step;
      part.href = guideURL(tour.id, step, guideRevision());
      part.dataset.step = step;
      part.title = (guideRevision() ? 'Original · ' : '') + passageName(tour.links[node.index]);
      if (selected) part.setAttribute('aria-current', 'step');
      part.onclick = event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        openPassage(step);
      };
    }
    renderProse(part, node.children || []);
    parent.append(part);
  }
}

let guideTop = 0;
let revealOnOpen = false;

function revealPassage() {
  revealOnOpen = guideView.hidden;
  if (revealOnOpen) return;
  const link = guideDocument.querySelector('[aria-current=step]');
  const paragraph = link.closest('p, li, blockquote');
  const target = paragraph && paragraph.offsetHeight < guideDocument.clientHeight - 56 ? paragraph : link;
  target.scrollIntoView({block: 'nearest'});
}

function rememberGuide() {
  if (!guideView.hidden) guideTop = guideDocument.scrollTop;
  const bookmark = {edition: tour.edition, step: tour.step, top: revealOnOpen ? null : guideTop, at: guideRevision()};
  localStorage.setItem(guideBookmarkKey(tour), JSON.stringify(bookmark));
}

function clearPassageSelection() {
  cursor?.classList.remove('cursor');
  cursorActive = false;
  for (const row of source.querySelectorAll('.selected')) row.classList.remove('selected');
  updateGraph();
}

function selectPassage(close = true, accept = false) {
  if (close && narrow.matches) showSidebar(null, false);
  if (close && location.hash) history.replaceState(null, '', location.pathname + location.search);
  window.getSelection().removeAllRanges();
  reader.scrollLeft = 0;
  if (accept && tour.candidate && !tour.focus) {
    tour.focus = tour.candidate;
    tour.issue = '';
    showGuideStep(false);
  }
  if (!tour.focus) {
    clearPassageSelection();
    reader.scrollTop = 0;
  }
  const range = tour.focus || tour.candidate || (tour.near && [tour.near, tour.near]);
  if (!range) return;
  const [first, last] = range;
  const start = document.getElementById('L' + first);
  const end = document.getElementById('L' + last);
  if (!start || !end) return;
  if (tour.focus) {
    moveCursor(end, false, start);
    cursor.querySelector('.number').focus({preventScroll: true});
  } else if (tour.candidate) {
    for (let i = first - 1; i < last; i++) source.children[i].classList.add('guide-change');
  }
  const span = end.offsetTop + end.offsetHeight - start.offsetTop;
  reader.scrollTop = start.offsetTop - Math.max(50, (reader.clientHeight - span) / 2);
}

function showGuideFile(data) {
  const previous = current;
  current = fileLinks.get(data.file);
  previous?.removeAttribute('aria-current');
  current.setAttribute('aria-current', 'page');
  filterTree();
  const name = leaf(data.file);
  $('.path strong').textContent = name;
  $('.path span').textContent = data.file.slice(0, -name.length).replaceAll('/', ' / ');
  document.title = name + ' · Source Reviewer';
  if (revision) $('#working').href = '/?' + new URLSearchParams({prefer: data.file, view: 'files'});
  // This is the reviewer's escaped, syntax-highlighted source. Guide prose
  // never goes through innerHTML.
  source.innerHTML = data.html;
  cursor = source.querySelector('.line');
  cursorActive = false;
  addButton.disabled = !cursor;
  badge.dataset.count = data.pending;
  badge.dataset.total = data.total || 0;
  source.style.setProperty('--line-number-width', badge.dataset.total.length + 'ch');
  badge.hidden = $('.arrows').hidden = data.total == null;
  $('.total').textContent = data.total == null ? '' : plural(data.total, 'line');
  $('#copy-path').disabled = queueFile.disabled = false;
  if (scope.value === 'file' && previous !== current) {
    omitted.clear();
    includedOutside.clear();
  }
  if (counts && $('#error').hidden) showComments(comments, repositoryPrefix, missingComments);
  updateArrows();
  renderCounts();
  updateLinkedFiles();
  renderQueues();
  if (!gitView.hidden && !$('#commit-detail').hidden) loadCommit();
}

let passageRequest;
async function openPassage(step, push = true) {
  if (pending) await writes;
  if (pending || document.querySelector('dialog[open]')) return;
  passageRequest?.abort();
  guideDocument.removeAttribute('aria-busy');
  if (step === tour.step) return selectPassage();
  passageRequest = new AbortController();
  const {signal} = passageRequest;
  const url = guideURL(tour.id, step, guideRevision());
  guideDocument.setAttribute('aria-busy', 'true');
  try {
    const query = new URLSearchParams({guide: tour.id, step, at: guideRevision(), file: current?.title || ''});
    const data = await request('/guides?' + query, {signal});
    if (signal.aborted) return;
    if (pending) await writes;
    if (signal.aborted || pending || document.querySelector('dialog[open]')) return;
    // Stale tree, guide edition, or decisions from another tab need a full
    // refresh before the reader can safely accept a new selection.
    if (data.reload || data.edition !== tour.edition || data.version !== page.version ||
        data.marks !== marks || !fileLinks.has(data.file)) {
      location.assign(url);
      return;
    }
    if (push) history.pushState(null, '', url);
    Object.assign(tour, {step, focus: data.focus, candidate: data.candidate, near: data.near, issue: data.issue});
    if (data.html != null) showGuideFile(data);
    else for (const row of source.querySelectorAll('.guide-change')) row.classList.remove('guide-change');
    showGuideStep(true);
    selectPassage();
  } catch (error) {
    if (!signal.aborted) feedback(error.message, true);
  } finally {
    if (!signal.aborted) guideDocument.removeAttribute('aria-busy');
  }
}

function updatePassageStatus() {
  const status = $('#guide-status');
  status.classList.toggle('guide-warning', !!tour.issue);
  if (tour.issue) {
    status.textContent = tour.issue;
    return;
  }
  const [first, last] = tour.focus || [1, source.children.length];
  let unread = 0, total = 0;
  for (let i = first - 1; i < last; i++) {
    const row = source.children[i];
    if (row?.classList.contains('ai')) unread++;
    if (row?.matches('.ai, .read')) total++;
  }
  const link = tour.links[tour.step - 1];
  const moved = link.file !== current?.title || (tour.focus && link.first !== first);
  const counts = total ? unread ? plural(unread, 'unreviewed AI line') : 'All AI lines reviewed' : 'Context · No AI lines';
  status.textContent = (tour.candidate ? 'Updated · ' : moved ? 'Moved · ' : '') + counts;
}

function showGuideStep(reveal) {
  guideDocument.querySelector('[aria-current=step]')?.removeAttribute('aria-current');
  const here = guideDocument.querySelector('[data-step="' + tour.step + '"]');
  here.setAttribute('aria-current', 'step');
  here.title = passageName(tour.links[tour.step - 1], true);
  $('#guide-original').href = guideURL(tour.id, tour.step);
  $('#guide-original').title = 'Open the original at ' + passageName(tour.links[tour.step - 1]);
  const count = tour.links.length;
  $('#guide-position').textContent = tour.step + ' of ' + count;
  $('#guide-progress').max = count;
  $('#guide-progress').value = tour.step;
  const target = $('#guide-location');
  const offer = tour.candidate && !tour.focus;
  target.textContent = (offer ? 'Select ' : '') + here.title;
  target.title = offer ? 'Select the suggested replacement (G)' : tour.issue || 'Return to ' + here.title + ' (G)';
  target.disabled = !!tour.issue && !offer;
  target.onclick = () => selectPassage(true, true);
  $('#guide-caution').hidden = !tour.issue;
  $('#guide-caution span').textContent = tour.issue;
  $('#previous-link').disabled = tour.step === 1;
  $('#next-link').disabled = tour.step === count;
  $('#previous-link').onclick = () => openPassage(tour.step - 1);
  $('#next-link').onclick = () => openPassage(tour.step + 1);
  updatePassageStatus();
  if (reveal) revealPassage();
  rememberGuide();
}

function renderGuideRevisions() {
  $('#guide-revision').hidden = false;
  const select = $('#guide-at');
  const options = tour.unavailable ? tour.later : [tour.base, ...tour.later];
  for (const sha of options) {
    const label = sha === tour.base ? 'Original' + (sha === head ? ' (HEAD)' : '') : sha === head ? 'HEAD' : '';
    const subject = commitSubject(sha, tour.subjects?.[sha]);
    const detail = options.length > 1 && subject ? ' · ' + subject : '';
    const option = new Option((label ? label + ' · ' : '') + shortSha(sha) + detail, sha);
    select.append(option);
  }
  select.disabled = options.length === 1;
  select.value = revision;
  select.title = select.selectedOptions[0].text;
  select.onchange = () => {
    if (pending) select.value = revision;
    else location.href = guideURL(tour.id, tour.step, select.value === tour.base ? '' : select.value);
  };
  $('#guide-original').hidden = tour.unavailable || revision === tour.base;
  if (tour.notice) {
    $('#guide-notice').hidden = false;
    $('#guide-notice').textContent = tour.notice;
  }
}

function renderTour() {
  sessionStorage.setItem(activeGuideKey, guideBookmarkKey(tour));
  renderGuideRevisions();
  $('#guide-caution').onclick = () => showSidebar(guideView);
  guideView.addEventListener('guideshow', () => {
    // A hidden article cannot scroll. Restore it after the drawer has opened.
    guideDocument.scrollTop = guideTop;
    if (revealOnOpen) revealPassage();
  });
  $('#all-guides').hidden = false;
  $('#delete-current-guide').hidden = false;
  $('#delete-current-guide').onclick = () => confirmGuideDelete(tour);
  guideDocument.hidden = false;
  if (tour.nodes[0]?.tag !== 'h1') guideDocument.append(element('h1', tour.title));
  renderProse(guideDocument, tour.nodes);
  $('#guide footer').hidden = false;
  document.addEventListener('reviewcounts', updatePassageStatus);
  const saved = guideBookmark(tour);
  const resume = saved.edition === tour.edition && saved.step === tour.step &&
    saved.top != null && (params.has('step') || position);
  if (resume) guideDocument.scrollTop = guideTop = saved.top;
  guideDocument.onscroll = () => { if (!guideView.hidden) guideTop = guideDocument.scrollTop; };
  showGuideStep(!resume && tour.step > 1);
  window.addEventListener('pagehide', rememberGuide);
  window.addEventListener('popstate', () => {
    const step = Number(new URLSearchParams(location.search).get('step') || 1);
    if (step !== tour.step) openPassage(step, false);
  });
  const savedRange = position?.url === location.href && position.guide;
  if (savedRange?.edition === tour.edition && savedRange.revision === revision) {
    // A mark in another tab can refresh this snapshot while the reader is
    // checking a different range. Keep that selection, including its direction.
    selectPassage(false, savedRange.accepted);
    if (position.line) {
      moveCursor(document.getElementById(position.line), false, document.getElementById(savedRange.anchor));
      cursor.querySelector('.number').focus({preventScroll: true});
    } else clearPassageSelection();
    reader.scrollTo(position.left, position.top);
  } else if (tour.issue || !location.hash) selectPassage(false);
}

renderGuideButtons();
if (inGuide && tour?.id) renderTour();
else if (inGuide) renderGuideLibrary();
if (guided || inGuide && !tour?.id || page.panel === 'session') sessionStorage.removeItem(activeGuideKey);
