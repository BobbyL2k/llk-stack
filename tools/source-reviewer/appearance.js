// Queue and Files load separate documents. Apply preferences before the
// browser paints either page, then connect the buttons when they exist.
function preference(id, cls, key, fallback) {
  const classes = document.documentElement.classList;
  const saved = localStorage.getItem(key);
  classes.toggle(cls, saved === null ? fallback : saved === 'true');

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById(id);
    button.setAttribute('aria-pressed', String(classes.contains(cls)));
    button.onclick = () => {
      const active = classes.toggle(cls);
      button.setAttribute('aria-pressed', String(active));
      localStorage.setItem(key, String(active));
    };
  });
}

preference('theme', 'dark', 'review.dark', matchMedia('(prefers-color-scheme: dark)').matches);
preference('wrap', 'wrap', 'review.wrap', true);
