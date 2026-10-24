(() => {
  if (!('__TAURI_INTERNALS__' in window) || !location.pathname.endsWith('/index.html')) return;

  const requested = new URL(location.href).searchParams.get('nativeRoute') ?? 'collections/local';
  const route =
    /^[a-z0-9][a-z0-9/_-]*$/u.test(requested) &&
    !requested.includes('..') &&
    !requested.includes('//')
      ? requested.replace(/^\/+|\/+$/gu, '')
      : 'collections/local';
  const nativeHash = location.hash.startsWith('#/') ? location.hash : `#/${route}${location.hash}`;
  history.replaceState(null, '', `${location.pathname}${location.search}${nativeHash}`);
})();
