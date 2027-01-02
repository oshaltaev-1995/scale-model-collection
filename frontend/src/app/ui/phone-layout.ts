import { DestroyRef, inject, signal, type Signal } from '@angular/core';

// Keep in sync with _phone-layout.scss. A phone in landscape can be wider than a tablet.
export const PHONE_QUERY =
  '(max-width: 600px), (orientation: landscape) and (pointer: coarse) and (max-height: 500px)';

export function injectPhoneLayout(): Signal<boolean> {
  const media = globalThis.matchMedia?.(PHONE_QUERY);
  const phone = signal(media?.matches ?? false);
  if (media) {
    const update = (event: MediaQueryListEvent) => phone.set(event.matches);
    media.addEventListener?.('change', update);
    inject(DestroyRef).onDestroy(() => media.removeEventListener?.('change', update));
  }
  return phone.asReadonly();
}

export const PHONE_PAGE_SIZE = 10;

// Page indices start at one. Keep the first visible result on screen after resizing.
export function pageForSize(page: number, oldSize: number, newSize: number): number {
  return Math.floor(((page - 1) * oldSize) / newSize) + 1;
}
