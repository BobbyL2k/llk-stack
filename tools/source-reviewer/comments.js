// Comments use the same active file tree and blame scan as review counts.
const scope = document.querySelector('#scope');
const commentList = document.querySelector('#comment-list');
const exportButton = document.querySelector('#export');
const compose = document.querySelector('#compose');
const draft = compose.querySelector('textarea');
const addButton = document.querySelector('#add-comment');
const preview = document.querySelector('#export-preview');
const output = preview.querySelector('textarea');
const warning = document.querySelector('#historical-warning');
let comments = [];
let scoped = [];
let repositoryPrefix = '';
const choices = document.querySelector('#comment-choices');
const overlapping = document.querySelector('#overlapping');
let targetLines;
let editing;
let fromSidebar;
let commentWrites = 0;
const omitted = new Set();
const includedOutside = new Set();
const showImportant = document.querySelector('#show-important');
showImportant.checked = localStorage.getItem('review.showImportant') !== 'false';
showImportant.onchange = () => {
  localStorage.setItem('review.showImportant', showImportant.checked);
  includedOutside.clear();
  renderComments();
};

if (revision) {
  scope.querySelector('[value=missing]').remove();
  warning.hidden = false;
  warning.textContent = 'At ' + revision.slice(0, 8) + ' · Line numbers may differ from the working tree.';
} else {
  scope.querySelector('[value=revision]').remove();
}
scope.value = sessionStorage.getItem('review.scope') || 'all';
if (!scope.value) scope.value = 'all';
scope.onchange = () => {
  sessionStorage.setItem('review.scope', scope.value);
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
  const version = comment.savedRevision?.slice(0, 8) || 'working tree';
  return locationLabel(path, comment.savedRanges) + ' · Saved in ' + version + ' · No matching lines';
}

function inScope(comment) {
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
  document.querySelector('#selected-count').textContent = count + ' selected';
  document.querySelector('#select-all').disabled = !scoped.some(c => !c.resolved && !isSelected(c));
  document.querySelector('#select-none').disabled = !count;
  exportButton.disabled = !count || commentWrites > 0;
}

function showComments(items, prefix, missing = []) {
  setMissingComments(missing);
  comments = (items || []).filter(item => item.savedRanges || fileLinks.has(item.file));
  repositoryPrefix = prefix || '';
  for (const line of source.querySelectorAll('.commented')) line.classList.remove('commented');
  for (const comment of comments) {
    if (comment.file !== current?.title || comment.resolved) continue;
    for (const [first, last] of comment.ranges) {
      for (let n = first; n <= last; n++) document.getElementById('L' + n)?.classList.add('commented');
    }
  }
  renderComments();
  if (!items) commentList.textContent = 'Couldn’t load comments. Refresh to try again.';
}

function renderComments() {
  const reviewing = scope.value === 'missing';
  commentView.classList.toggle('reviewing', reviewing);
  document.querySelector('#missing-description').hidden = !reviewing;
  if (reviewing) {
    scoped = [];
    renderMissingComments();
    return;
  }
  const byLocation = (a, b) => a.file.localeCompare(b.file) ||
    (a.ranges[0] || a.savedRanges[0])[0] - (b.ranges[0] || b.savedRanges[0])[0] || a.id - b.id;
  const active = comments.filter(inScope).sort(byLocation);
  const outside = comments.filter(c => c.important && !inScope(c)).sort(byLocation);
  scoped = showImportant.checked ? active.concat(outside) : active;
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
    row.classList.toggle('resolved', comment.resolved);
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.checked = isSelected(comment);
    check.disabled = comment.resolved;
    const link = document.createElement(comment.ranges.length ? 'a' : 'span');
    link.textContent = commentLocation(comment);
    if (comment.ranges.length) link.href = fileLinks.get(comment.file).href + '#L' + comment.ranges[0][0];
    check.setAttribute('aria-label', 'Select ' + link.textContent);
    check.onchange = () => {
      setSelected(comment, check.checked);
      updateSelection();
    };
    const text = document.createElement('div');
    text.textContent = comment.text;
    const edit = document.createElement('button');
    edit.className = 'edit-comment';
    edit.textContent = 'Edit';
    edit.dataset.id = comment.id;
    edit.onclick = () => openEditor(comment, true);
    const star = document.createElement('button');
    star.className = 'star';
    star.setAttribute('aria-label', 'Important');
    star.setAttribute('aria-pressed', String(comment.important));
    star.title = comment.important ? 'Remove importance' : 'Mark important';
    star.textContent = comment.important ? '★' : '☆';
    star.onclick = () => changeFlag(star, '/comments/important', {
      id: comment.id, file: comment.file, important: !comment.important
    });
    const status = document.createElement('button');
    status.textContent = comment.resolved ? 'Resolved · Reopen' : 'Resolve';
    status.onclick = () => changeFlag(status, '/comments/status', {
      id: comment.id, resolved: !comment.resolved, original: comment.text
    });
    const actions = document.createElement('footer');
    const remove = document.createElement('button');
    remove.textContent = 'Delete';
    remove.className = 'delete';
    remove.onclick = () => confirmDelete(comment);
    if (!comment.ranges.length && missingComments.some(item => item.id === comment.id)) {
      actions.append(compareButton(comment.id));
    }
    actions.append(edit, status, remove);
    row.append(check, link, star, text, actions);
    commentList.append(row);
  }
  commentList.scrollTop = scroll;
  updateSelection();
}

async function changeFlag(button, url, body) {
  button.disabled = true;
  try {
    await saveComment(url, body);
    const row = commentList.querySelector(`.edit-comment[data-id="${body.id}"]`)?.closest('article');
    if (button.classList.contains('star')) row?.querySelector('.star').focus({preventScroll: true});
  } catch (error) {
    button.disabled = false;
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
  deletion.querySelector('code').textContent = commentLocation(comment);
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
      if (url === '/comments/status') throw new Error('Comment changed. Refresh and review it again.');
      if (url === '/comments/delete') throw new Error('Comment changed or already deleted. Refresh and try again.');
      if (body.original) throw new Error('This comment changed. Copy your draft and refresh before retrying.');
      throw new Error(body.id ? 'Comment unavailable. Refresh to try again.'
        : 'The source changed. Copy your draft and refresh before retrying.');
    }
    if (!response.ok) throw new Error('Could not save the comment. Try again.');
    marks = (await response.json()).marks;
    if (body.resolved === false) omitted.delete(body.id);
    if (body.resolved || body.important === false) includedOutside.delete(body.id);
    await loadCounts();
  } finally {
    pending--;
    commentWrites--;
    updateSelection();
  }
}

async function startComment() {
  const selection = window.getSelection();
  const range = !selection.isCollapsed && selection.getRangeAt(0);
  let lines = range && range.intersectsNode(source) ? [...selectedTextLines(range)] : [];
  if (!lines.length) lines = [...source.querySelectorAll('.selected, .cursor')];
  if (!lines.length && cursor) lines = [cursor];
  if (!lines.length) return;
  const first = Number(lines[0].id.slice(1));
  const last = Number(lines.at(-1).id.slice(1));
  await commentsReady;
  if (choices.open || compose.open) return;
  targetLines = {file: current.title, first, last};
  const matches = comments.filter(comment => comment.file === current.title &&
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
    ? commentLocation(editing)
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
    if (!editing && scope.value === 'missing') {
      scope.value = 'all';
      scope.onchange();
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
  if (!cursor || event.isComposing || event.altKey || event.metaKey || event.shiftKey ||
      event.target.closest('dialog, input, textarea, select, [contenteditable]')) return;
  if (event.ctrlKey && event.key.toLowerCase() === 'a') {
    event.preventDefault();
    if (event.repeat) return;
    window.getSelection().removeAllRanges();
    for (const line of source.children) line.classList.add('selected');
    moveCursor(source.lastElementChild, true);
    cursor.querySelector('.number').scrollIntoView({block: 'nearest'});
  } else if (!event.ctrlKey && event.key === 'c' && !event.repeat) {
    event.preventDefault();
    startComment();
  }
});

exportButton.onclick = () => {
  if (commentWrites) return;
  const context = revision ? 'Commit ' + revision + ' (historical line numbers)' : 'Working tree';
  const entries = selectedComments().map(comment =>
    commentLocation(comment, repositoryPrefix) + '\n' + comment.text
  );
  output.value = [context, ...entries].join('\n\n');
  preview.querySelector('[role=status]').textContent = '';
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

const commentsReady = loadCounts(true);
