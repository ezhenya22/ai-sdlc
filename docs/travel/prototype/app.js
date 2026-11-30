// build-prototype router. No backend, no network: every screen is already in the page.
// A screen is <section class="screen" id="..." data-st="ST-nn">. Navigation is href="#screen-id" or data-goto="screen-id".
// check_prototype.py PT05 fails the build if this file (or any other) makes a network call.
(function () {
  var screens = Array.prototype.slice.call(document.querySelectorAll('.screen'));
  if (!screens.length) return;

  function show(id) {
    var target = document.getElementById(id);
    if (!target || !target.classList.contains('screen')) target = screens[0];
    screens.forEach(function (s) { s.classList.toggle('active', s === target); });
    document.querySelectorAll('.tabbar a').forEach(function (a) {
      a.classList.toggle('active', (a.getAttribute('data-tab-for') || '').split(' ').indexOf(target.id) >= 0);
    });
    var title = target.getAttribute('data-title');
    var h = document.querySelector('.appbar h1');
    if (title && h) h.textContent = title;
    window.scrollTo(0, 0);
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-goto]');
    if (!el) return;
    e.preventDefault();
    location.hash = el.getAttribute('data-goto');
  });
  window.addEventListener('hashchange', function () { show(location.hash.slice(1)); });
  show(location.hash.slice(1));
})();
