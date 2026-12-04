// Theme toggle + publication filters. No dependencies.
(function () {
  var root = document.documentElement;
  var btn = document.getElementById('theme-toggle');
  var mq = window.matchMedia('(prefers-color-scheme: dark)');

  function isDark() {
    return root.dataset.theme ? root.dataset.theme === 'dark' : mq.matches;
  }
  function syncIcon() {
    if (btn) btn.firstElementChild.textContent = isDark() ? 'light_mode' : 'dark_mode';
  }
  if (btn) {
    btn.addEventListener('click', function () {
      var next = isDark() ? 'light' : 'dark';
      root.dataset.theme = next;
      localStorage.setItem('theme', next);
      syncIcon();
    });
  }
  mq.addEventListener && mq.addEventListener('change', syncIcon);
  syncIcon();

  // Publications page
  var list = document.getElementById('paper-list');
  if (!list) return;
  var chips = document.querySelectorAll('.chip--filter');
  var search = document.getElementById('paper-search');
  var empty = document.getElementById('paper-empty');
  var filter = 'all';

  function apply() {
    var q = (search.value || '').trim().toLowerCase();
    var shown = 0;
    list.querySelectorAll('.year-group').forEach(function (g) {
      var n = 0;
      g.querySelectorAll('.paper').forEach(function (p) {
        var ok = (filter === 'all' ||
                  (filter === 'first' && p.dataset.first === 'true') ||
                  (filter === 'refereed' && p.dataset.refereed === 'true')) &&
                 (!q || p.dataset.text.indexOf(q) !== -1);
        p.hidden = !ok;
        if (ok) n++;
      });
      g.hidden = n === 0;
      shown += n;
    });
    empty.hidden = shown !== 0;
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      chips.forEach(function (o) { o.classList.remove('is-selected'); o.setAttribute('aria-pressed', 'false'); });
      c.classList.add('is-selected');
      c.setAttribute('aria-pressed', 'true');
      filter = c.dataset.filter;
      apply();
    });
  });
  search.addEventListener('input', apply);
})();
