// Optional loopback-only review API; catalogue reads and writes share its isolated DB.
export function isolatedAccountTarget(value) {
  if (!value) return null;
  const url = new URL(value);
  if (
    url.protocol !== 'http:' ||
    url.hostname !== '127.0.0.1' ||
    url.port !== '18139' ||
    url.username ||
    url.password ||
    url.pathname !== '/' ||
    url.search ||
    url.hash
  ) {
    throw new Error('Isolated account review API must be http://127.0.0.1:18139');
  }
  return url;
}

export function usesIsolatedAccountApi(requestUrl) {
  // Raw path only: reject encoded separators/dot-segments before URL normalization.
  if (typeof requestUrl !== 'string') return false;
  const path = requestUrl.split('?')[0];
  if (
    /[\\%\u0000-\u0020\u007f]/u.test(path) ||
    path.split('/').some((part) => part === '.' || part === '..')
  )
    return false;
  return /^\/api\/v1\/(?:auth|account|exports|restores|wishlist|collections|items|search\/shelf|media|legal|notifications|moderation|catalogue|admin|owner-admin|local-admin-storage)(?:\/|$)/u.test(
    path,
  );
}

export function originFormUrl(raw, origin) {
  if (
    typeof raw !== 'string' ||
    !raw.startsWith('/') ||
    raw.startsWith('//') ||
    /[\\\u0000-\u0020\u007f]/u.test(raw)
  ) {
    throw new Error('Invalid origin-form request');
  }
  const url = new URL(raw, origin);
  if (url.origin !== new URL(origin).origin) throw new Error('Request origin changed');
  return url;
}
