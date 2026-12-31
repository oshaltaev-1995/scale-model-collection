(() => {
  const supported = new Set(['en', 'ru']);
  const cookieLocale = document.cookie
    .split('; ')
    .find((entry) => entry.startsWith('smc-locale='))
    ?.split('=', 2)[1];
  const browserLocale = navigator.languages?.some((value) => value.toLowerCase().startsWith('ru'))
    ? 'ru'
    : 'en';
  const nativeRuntime =
    '__TAURI_INTERNALS__' in window || !new Set(['http:', 'https:']).has(location.protocol);
  let storedLocale;
  try {
    storedLocale = localStorage.getItem('oma-verstas.locale');
  } catch {
    storedLocale = null;
  }

  const go = (locale) => {
    const selected = supported.has(locale) ? locale : browserLocale;
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    try {
      document.cookie = `smc-locale=${selected}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
      localStorage.setItem('oma-verstas.locale', selected);
    } catch {
      // A custom protocol can reject cookies; the selected locale still remains usable.
    }
    if (nativeRuntime) {
      location.replace(`/${selected}/index.html?nativeRoute=collections%2Flocal${location.hash}`);
      return;
    }
    location.replace(`/${selected}/${location.search}${location.hash}`);
  };

  const fallbackLocale = () =>
    supported.has(cookieLocale)
      ? cookieLocale
      : supported.has(storedLocale)
        ? storedLocale
        : browserLocale;

  if (nativeRuntime) {
    go(fallbackLocale());
    return;
  }

  const options = {
    credentials: 'same-origin',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  };
  fetch('/api/v1/auth/csrf', options)
    .then((response) =>
      response.ok && response.headers.get('X-OMA-Guest') === '1'
        ? null
        : fetch('/api/v1/auth/me', options),
    )
    .then((response) => (response?.ok ? response.json() : null))
    .then((user) =>
      go(supported.has(user?.preferred_locale) ? user.preferred_locale : fallbackLocale()),
    )
    .catch(() => go(fallbackLocale()));
})();
