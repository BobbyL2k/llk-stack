// Comments use the same active file tree and blame scan as review counts.
const scope = document.querySelector('#scope');
const commentList = document.querySelector('#comment-list');
const exportButton = document.querySelector('#export');
const compose = document.querySelector('#compose');
const draft = compose.querySelector('textarea');
const addButton = document.querySelector('#add-comment');
const preview = document.querySelector('#export-preview');
const output = preview.querySelector('textarea');
let comments = [];
let scoped = [];
let repositoryPrefix = page.prefix;
const choices = document.querySelector('#comment-choices');
const overlapping = document.querySelector('#overlapping');
let targetLines;
let editing;
let fromSidebar;
let commentWrites = 0;
const showImportant = document.querySelector('#show-important');
showImportant.checked = localStorage.getItem('review.showImportant') !== 'false';
showImportant.onchange = () => {
  localStorage.setItem('review.showImportant', showImportant.checked);
  includedOutside.clear();
  renderComments();
};

if (revision) {
  scope.querySelector('[value=missing]').remove();
  for (const warning of document.querySelectorAll('.historical-warning')) {
    warning.textContent = 'At ' + revision.slice(0, 8) + ' · Line numbers may differ from the working tree.';
    warning.hidden = false;
  }
} else {
  scope.querySelector('[value=revision]').remove();
}
scope.value = params.get('scope') || sessionStorage.getItem('review.scope') || 'all';
if (!scope.value) scope.value = 'all';

// Following a comment to another file can reload the whole page. Carry only
// explicit checkbox choices across that navigation, and only in the same scope.
const selectionKey = 'source-reviewer.' + page.workspace + '.exportSelection';
const selectionScope = () => [revision, scope.value, scope.value === 'file' ? current?.title : ''].join(':');
const previousSelection = JSON.parse(sessionStorage.getItem(selectionKey));
sessionStorage.removeItem(selectionKey);
const restoreSelection = previousSelection?.scope === selectionScope();
const omitted = new Set(restoreSelection ? previousSelection.omitted : []);
const includedOutside = new Set(restoreSelection ? previousSelection.included : []);
window.addEventListener('pagehide', () => {
  if (guided || !(omitted.size || includedOutside.size)) return;
  sessionStorage.setItem(selectionKey, JSON.stringify({
    scope: selectionScope(), omitted: [...omitted], included: [...includedOutside]
  }));
});

scope.onchange = () => {
  sessionStorage.setItem('review.scope', scope.value);
  if (params.has('scope')) {
    const url = new URL(location.href);
    url.searchParams.set('scope', scope.value);
    history.replaceState(null, '', url);
  }
  commentList.scrollTop = 0;
  omitted.clear();
  includedOutside.clear();
  renderComments();
};

function locationLabel(path, ranges) {
  return path + ':' + ranges.map(([start, end]) => start === end ? start : start + '-' + end).join(', ');
}

function commentLocation(comment, prefix = '') {
  const path = prefix + comment.file;
  if (comment.ranges.length) return locationLabel(path, comment.ranges);
  if (comment.unlinked) return path + ' · Unlinked';
  if (!comment.savedRanges?.length) return path + ' · No matching lines';
  const version = comment.savedRevision?.slice(0, 8) || 'working tree';
  return locationLabel(path, comment.savedRanges) + ' · Saved in ' + version + ' · No matching lines';
}

function inScope(comment) {
  if (scope.value === 'important') return comment.important && !comment.resolved;
  if (!comment.ranges.length) return false;
  if (scope.value === 'file') return comment.file === current?.title;
  if (scope.value === 'revision') return comment.revision === revision;
  return true;
}

function isSelected(comment) {
  return !comment.resolved && (inScope(comment) ? !omitted.has(comment.id) : includedOutside.has(comment.id));
}

function setSelected(comment, selected) {
  if (inScope(comment)) {
    if (selected) omitted.delete(comment.id);
    else omitted.add(comment.id);
  } else if (selected) includedOutside.add(comment.id);
  else includedOutside.delete(comment.id);
}

function selectedComments() {
  return scoped.filter(isSelected);
}

function updateSelection() {
  const count = selectedComments().length;
  document.querySelector('#selected-count').textContent = count + ' for export';
  document.querySelector('#select-all').disabled = !scoped.some(c => !c.resolved && !isSelected(c));
  document.querySelector('#select-none').disabled = !count;
  exportButton.disabled = !count || commentWrites > 0;
}

function showComments(items, prefix, missing = []) {
  setMissingComments(missing);
  setNoteCount(new Set([...(items || []), ...missing].filter(item => !item.resolved).map(item => item.id)).size);
  comments = (items || []).filter(item => item.savedRanges || fileLinks.has(item.file));
  const important = new Set(comments.filter(c => c.important && !c.resolved).map(c => c.id));
  scope.querySelector('[value=important]').textContent = 'Important · pending (' + important.size + ')';
  repositoryPrefix = prefix || '';
  for (const line of source.querySelectorAll('.commented')) line.classList.remove('commented');
  for (const comment of comments) {
    if (comment.file !== current?.title || comment.resolved) continue;
    for (const [first, last] of comment.ranges) {
      for (let n = first; n <= last; n++) document.getElementById('L' + n)?.classList.add('commented');
    }
  }
  renderComments();
  if (items) syncPinnedComment();
  if (!items) commentList.textContent = 'Couldn’t load comments. Refresh to try again.';
}

// The blame scan emits a record per file. Selection, export and actions belong
// to the comment as a whole, even when several files share it.
function groupLocations(items) {
  const grouped = new Map();
  for (const item of items) {
    if (!grouped.has(item.id)) grouped.set(item.id, {...item, locations: []});
    grouped.get(item.id).locations.push(item);
  }
  return [...grouped.values()];
}

function byLocation(a, b) {
  const start = c => c.ranges[0]?.[0] ?? c.savedRanges?.[0]?.[0] ?? 0;
  return a.file.localeCompare(b.file) || start(a) - start(b) || a.id - b.id;
}

function locationList(comment, prefix = '') {
  if (comment.unlinked && comment.files) return comment.files.join(', ') + ' · Unlinked';
  if (comment.files) return comment.files.map(file => prefix + file).join(', ') + ' · No matching lines';
  return (comment.locations || [comment]).map(item => commentLocation(item, prefix)).join('\n');
}

function starButton(comment) {
  const star = action(comment.important ? '★' : '☆', () => changeFlag(star, '/comments/important', {
    id: comment.id, file: comment.file, important: !comment.important, missing: !!comment.files
  }), 'star');
  star.setAttribute('aria-label', 'Important');
  star.setAttribute('aria-pressed', String(comment.important));
  star.title = comment.important ? 'Remove importance' : 'Mark important';
  return star;
}

function renderComments() {
  const reviewing = scope.value === 'missing';
  showImportant.closest('label').hidden = scope.value === 'important';
  commentView.classList.toggle('reviewing', reviewing);
  document.querySelector('#missing-description').hidden = !reviewing;
  if (reviewing) {
    scoped = [];
    renderMissingComments();
    return;
  }
  const active = groupLocations(comments.filter(inScope).sort(byLocation));
  const ids = new Set(active.map(c => c.id));
  const outside = showImportant.checked && scope.value !== 'important'
    ? groupLocations(comments.filter(c => c.important && !ids.has(c.id)).sort(byLocation)) : [];
  scoped = active.concat(outside);
  const scroll = commentList.scrollTop;
  commentList.replaceChildren();
  if (!scoped.length) commentList.textContent = 'No comments in this scope.';
  for (const comment of scoped) {
    if (comment === outside[0]) {
      const heading = document.createElement('h3');
      heading.textContent = 'Outside scope · ' + outside.length;
      commentList.append(heading);
    }
    const row = document.createElement('article');
    row.dataset.id = comment.id;
    row.classList.toggle('resolved', comment.resolved);
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.checked = isSelected(comment);
    check.disabled = comment.resolved;
    const locations = element('span', null, 'locations');
    for (const item of comment.locations) {
      if (!item.ranges.length) locations.append(element('span', commentLocation(item)));
      for (const range of item.ranges) locations.append(commentLocationLink(item, range));
    }
    check.title = 'Include in export';
    check.setAttribute('aria-label', 'Include in export: ' + locationList(comment));
    check.onchange = () => {
      setSelected(comment, check.checked);
      updateSelection();
    };
    const text = document.createElement('div');
    text.textContent = comment.text;
    row.append(check, locations, starButton(comment), text, commentActions(comment));
    commentList.append(row);
  }
  commentList.scrollTop = scroll;
  updateSelection();
}

function commentActions(comment) {
  const actions = element('footer');
  if (comment.files || (!comment.ranges.length && missingComments.some(item => item.id === comment.id))) {
    actions.append(compareButton(comment.id));
  }
  appendLinkActions(actions, comment);
  const edit = action('Edit', () => openEditor(comment, true), 'edit-comment');
  edit.dataset.id = comment.id;
  const reopen = comment.files ? 'Reopen' : 'Resolved · Reopen';
  const status = action(comment.resolved ? reopen : 'Resolve', () => changeFlag(status, '/comments/status', {
    id: comment.id, resolved: !comment.resolved, original: comment.text
  }));
  actions.append(edit, status, action('Delete', () => confirmDelete(comment), 'delete'));
  return actions;
}

async function changeFlag(button, url, body) {
  button.disabled = true;
  const inDialog = comparison.contains(button);
  try {
    await saveComment(url, body);
    if (inDialog && comparison.open && reviewingId === body.id) {
      comparisonError.textContent = '';
      const comment = comparisonComment(body.id);
      if (comment) {
        updateComparisonStatus(comment);
        $('#comparison-actions .star').focus({preventScroll: true});
      } else comparison.close();
      return;
    }
    if (!inDialog && button.classList.contains('star')) {
      const card = commentList.querySelector(`article[data-id="${body.id}"]`);
      card?.querySelector('.star').focus({preventScroll: true});
    }
  } catch (error) {
    button.disabled = false;
    if (inDialog && comparison.open) {
      comparisonError.textContent = error.message;
      return;
    }
    notice.textContent = error.message;
    notice.hidden = false;
  }
}

const deletion = document.querySelector('#delete-comment');
const cancelDelete = document.querySelector('#cancel-delete');
const deleteButton = document.querySelector('#confirm-delete');
cancelDelete.onclick = () => deletion.close();
deletion.oncancel = event => {
  if (deleteButton.disabled) event.preventDefault();
};

function confirmDelete(comment) {
  deletion.querySelector('code').textContent = locationList(comment);
  deletion.querySelector('blockquote').textContent = comment.text;
  const errorMessage = deletion.querySelector('[role=alert]');
  errorMessage.textContent = '';
  deleteButton.onclick = async () => {
    deleteButton.disabled = cancelDelete.disabled = true;
    try {
      await saveComment('/comments/delete', {id: comment.id, original: comment.text});
      omitted.delete(comment.id);
      deletion.close();
      (commentList.querySelector('.edit-comment') || commentButton).focus();
    } catch (error) {
      errorMessage.textContent = error.message;
    } finally {
      deleteButton.disabled = cancelDelete.disabled = false;
    }
  };
  deletion.showModal();
}

document.querySelector('#select-all').onclick = () => {
  for (const comment of scoped) if (!comment.resolved) setSelected(comment, true);
  renderComments();
};
document.querySelector('#select-none').onclick = () => {
  for (const comment of scoped) if (!comment.resolved) setSelected(comment, false);
  renderComments();
};

async function saveComment(url, body) {
  pending++;
  commentWrites++;
  updateSelection();
  notice.hidden = true;
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...body, rev: revision, version: document.body.dataset.version})
    });
    if (response.status === 409) {
      if (url === '/comments/link') {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.error || 'The comment or source changed. Refresh and check the selection again.');
      }
      if (url === '/comments/status') throw new Error('Comment changed. Refresh and review it again.');
      if (url === '/comments/delete') throw new Error('Comment changed or already deleted. Refresh and try again.');
      if (body.original) throw new Error('This comment changed. Copy your draft and refresh before retrying.');
      throw new Error(body.id ? 'Comment unavailable. Refresh to try again.'
        : 'The source changed. Copy your draft and refresh before retrying.');
    }
    if (!response.ok) throw new Error('Could not save the comment. Try again.');
    acceptVersion(await response.json());
    if (body.resolved === false) omitted.delete(body.id);
    if (body.resolved || body.important === false) includedOutside.delete(body.id);
    if (guided) {
      try {
        await queueCommentSaved();
      } catch {
        feedback('Comment saved. Refresh to show the latest comments.', true);
      }
    } else await loadCounts();
  } finally {
    pending--;
    commentWrites--;
    updateSelection();
  }
}

function commentSelection(explicit = false) {
  if (reader.hidden || !current) return null;
  const selection = window.getSelection();
  const range = !selection.isCollapsed && selection.getRangeAt(0);
  let lines = range && range.intersectsNode(source) ? [...selectedTextLines(range)] : [];
  if (!lines.length && explicit && !cursorActive) return null;
  if (!lines.length) lines = [...source.querySelectorAll('.selected, .cursor')];
  if (!lines.length && cursor) lines = [cursor];
  if (!lines.length) return null;
  const first = Number(lines[0].id.slice(1));
  const last = Number(lines.at(-1).id.slice(1));
  return {file: current.title, first, last};
}

async function startComment() {
  if (pending) return;
  const target = commentSelection(inGuide);
  if (!target) {
    if (inGuide) feedback('Select the lines you want to comment on.');
    return;
  }
  const {file, first, last} = target;
  await commentsReady;
  if (choices.open || compose.open) return;
  targetLines = target;
  const matches = comments.filter(comment => comment.file === file &&
    comment.ranges.some(([start, end]) => start <= last && end >= first));
  if (!matches.length) return openEditor();
  overlapping.replaceChildren();
  for (const comment of matches) {
    const button = document.createElement('button');
    const label = document.createElement('strong');
    label.textContent = commentLocation(comment) + (comment.resolved ? ' · Resolved' : '');
    const snippet = document.createElement('span');
    snippet.textContent = comment.text;
    button.append(label, snippet);
    button.onclick = () => openEditor(comment);
    overlapping.append(button);
  }
  choices.showModal();
  overlapping.firstElementChild.focus();
}

function openEditor(comment = null, sidebar = false) {
  fromSidebar = sidebar;
  choices.close();
  editing = comment;
  compose.querySelector('h2').textContent = editing ? 'Edit comment' : 'Add comment';
  compose.querySelector('[type=submit]').textContent = editing ? 'Save changes' : 'Save comment';
  compose.querySelector('code').textContent = editing
    ? locationList(editing)
    : locationLabel(targetLines.file, [[targetLines.first, targetLines.last]]);
  compose.querySelector('[role=alert]').textContent = '';
  draft.value = editing?.text || '';
  compose.showModal();
  draft.focus();
  draft.setSelectionRange(draft.value.length, draft.value.length);
}

document.querySelector('#cancel-choice').onclick = () => choices.close();
document.querySelector('#new-comment').onclick = () => openEditor();
choices.onkeydown = event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
  if (event.key.toLowerCase() === 'a') {
    event.preventDefault();
    openEditor();
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    const buttons = [...overlapping.children];
    const currentIndex = buttons.indexOf(document.activeElement);
    const step = event.key === 'ArrowDown' ? 1 : -1;
    buttons[(currentIndex + step + buttons.length) % buttons.length].focus();
  }
};

addButton.disabled = !cursor;
addButton.onpointerdown = event => event.preventDefault();
addButton.onclick = startComment;
compose.querySelector('[type=button]').onclick = () => compose.close();
compose.oncancel = event => {
  if (draft.readOnly) event.preventDefault();
};
draft.onkeydown = event => {
  if (event.ctrlKey && event.key === 'Enter') {
    event.preventDefault();
    draft.form.requestSubmit();
  }
};
draft.form.onsubmit = async event => {
  event.preventDefault();
  const submit = compose.querySelector('[type=submit]');
  if (submit.disabled || !draft.value.trim()) return;
  submit.disabled = true;
  draft.readOnly = true;
  compose.querySelector('[type=button]').disabled = true;
  try {
    if (editing) {
      await saveComment('/comments/edit', {id: editing.id, original: editing.text, text: draft.value});
    } else {
      await saveComment('/comments', {...targetLines, text: draft.value});
    }
    compose.close();
    if (!editing && ['missing', 'important'].includes(scope.value)) {
      scope.value = 'all';
      if (guided) sessionStorage.setItem('review.scope', 'all');
      else scope.onchange();
    }
    if (guided) {
      feedback(editing ? 'Comment updated' : 'Comment saved');
      return;
    }
    showSidebar(commentView);
    if (fromSidebar) {
      commentList.querySelector(`.edit-comment[data-id="${editing.id}"]`)?.focus();
    } else if (aside.contains(document.activeElement)) {
      document.activeElement.blur();
    }
  } catch (error) {
    compose.querySelector('[role=alert]').textContent = error.message;
  } finally {
    submit.disabled = false;
    draft.readOnly = false;
    compose.querySelector('[type=button]').disabled = false;
  }
};

document.addEventListener('keydown', event => {
  if (!cursor || reader.hidden || event.isComposing || event.altKey || event.metaKey || event.shiftKey ||
      event.target.closest('dialog, input, textarea, select, [contenteditable]')) return;
  if (event.ctrlKey && event.key.toLowerCase() === 'a') {
    event.preventDefault();
    if (event.repeat) return;
    window.getSelection().removeAllRanges();
    const lines = source.querySelectorAll('.line:not([hidden])');
    for (const line of lines) line.classList.add('selected');
    moveCursor(lines[lines.length - 1], true);
    cursor.querySelector('.number').scrollIntoView({block: 'nearest'});
  } else if (!event.ctrlKey && event.key === 'c' && !event.repeat) {
    event.preventDefault();
    startComment();
  }
});

// The scope and checkboxes pick comments. Only the export controls decide
// which of those comments' locations to include in the handoff.
const exportLinksKey = 'source-reviewer.' + page.workspace + '.exportLinks';
let exportLinks = sessionStorage.getItem(exportLinksKey) === 'all' ? 'all' : 'scope';
const linkOptions = preview.querySelectorAll('.export-links button');

for (const button of linkOptions) {
  button.onclick = () => {
    exportLinks = button.dataset.links;
    sessionStorage.setItem(exportLinksKey, exportLinks);
    renderExport();
    output.select();
  };
}

function renderExport() {
  for (const button of linkOptions) {
    button.setAttribute('aria-pressed', String(button.dataset.links === exportLinks));
  }
  const context = revision ? 'Commit ' + revision + ' (historical line numbers)' : 'Working tree';
  const selected = selectedComments();
  const locations = new Map(selected.map(comment => [comment.id, []]));
  for (const item of comments) {
    if (exportLinks === 'all' || inScope(item)) locations.get(item.id)?.push(item);
  }
  const entries = selected.map(comment => {
    const items = locations.get(comment.id).sort(byLocation);
    const paths = items.map(item => commentLocation(item, repositoryPrefix));
    // A manually checked outside-scope comment can have no in-scope lines.
    return [...paths, comment.text].join('\n');
  });
  output.value = [context, ...entries].join('\n\n');
  preview.querySelector('[role=status]').textContent = '';
}

exportButton.onclick = () => {
  if (commentWrites) return;
  renderExport();
  preview.showModal();
  output.select();
};
document.querySelector('#close-export').onclick = () => preview.close();
document.querySelector('#copy-comments').onclick = async () => {
  const status = preview.querySelector('[role=status]');
  try {
    await navigator.clipboard.writeText(output.value);
    status.textContent = 'Copied';
  } catch {
    output.select();
    status.textContent = 'Press Ctrl+C to copy';
  }
};
