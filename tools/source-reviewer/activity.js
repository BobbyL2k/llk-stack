function showActivity() {
  if (!activity || !catalog) return;
  const body = $('#stats-body');
  body.replaceChildren();
  const compare = action('Branch checkpoint · ' + shortSha(checkpoint), openCheckpoint, 'bordered');
  compare.prepend(icon('branch-icon'));
  compare.append(icon('forward'));
  body.append(compare);
  const days = Object.entries(activity.days);
  const sum = days.reduce((n, [, count]) => n + count, 0);
  body.append(element('h3', plural(sum, 'line') + ' marked in the last 7 days'));
  const chart = element('div', null, 'week');
  for (const [date, count] of days) {
    const day = element('div');
    const bar = element('span');
    bar.style.setProperty('--height', Math.max(3, 74 * count / Math.max(...Object.values(activity.days), 1)) + 'px');
    day.append(element('b', fmt(count)), bar,
      element('small', new Date(date + 'T12:00').toLocaleDateString(undefined, {weekday: 'short'})));
    day.title = date;
    chart.append(day);
  }
  body.append(chart, element('p', 'Review actions in this workspace, excluding undo. Earlier marks have no recorded date.'));
  for (const key of ['live', 'removed']) {
    const info = catalogs.get(key);
    if (!info) continue;
    const title = key === 'live' ? 'Surviving AI lines at HEAD' : 'Removed lines in AI commits';
    body.append(element('h3', title));
    for (const kind of ['Source', 'Tests', 'Docs', 'Config']) {
      const points = info.items.filter(item => item.kind === kind).flatMap(item => item.points);
      if (!points.length) continue;
      const reviewed = points.filter(p => p.read).length;
      const meter = element('progress');
      meter.max = points.length;
      meter.value = reviewed;
      meter.setAttribute('aria-label', kind + ' reviewed');
      const row = element('div', null, 'coverage');
      row.append(element('span', kind), meter, element('span', fmt(reviewed) + ' / ' + fmt(points.length)));
      body.append(row);
    }
    const total = info.all.length;
    const reviewed = total - info.unread;
    body.append(element('p', plural(reviewed, 'line') + ' reviewed · ' + fmt(info.unread) + ' pending' +
      (total ? ' · ' + format(reviewed, total, true) + ' reviewed' : '')));
    if (info.unavailable.length) {
      const details = element('details');
      details.append(element('summary', plural(info.unavailable.length, 'file') + ' excluded from coverage'));
      for (const file of info.unavailable) details.append(element('div', file));
      body.append(details);
    }
  }
  $('#stats').showModal();
}
$('#activity').onclick = showActivity;

// A checkpoint is a position in the commit graph, independent of reviewed
// origins. Walk ancestors instead of using timestamps or graph display order:
// a merge can bring in work authored long before the checkpoint.
const branchKey = workspace + '.branch.' + encodeURIComponent($('.branch').textContent);
const checkpointKey = branchKey + '.checkpoint';
const checkpointSelect = $('#checkpoint');
const arrivalsPanel = $('#arrivals-panel');
let checkpoint = localStorage.getItem(checkpointKey) || head;
if (guided && !localStorage.getItem(checkpointKey)) localStorage.setItem(checkpointKey, head);

function commitsSince(base) {
  const prior = new Set([base]);
  if (!nodeFor(base)) return new Set();
  for (const sha of prior) {
    const parents = nodeFor(sha)?.dataset.parents;
    if (parents) for (const parent of parents.split(' ')) prior.add(parent);
  }
  const added = new Set();
  for (const node of graph.querySelectorAll('.ai-commit')) {
    const sha = node.id.slice(7);
    if (!prior.has(sha)) added.add(sha);
  }
  return added;
}

function pendingSince(info, commits) {
  return info.all.reduce((n, point) => n + Number(!point.read && commits.has(point.sha)), 0);
}

function updateArrivals() {
  const button = $('#arrivals');
  button.hidden = checkpoint === head;
  if (button.hidden) return;
  const commits = commitsSince(checkpoint);
  const count = pendingSince(catalog, commits);
  button.querySelector('span').textContent = !nodeFor(checkpoint) ? 'Checkpoint off this branch'
    : (count ? fmt(count) + ' pending' : 'Changes') + ' since ' + shortSha(checkpoint);
  button.title = 'Compare both queues against your checkpoint on this branch';
}

function previewCheckpoint() {
  const base = checkpointSelect.value;
  const body = $('#new-lines');
  body.replaceChildren();
  $('#save-checkpoint').disabled = base === checkpoint || !nodeFor(base);
  $('#checkpoint-head').disabled = base === head;
  if (!nodeFor(base)) {
    body.append(element('p', 'This checkpoint is no longer on the branch. Select another commit to compare.'));
    return;
  }
  const commits = commitsSince(base);
  body.append(element('strong', plural(commits.size, 'AI commit') + ' since ' + shortSha(base)));
  for (const [key, title] of [['live', 'Live code'], ['removed', 'Removals']]) {
    const row = element('div', null, 'row');
    const info = catalogs.get(key);
    const count = info && pendingSince(info, commits);
    const plan = action(!info ? 'Checking…' : count ? 'Plan ' + plural(count, 'line') : 'None pending', async () => {
      arrivalsPanel.close();
      if (lane !== key) await openLane(key);
      if (!ready) return;
      configurePlanner({...defaults, since: base}, false);
      planner.showModal();
    }, 'bordered');
    plan.disabled = !count;
    row.append(element('span', title), plan);
    body.append(row);
  }
  body.append(element('p', 'Counts include sections saved for later. Each plan covers one queue.'));
}

function openCheckpoint() {
  $('#stats').close();
  checkpointSelect.replaceChildren();
  if (!nodeFor(checkpoint)) checkpointSelect.append(new Option(shortSha(checkpoint) + ' · Unavailable', checkpoint));
  for (const node of [...graph.querySelectorAll('circle')].reverse()) {
    const sha = node.id.slice(7);
    const label = (sha === head ? 'HEAD · ' : '') + shortSha(sha) + ' · ' + subjectOf(sha);
    checkpointSelect.append(new Option(label, sha));
  }
  checkpointSelect.value = checkpoint;
  previewCheckpoint();
  arrivalsPanel.showModal();
}
$('#arrivals').onclick = openCheckpoint;
checkpointSelect.oninput = previewCheckpoint;
$('#checkpoint-head').onclick = () => {
  checkpointSelect.value = head;
  previewCheckpoint();
};
$('#save-checkpoint').onclick = () => {
  checkpoint = checkpointSelect.value;
  localStorage.setItem(checkpointKey, checkpoint);
  arrivalsPanel.close();
  updateArrivals();
  feedback('Tracking new changes after ' + shortSha(checkpoint));
};
window.addEventListener('storage', event => {
  if (guided && event.key === checkpointKey && catalog) {
    checkpoint = event.newValue || head;
    updateArrivals();
    if (arrivalsPanel.open) previewCheckpoint();
  }
});
