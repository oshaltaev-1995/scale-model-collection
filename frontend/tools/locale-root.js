(() => {
  const supported = new Set(['en', 'ru']);
  const cookieLocale = document.cookie
    .split('; ')
    .find((entry) => entry.startsWith('smc-locale='))
    ?.split('=', 2)[1];
  const browserLocale = navigator.languages?.some((value) => value.toLowerCase().startsWith('ru'))
    ? 'ru'
    : 'en';

  const go = (locale) => {
    const selected = supported.has(locale) ? locale : browserLocale;
    const secure = location.protocol === 'https:' ? '; Secure' : '';
    document.cookie = `smc-locale=${selected}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
    location.replace(`/${selected}/${location.search}${location.hash}`);
  };

  const fallbackLocale = () => (supported.has(cookieLocale) ? cookieLocale : browserLocale);

  fetch('/api/v1/auth/me', {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  })
    .then((response) => (response.ok ? response.json() : null))
    .then((user) =>
      go(supported.has(user?.preferred_locale) ? user.preferred_locale : fallbackLocale()),
    )
    .catch(() => go(fallbackLocale()));
})();
