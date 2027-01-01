// A pin belongs to this tab. Only the ID follows the reviewer across pages.
// Always load the current text and active links before offering a write.
const pinKey = 'source-reviewer.' + page.workspace + '.pinnedComment';
const linkBar = $('#link-bar');
const replaceDialog = $('#replace-dialog');
let pinnedComment = null;
let linking = false;

function canLink(comment) {
  return !guided && !revision && comment.important && !comment.resolved;
}

function pinComment(comment, locationHint) {
  if (!comment || !canLink(comment)) return;
  if (comparison.open) comparison.close();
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
  showSidebar(files);
  input.focus();
  input.select();
}

function linkButton(comment) {
  const button = action('Link lines', () => pinComment(comment), 'link-lines');
  button.title = 'Keep this comment open while you find lines to attach';
  return button;
}

function appendLinkActions(actions, comment) {
  if (comment.relinked && !revision) actions.append(compareButton(comment.id, true));
  if (canLink(comment)) actions.append(linkButton(comment));
}

function syncPinnedComment() {
  if (guided || revision) return;
  const id = Number(sessionStorage.getItem(pinKey));
  const matches = comments.filter(c => c.id === id && canLink(c));
  pinnedComment = groupLocations(matches)[0];
  linkBar.hidden = !pinnedComment;
  if (!pinnedComment) {
    sessionStorage.removeItem(pinKey);
    return;
  }
  $('#inspect-pin b').textContent = '★ #' + id;
  $('#inspect-pin span').textContent = pinnedComment.text;
  $('#inspect-pin').title = 'Show important comments\n' + pinnedComment.text;
  updateLinkTarget();
}

function showPinnedComment() {
  scope.value = 'important';
  scope.onchange();
  showSidebar(commentView);
  const row = commentList.querySelector('article[data-id="' + pinnedComment.id + '"]');
  row?.scrollIntoView({block: 'nearest'});
  row?.querySelector('.link-lines')?.focus({preventScroll: true});
}

$('#inspect-pin').onclick = showPinnedComment;
$('#stop-linking').onclick = () => {
  showPinnedComment();
  sessionStorage.removeItem(pinKey);
  syncPinnedComment();
};

function updateLinkTarget() {
  const target = commentSelection(true);
  const attached = target && pinnedComment.locations.some(item =>
    item.file === target.file && item.ranges.some(([a, b]) => a <= target.first && b >= target.last)
  );
  const range = $('#link-range');
  range.textContent = target
    ? 'L' + target.first + (target.last === target.first ? '' : '–' + target.last) + (attached ? ' · Linked' : '')
    : 'Select lines to link';
  $('#add-link').disabled = linking || !target || !!attached;
  $('#replace-links').disabled = linking || !target;
  $('#stop-linking').disabled = linking;
}

async function applyLink(mode, target, comment) {
  if (linking || !target || !comment) return;
  linking = true;
  updateLinkTarget();
  for (const button of replaceDialog.querySelectorAll('button')) button.disabled = true;
  try {
    await saveComment('/comments/link', {
      id: comment.id, mode, original: comment.text, link_version: comment.link_version, ...target
    });
    replaceDialog.close();
    feedback((mode === 'add' ? 'Linked ' : 'Replaced links with ') +
      locationLabel(target.file, [[target.first, target.last]]));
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
$('#replace-links').onclick = () => {
  const target = commentSelection(true);
  const comment = pinnedComment;
  if (!target || !comment) return;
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
