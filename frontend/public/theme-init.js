(function () {
  'use strict';
  var preference = 'system';
  try {
    var stored = globalThis.localStorage.getItem('oma-verstas.theme');
    if (stored === 'light' || stored === 'dark' || stored === 'system') preference = stored;
  } catch (_error) {
    preference = 'system';
  }
  var systemDark =
    typeof globalThis.matchMedia === 'function' &&
    globalThis.matchMedia('(prefers-color-scheme: dark)').matches;
  var effective = preference === 'system' ? (systemDark ? 'dark' : 'light') : preference;
  document.documentElement.dataset.theme = effective;
  document.documentElement.style.colorScheme = effective;
  var themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.setAttribute('content', effective === 'dark' ? '#0c211d' : '#f7f4ed');
})();
