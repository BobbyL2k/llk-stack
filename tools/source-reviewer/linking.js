// A pin belongs to this tab. Only the ID follows the reviewer across pages.
// Always load the current text and active links before offering a write.
const pinKey = 'source-reviewer.' + page.workspace + '.pinnedComment';
const linkBar = $('#link-bar');
const replaceDialog = $('#replace-dialog');
let pinnedComment = null;
let linking = false;

function canLink(comment) {
  return !guided && !revision && !comment.resolved;
}

function pinComment(comment, locationHint) {
  if (!comment || !canLink(comment)) return;
  const fromComparison = comparison.open;
  if (fromComparison) comparison.close();
  sessionStorage.setItem(pinKey, comment.id);
  syncPinnedComment();
  if (locationHint) {
    const {file, line} = locationHint;
    if (file !== current?.title) {
      location.href = fileLinks.get(file).href + '#L' + line;
      return;
    }
    showSidebar(narrow.matches ? null : files);
    moveCursor(document.getElementById('L' + line));
    cursor?.querySelector('.number').focus({preventScroll: true});
    cursor?.scrollIntoView({block: 'center'});
    return;
  }
  if (fromComparison) {
    showSidebar(files);
    input.focus();
    input.select();
  }
}

function unpinComment() {
  sessionStorage.removeItem(pinKey);
  syncPinnedComment();
}

function updateLinkButton(button) {
  const active = Number(button.dataset.id) === pinnedComment?.id;
  button.setAttribute('aria-pressed', String(active));
  button.textContent = active ? 'Deselect' : 'Link lines';
  button.title = active ? 'Stop linking without changing any links' : 'Select this comment to link or unlink lines';
}

function linkButton(comment) {
  const button = action('', () => {
    if (comment.id === pinnedComment?.id) unpinComment();
    else pinComment(comment);
  }, 'link-lines');
  button.dataset.id = comment.id;
  button.onpointerdown = event => {
    if (!window.getSelection().isCollapsed) event.preventDefault();
  };
  updateLinkButton(button);
  return button;
}

function commentLocationLink(comment, [first, last]) {
  const link = element('a', comment.file);
  link.append(element('span', locationLabel('', [[first, last]])));
  const url = new URL(fileLinks.get(comment.file).href);
  url.searchParams.set('view', 'comments');
  url.searchParams.set('scope', scope.value);
  url.hash = 'L' + first + (first === last ? '' : '-L' + last);
  link.href = url;
  if (canLink(comment)) link.title = 'Select this comment and jump to these lines (Shift+L to unlink)';
  link.onclick = event => {
    if (event.button || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (canLink(comment)) pinComment(comment);
    else if (pinnedComment) unpinComment();
    if (comment.file !== current?.title) return;
    event.preventDefault();
    if (narrow.matches) showSidebar(null);
    // Keep the current scope, export checkboxes and scroll position in the list.
    if (location.hash !== url.hash) history.pushState(null, '', url.hash);
    followLink();
  };
  return link;
}

function appendLinkActions(actions, comment) {
  if (comment.relinked && !comment.unlinked && !revision) actions.append(compareButton(comment.id, true));
  if (canLink(comment)) actions.append(linkButton(comment));
}

function commentWithLinks(id) {
  const matches = comments.filter(c => c.id === id && canLink(c));
  if (matches.length) return groupLocations(matches)[0];
  // Unstarred comments without surviving lines only appear in verification.
  const lost = missingComments.find(c => c.id === id && canLink(c));
  return lost && {...lost, locations: []};
}

function syncPinnedComment() {
  if (guided || revision) return;
  const id = Number(sessionStorage.getItem(pinKey));
  pinnedComment = commentWithLinks(id);
  for (const button of document.querySelectorAll('.link-lines')) updateLinkButton(button);
  for (const row of source.querySelectorAll('.linked-to-pin')) row.classList.remove('linked-to-pin');
  linkBar.hidden = !pinnedComment;
  if (!pinnedComment) {
    sessionStorage.removeItem(pinKey);
    return;
  }
  const here = pinnedComment.locations.find(item => item.file === current?.title);
  for (const [first, last] of here?.ranges || []) {
    for (let n = first; n <= last; n++) document.getElementById('L' + n)?.classList.add('linked-to-pin');
  }
  $('#inspect-pin b').textContent = (pinnedComment.important ? '★ ' : '') + '#' + id;
  $('#inspect-pin b').classList.toggle('important', pinnedComment.important);
  $('#inspect-pin span').textContent = pinnedComment.text;
  $('#inspect-pin').title = 'Show this comment in the sidebar\n' + pinnedComment.text + '\n' + locationList(pinnedComment);
  updateLinkTarget();
}

function showPinnedComment() {
  const selector = 'article[data-id="' + pinnedComment.id + '"]';
  if (!commentList.querySelector(selector)) {
    scope.value = pinnedComment.important ? 'important' : pinnedComment.locations.length ? 'all' : 'missing';
    scope.onchange();
  }
  showSidebar(commentView);
  const row = commentList.querySelector(selector);
  row?.scrollIntoView({block: 'nearest'});
  row?.querySelector('.link-lines')?.focus({preventScroll: true});
}

$('#inspect-pin').onclick = showPinnedComment;
$('#stop-linking').onclick = unpinComment;

function linkedRanges(comment, target) {
  if (!target) return [];
  const location = comment.locations.find(item => item.file === target.file);
  return (location?.ranges || [])
    .map(([a, b]) => [Math.max(a, target.first), Math.min(b, target.last)])
    .filter(([a, b]) => a <= b);
}

function updateLinkTarget() {
  if (!pinnedComment) return;
  const target = commentSelection(true);
  const overlap = linkedRanges(pinnedComment, target);
  const attached = overlap.length === 1 && overlap[0][0] === target.first && overlap[0][1] === target.last;
  const range = $('#link-range');
  range.textContent = target
    ? 'L' + target.first + (target.last === target.first ? '' : '–' + target.last) + (attached ? ' · Linked' : '')
    : 'Select lines to link';
  $('#add-link').hidden = attached;
  $('#add-link').disabled = linking || !target || attached;
  $('#unlink-lines').hidden = !overlap.length;
  $('#unlink-lines').disabled = linking || !overlap.length;
  $('#replace-links').disabled = linking || !target;
  $('#stop-linking').disabled = linking;
}

async function applyLink(mode, target, comment) {
  if (linking || !target || !comment) return;
  if (mode === 'unlink' && !linkedRanges(comment, target).length) return;
  linking = true;
  updateLinkTarget();
  for (const button of replaceDialog.querySelectorAll('button')) button.disabled = true;
  try {
    await saveComment('/comments/link', {
      id: comment.id, mode, original: comment.text, link_version: comment.link_version, ...target
    });
    if (mode === 'replace') replaceDialog.close();
    if (mode === 'unlink') {
      const missing = missingComments.some(c => c.id === comment.id);
      feedback(missing ? 'Unlinked · Kept in No surviving lines · L to link again'
        : 'Unlinked ' + locationLabel(target.file, linkedRanges(comment, target)));
    } else {
      feedback((mode === 'add' ? 'Linked ' : 'Replaced links with ') +
        locationLabel(target.file, [[target.first, target.last]]));
    }
  } catch (error) {
    if (replaceDialog.open) replaceDialog.querySelector('[role=alert]').textContent = error.message;
    else feedback(error.message, true);
  } finally {
    linking = false;
    for (const button of replaceDialog.querySelectorAll('button')) button.disabled = false;
    if (pinnedComment) updateLinkTarget();
  }
}

// Clicking a toolbar button must not collapse a mouse selection in the reader.
for (const button of linkBar.querySelectorAll('button')) button.onpointerdown = event => event.preventDefault();
$('#add-link').onclick = () => applyLink('add', commentSelection(true), pinnedComment);
$('#unlink-lines').onclick = () => applyLink('unlink', commentSelection(true), pinnedComment);

$('#replace-links').onclick = () => {
  const target = commentSelection(true);
  const comment = pinnedComment;
  if (!target || !comment || linking) return;
  replaceDialog.querySelector('blockquote').textContent = comment.text;
  replaceDialog.querySelector('[role=alert]').textContent = '';
  $('#old-links').textContent = locationList(comment);
  $('#new-link').textContent = locationLabel(target.file, [[target.first, target.last]]);
  $('#confirm-replace').onclick = () => applyLink('replace', target, comment);
  replaceDialog.showModal();
};
replaceDialog.oncancel = event => {
  if (linking) event.preventDefault();
};
