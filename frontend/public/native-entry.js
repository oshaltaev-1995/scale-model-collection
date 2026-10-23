(() => {
  if (!('__TAURI_INTERNALS__' in window) || !location.pathname.endsWith('/index.html')) return;

  const locale = document.documentElement.lang === 'ru' ? 'ru' : 'en';
  const requested = new URL(location.href).searchParams.get('nativeRoute') ?? 'collections/local';
  const route =
    /^[a-z0-9][a-z0-9/_-]*$/u.test(requested) &&
    !requested.includes('..') &&
    !requested.includes('//')
      ? requested.replace(/^\/+|\/+$/gu, '')
      : 'collections/local';
  history.replaceState(null, '', `/${locale}/${route}${location.hash}`);
})();
