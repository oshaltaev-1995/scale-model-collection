// Optional local review API. Public production catalogue access remains read-only.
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
  // Match the raw path: never decode/normalize a path into another upstream.
  return /^\/api\/v1\/(?:auth|account|wishlist|collections|items|legal|notifications|moderation)(?:\/|\?|$)/u.test(
    requestUrl ?? '',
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
