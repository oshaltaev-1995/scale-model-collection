// Only pass the list URL. Angular keeps other, per-entry data in history.state.
export function catalogueNavigationState(
  state: { catalogueOrigin?: unknown } | null = window.history.state,
) {
  const origin: unknown = state?.catalogueOrigin;
  if (
    typeof origin === 'string' &&
    /^\/catalogue(?:\/search|\/(?:sections|series|manufacturers|groups|factories)\/[\w-]+)?(?:[?#]|$)/u.test(
      origin,
    )
  ) {
    return { catalogueOrigin: origin };
  }
  return undefined;
}
