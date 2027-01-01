// A comment is in this queue only if none of its lines match the working tree.
// Keep the queue separate from export and from the historical snapshot being read.
const verifyComments = document.querySelector('#verify-comments');
const comparison = document.querySelector('#comparison');
const comparisonFiles = document.querySelector('#comparison-files');
const comparisonTargets = document.querySelector('#comparison-targets');
const comparisonError = document.querySelector('#comparison-error');
const previousComment = document.querySelector('#previous-comment');
const nextComment = document.querySelector('#next-comment');
const resolveComparison = document.querySelector('#resolve-comparison');
let missingComments = [];
let reviewQueue = [];
let reviewingId;
let comparingOriginal = false;
let contextRequest;

function setMissingComments(items) {
  missingComments = items.slice().sort((a, b) => a.id - b.id);
  const remaining = items.filter(item => !item.resolved).length;
  verifyComments.hidden = !remaining;
  verifyComments.textContent = remaining + ' to verify';
  const option = scope.querySelector('[value=missing]');
  if (option) option.textContent = 'No surviving lines' + (items.length ? ' · ' + items.length : '');
}

verifyComments.onclick = () => {
  scope.value = 'missing';
  scope.onchange();
  commentList.querySelector('.compare-comment')?.focus();
};

function compareButton(id, original = false) {
  const button = document.createElement('button');
  button.className = 'compare-comment';
  button.textContent = original ? 'Original' : 'Compare';
  if (original) button.title = 'Compare the lines this comment was first written on';
  button.dataset.id = id;
  button.onclick = () => {
    // Keep the order stable as comments are resolved while the dialog is open.
    reviewQueue = original ? [id] : orderedMissing().map(comment => comment.id);
    openComparison(id, original);
  };
  return button;
}

function orderedMissing() {
  return missingComments.slice().sort((a, b) => Number(a.resolved) - Number(b.resolved));
}

function renderMissingComments() {
  const scroll = commentList.scrollTop;
  commentList.replaceChildren();
  if (!missingComments.length) commentList.textContent = 'No comments to verify.';
  let group;
  for (const comment of orderedMissing()) {
    if (group !== comment.resolved) {
      group = comment.resolved;
      const heading = document.createElement('h3');
      heading.textContent = group ? 'Resolved' : 'Pending';
      commentList.append(heading);
    }
    const row = document.createElement('article');
    row.dataset.id = comment.id;
    row.classList.toggle('resolved', comment.resolved);
    const file = document.createElement('strong');
    const path = comment.originalRanges
      ? locationLabel(comment.files[0], comment.originalRanges) : comment.files.join(', ');
    file.textContent = path;
    const text = document.createElement('div');
    text.textContent = comment.text;
    const actions = document.createElement('footer');
    const label = document.createElement('code');
    label.textContent = comment.revision.slice(0, 8) || 'Working tree';
    const status = document.createElement('button');
    status.textContent = comment.resolved ? 'Reopen' : 'Resolve';
    status.onclick = () => changeFlag(status, '/comments/status', {
      id: comment.id, resolved: !comment.resolved, original: comment.text
    });
    actions.append(label, compareButton(comment.id));
    appendLinkActions(actions, comment);
    actions.append(status);
    row.append(file, starButton(comment), text, actions);
    commentList.append(row);
  }
  commentList.scrollTop = scroll;
}

function comparisonPanel(data, original) {
  const panel = document.createElement('div');
  panel.className = original ? 'original' : 'updated';
  const heading = document.createElement('div');
  heading.className = 'excerpt-heading';
  const label = document.createElement('strong');
  label.textContent = original ? 'Commented lines' : data.revision ? 'After change' : 'Working tree';
  if (!original) label.title = 'Green highlights the changed block near the original lines.';
  heading.append(label);
  if (!original && !data.revision && data.line && data.blocks?.length && fileLinks.has(data.file)) {
    const jump = action('Link here…', () => pinComment(comparisonComment(reviewingId), data), 'pin-here');
    jump.title = 'Pin this comment and open the working file here to choose lines';
    heading.append(jump);
  }
  if (data.revision) {
    const hash = document.createElement('code');
    hash.textContent = data.revision.slice(0, 8);
    heading.append(hash);
  }
  panel.append(heading);
  if (data.file) {
    const link = document.createElement('a');
    const query = new URLSearchParams({file: data.file});
    if (data.revision) query.set('rev', data.revision);
    link.href = '?' + query + '#L' + (data.line || data.ranges?.[0]?.[0] || 1);
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = data.file + ' ↗';
    link.title = 'Open full file in a new tab';
    heading.append(link);
  }
  if (data.message) {
    const message = document.createElement('p');
    message.textContent = data.message;
    panel.append(message);
  }
  let range = 0;
  for (const [start, lines] of data.blocks || []) {
    const block = document.createElement('div');
    block.className = 'excerpt';
    lines.forEach((line, offset) => {
      const n = start + offset;
      const row = document.createElement('div');
      while (range < data.ranges.length && data.ranges[range][1] < n) range++;
      if (data.ranges[range]?.[0] <= n) row.className = 'highlight';
      const number = document.createElement('span');
      number.textContent = n;
      const code = document.createElement('code');
      code.textContent = line;
      row.append(number, code);
      block.append(row);
    });
    panel.append(block);
  }
  return panel;
}

function renderComparison(sections, target, expanded) {
  comparisonFiles.replaceChildren();
  for (const section of sections) {
    const pair = document.createElement('div');
    pair.className = 'comparison-pair';
    if (section.before) pair.append(comparisonPanel(section.before, true));
    if (section.message) {
      const message = document.createElement('p');
      message.textContent = section.file + ' · ' + section.message;
      pair.append(message);
    }
    if (section.after) pair.append(comparisonPanel(section.after, false));
    comparisonFiles.append(pair);
  }
  const changes = new Set(sections.flatMap(section => section.changes || []));
  const refocus = comparisonTargets.contains(document.activeElement);
  const toggling = document.activeElement.id === 'expand-context';
  comparisonTargets.replaceChildren();
  if (changes.size) {
    const label = document.createElement('strong');
    label.textContent = 'Compare with';
    comparisonTargets.append(label);
    for (const sha of ['', ...changes]) {
      const button = document.createElement('button');
      const node = document.getElementById('commit-' + sha);
      button.textContent = sha ? sha.slice(0, 8) + ' · ' + (node?.dataset.message || 'Changed lines') : 'Working tree';
      button.title = sha ? 'Commit that changed the original lines · ' + button.textContent : button.textContent;
      button.setAttribute('aria-pressed', String(sha === target));
      button.onclick = () => loadComparison(sha, expanded);
      comparisonTargets.append(button);
      if (refocus && !toggling && sha === target) button.focus({preventScroll: true});
    }
  }
  if (expanded || sections.some(s => s.before?.truncated || s.after?.truncated)) {
    const button = document.createElement('button');
    button.id = 'expand-context';
    button.textContent = expanded ? 'Less context' : 'More context';
    button.title = 'Show ' + (expanded ? 2 : 20) + ' lines around each change';
    button.onclick = () => loadComparison(target, !expanded);
    comparisonTargets.append(button);
    if (toggling) button.focus({preventScroll: true});
  }
}

async function loadComparison(target = '', expanded = false) {
  contextRequest?.abort();
  contextRequest = new AbortController();
  const {signal} = contextRequest;
  comparisonFiles.textContent = 'Loading original lines…';
  comparisonError.textContent = '';
  try {
    const query = new URLSearchParams({id: reviewingId, compare: target});
    if (comparingOriginal) query.set('original', '1');
    if (expanded) query.set('more', '1');
    const response = await fetch('/comments/context?' + query, {signal});
    if (!response.ok) throw new Error();
    const sections = await response.json();
    if (!signal.aborted) renderComparison(sections, target, expanded);
  } catch {
    if (!signal.aborted) comparisonFiles.textContent = 'Could not load this comment’s history. Refresh to try again.';
  }
}

function updateComparisonStatus(comment) {
  document.querySelector('#comparison-text').textContent = comment.text;
  comparison.classList.toggle('can-link', canLink(comment));
  document.querySelector('#comparison-status').classList.toggle('resolved', comment.resolved);
  document.querySelector('#comparison-status').textContent = comment.resolved ? 'Resolved' : 'Pending';
  resolveComparison.textContent = comment.resolved ? 'Reopen' : 'Resolve';
  resolveComparison.disabled = false;
  const actions = $('#comparison-actions');
  actions.replaceChildren(starButton(comment));
  if (comment.relinked && missingComments.some(item => item.id === comment.id)) {
    actions.append(action(comparingOriginal ? 'Current links' : 'Original lines',
      () => openComparison(comment.id, !comparingOriginal)));
  }
  if (canLink(comment)) actions.append(linkButton(comment));
}

function comparisonComment(id) {
  return missingComments.find(item => item.id === id) || comments.find(item => item.id === id);
}

function openComparison(id, original = false) {
  const comment = comparisonComment(id);
  if (!comment) return;
  reviewingId = id;
  comparingOriginal = original;
  const index = reviewQueue.indexOf(id);
  previousComment.disabled = index === 0;
  nextComment.disabled = index === reviewQueue.length - 1;
  document.querySelector('#comparison-position').textContent = (index + 1) + ' of ' + reviewQueue.length;
  document.querySelector('#comparison-title').textContent =
    (original ? 'Original lines · #' : 'Review comment #') + id;
  for (const item of [previousComment, nextComment, $('#comparison-position')]) {
    item.hidden = reviewQueue.length < 2;
  }
  updateComparisonStatus(comment);
  comparisonTargets.replaceChildren();
  document.querySelector('#comparison-body').scrollTop = 0;
  if (!comparison.open) comparison.showModal();
  if (!comparison.contains(document.activeElement)) document.querySelector('#close-comparison').focus();
  loadComparison();
}

resolveComparison.onclick = async () => {
  const comment = comparisonComment(reviewingId);
  if (!comment) return;
  resolveComparison.disabled = true;
  comparisonError.textContent = '';
  try {
    await saveComment('/comments/status', {
      id: comment.id, resolved: !comment.resolved, original: comment.text
    });
    if (comment.id !== reviewingId || !comparison.open) return;
    const updated = comparisonComment(reviewingId);
    if (!updated) comparison.close();
    else {
      updateComparisonStatus(updated);
      if (!comparison.contains(document.activeElement)) resolveComparison.focus();
    }
  } catch (error) {
    if (comment.id !== reviewingId || !comparison.open) return;
    comparisonError.textContent = error.message;
    resolveComparison.disabled = false;
    resolveComparison.focus();
  }
};

previousComment.onclick = () => openComparison(reviewQueue[reviewQueue.indexOf(reviewingId) - 1]);
nextComment.onclick = () => openComparison(reviewQueue[reviewQueue.indexOf(reviewingId) + 1]);
comparison.onkeydown = event => {
  if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') event.preventDefault();
  if (event.key === 'ArrowLeft') previousComment.click();
  if (event.key === 'ArrowRight') nextComment.click();
};
document.querySelector('#close-comparison').onclick = () => comparison.close();
comparison.onclose = () => {
  contextRequest?.abort();
  if (commentView.hidden) return;
  commentList.querySelector(`.compare-comment[data-id="${reviewingId}"]`)?.focus();
};
