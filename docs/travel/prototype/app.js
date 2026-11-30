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

  // A control with data-copy-from="<element id>" copies that element's text to this device's clipboard (nothing is
  // sent anywhere), then shows data-goto on success or data-fail when the browser refuses (AC-11.5, AC-11.6).
  function copyThen(el) {
    var ok = el.getAttribute('data-goto');
    var fail = el.getAttribute('data-fail') || ok;
    var node = document.getElementById(el.getAttribute('data-copy-from'));
    function go(id) { location.hash = id; }
    try {
      if (!node || !navigator.clipboard || !navigator.clipboard.writeText) { go(fail); return; }
      navigator.clipboard.writeText(node.textContent.trim()).then(function () { go(ok); }, function () { go(fail); });
    } catch (err) { go(fail); }
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-goto]');
    if (!el) return;
    e.preventDefault();
    if (el.hasAttribute('data-copy-from')) { copyThen(el); return; }
    location.hash = el.getAttribute('data-goto');
  });
  window.addEventListener('hashchange', function () { show(location.hash.slice(1)); });
  show(location.hash.slice(1));
})();
