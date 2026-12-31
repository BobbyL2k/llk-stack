const nav = document.querySelector('nav');
const input = document.querySelector('input[type=search]');
const only = document.querySelector('#only');
const lines = document.querySelector('#lines');
const percent = document.querySelector('#percent');
const folders = [...nav.querySelectorAll('details')];
const links = [...nav.querySelectorAll('a')];
const current = nav.querySelector('[aria-current]');
const badge = document.querySelector('.count');
let percentage = localStorage.getItem('review.unit') === 'percent';
only.checked = localStorage.getItem('review.only') === 'true';

function filterTree() {
  const query = input.value.trim().toLowerCase();
  for (const file of links) {
    file.hidden = !file.title.toLowerCase().includes(query) ||
      (only.checked && !file.querySelector('.pending'));
  }
  for (const folder of folders) {
    folder.hidden = !folder.querySelector('a:not([hidden])');
    if (query) folder.open = !folder.hidden;
    else if (folder.contains(current)) folder.open = true;
  }
  document.querySelector('#empty').hidden = !!nav.querySelector('a:not([hidden])');
}

function format(count, total) {
  if (!percentage) return count.toLocaleString();
  const value = total ? 100 * count / total : 0;
  if (value > 0 && value < 0.1) return '<0.1%';
  if (value > 99.9 && value < 100) return '>99.9%';
  return Number(value.toFixed(1)) + '%';
}

function renderCounts() {
  lines.setAttribute('aria-pressed', String(!percentage));
  percent.setAttribute('aria-pressed', String(percentage));
  for (const item of nav.querySelectorAll('small[data-count]')) {
    item.textContent = format(Number(item.dataset.count), Number(item.dataset.total));
  }
  badge.textContent = format(Number(badge.dataset.count), Number(badge.dataset.total)) + ' unreviewed';
}

input.addEventListener('input', filterTree);
only.onchange = () => {
  localStorage.setItem('review.only', only.checked);
  filterTree();
};
lines.onclick = percent.onclick = event => {
  percentage = event.currentTarget === percent;
  localStorage.setItem('review.unit', percentage ? 'percent' : 'lines');
  renderCounts();
};

async function loadCounts(initial = false) {
  if (initial) only.disabled = true;
  try {
    const response = await fetch('/counts');
    if (!response.ok) throw new Error();
    const counts = new Map(Object.entries(await response.json()));
    for (const item of nav.querySelectorAll('small')) {
      const result = counts.get(item.parentElement.title);
      if (!result) {
        item.textContent = '—';
        item.title = 'No line count available';
        continue;
      }
      const [count, total] = result;
      item.dataset.count = count;
      item.dataset.total = total;
      item.classList.toggle('pending', count > 0);
      item.title = count.toLocaleString() + ' of ' + total.toLocaleString() + ' lines unreviewed';
    }
    only.disabled = false;
    document.querySelector('#error').hidden = true;
    renderCounts();
  } catch {
    document.querySelector('#error').hidden = false;
    only.checked = false;
    for (const item of nav.querySelectorAll('small')) item.textContent = '—';
  }
  nav.setAttribute('aria-busy', 'false');
  filterTree();
  if (initial) current?.scrollIntoView({block: 'nearest'});
}

renderCounts();
loadCounts(true);

const aside = document.querySelector('aside');
document.querySelector('#browse').onclick = () => aside.classList.toggle('visible');
document.addEventListener('keydown', event => {
  if (event.key === '/' && event.target !== input && !event.ctrlKey && !event.metaKey) {
    event.preventDefault();
    aside.classList.add('visible');
    input.focus();
  } else if (event.key === 'Escape') {
    aside.classList.remove('visible');
    input.blur();
  } else if (event.key === 'Enter' && event.target === input) {
    nav.querySelector('a:not([hidden])')?.click();
  }
});

const source = document.querySelector('.source');
const notice = document.querySelector('#notice');
const arrows = [...document.querySelectorAll('.arrows button')];
let pending = 0;
let writes = Promise.resolve();
let marks = document.body.dataset.marks;

function updateArrows() {
  const starts = [...source.querySelectorAll('.line.ai')].filter(
    line => !line.previousElementSibling?.classList.contains('ai')
  );
  arrows.forEach((button, i) => {
    button.disabled = !starts.length;
    button.onclick = () => {
      const n = Number(location.hash.slice(2)) || (i ? 0 : Infinity);
      const order = i ? starts : [...starts].reverse();
      const target = order.find(line => {
        const index = Number(line.id.slice(1));
        return i ? index > n : index < n;
      }) || order[0];
      location.hash = target.id;
      target.scrollIntoView({block: 'center'});
    };
  });
}
updateArrows();

// Keep the native text selection alive until the tag's click handler runs.
source.addEventListener('pointerdown', event => {
  if (event.button === 0 && event.target.closest('.mark') && !window.getSelection().isCollapsed) {
    event.preventDefault();
  }
});

function touchesCode(range, code) {
  if (!range.intersectsNode(code)) return false;
  // A drag ending at the start of the next line doesn't select its text.
  // Empty lines fully inside the selection still count.
  const part = document.createRange();
  part.selectNodeContents(code);
  if (code.contains(range.startContainer)) part.setStart(range.startContainer, range.startOffset);
  if (code.contains(range.endContainer)) part.setEnd(range.endContainer, range.endOffset);
  return !code.textContent || part.toString().length > 0;
}

source.addEventListener('click', event => {
  const button = event.target.closest('.mark');
  if (!button) return;
  const read = button.closest('.line').classList.contains('ai');
  const selection = window.getSelection();
  let buttons = [button];
  if (!selection.isCollapsed) {
    const range = selection.getRangeAt(0);
    const selector = read ? '.line.ai .mark:enabled' : '.line.read .mark:enabled';
    const selected = [...source.querySelectorAll(selector)].filter(
      tag => touchesCode(range, tag.closest('.line').querySelector('code'))
    );
    if (selected.includes(button)) buttons = selected;
  }
  selection.removeAllRanges();
  for (const tag of buttons) tag.disabled = true;
  pending++;
  writes = writes.then(() => saveMarks(button, buttons, read));
});

async function saveMarks(button, buttons, read) {
  const line = tag => Number(tag.closest('.line').id.slice(1));
  const selection = buttons.length > 1 ? [line(buttons[0]), line(buttons.at(-1))] : undefined;
  notice.hidden = true;
  try {
    const response = await fetch('/review', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        file: current.title, line: line(button), selection, version: document.body.dataset.version,
        origin: JSON.parse(button.dataset.origin), read
      })
    });
    if (!response.ok) throw new Error();
    marks = (await response.json()).marks;
    for (const tag of buttons) {
      const row = tag.closest('.line');
      tag.setAttribute('aria-pressed', String(read));
      row.classList.toggle('read', read);
      row.classList.toggle('ai', !read);
    }
    badge.dataset.count = source.querySelectorAll('.line.ai').length;
    renderCounts();
    updateArrows();
  } catch {
    notice.textContent = 'Could not save the review. Refresh and try again.';
    notice.hidden = false;
  } finally {
    for (const tag of buttons) tag.disabled = false;
    pending--;
    if (!pending) await loadCounts();
  }
}

// Refresh on source edits or marks from another tab, preserving the reading position.
const position = sessionStorage.getItem('review.position');
if (position) {
  sessionStorage.removeItem('review.position');
  const [url, top, left] = JSON.parse(position);
  if (url === location.href) source.scrollTo(left, top);
}
setInterval(async () => {
  if (document.hidden || pending) return;
  const before = marks;
  try {
    const response = await fetch('/version' + location.search);
    if (!response.ok) return;
    const state = await response.json();
    if (pending || before !== marks) return;
    if (state.version !== document.body.dataset.version || state.marks !== marks) {
      if (location.search && !state.exists) {
        location.replace('/');
        return;
      }
      sessionStorage.setItem('review.position', JSON.stringify([location.href, source.scrollTop, source.scrollLeft]));
      location.reload();
    }
  } catch {
    // A stopped server leaves the last view usable.
  }
}, 1500);
