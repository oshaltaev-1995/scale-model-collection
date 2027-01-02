import { computed, effect, inject, untracked } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { injectPhoneLayout, pageForSize, PHONE_PAGE_SIZE } from '../ui/phone-layout';

const MODEL_PAGE_SIZE = 12;
const MAKER_PAGE_SIZE = 15;

/** Match the URL, client-side slices and server bounds when switching between layouts. */
export function injectCatalogueGrid(refresh: () => void) {
  const phone = injectPhoneLayout();
  const router = inject(Router);
  const route = inject(ActivatedRoute);
  let previous = phone();
  effect(() => {
    const current = phone();
    if (previous === current) return;
    previous = current;
    untracked(() => {
      const resize: Record<string, number | null> = {};
      for (const key of ['page', 'seriesPage', 'cataloguePage', 'groupPage']) {
        const page = Number(route.snapshot.queryParamMap.get(key));
        if (!Number.isSafeInteger(page) || page <= 1) continue;
        const wide = key === 'cataloguePage' ? MAKER_PAGE_SIZE : MODEL_PAGE_SIZE;
        const next = current
          ? pageForSize(page, wide, PHONE_PAGE_SIZE)
          : pageForSize(page, PHONE_PAGE_SIZE, wide);
        if (next !== page) resize[key] = next === 1 ? null : next;
      }
      // When the page index changes the existing route subscription performs the refresh.
      if (Object.keys(resize).length) {
        void router.navigate([], {
          relativeTo: route,
          queryParamsHandling: 'merge',
          queryParams: resize,
          replaceUrl: true,
          preserveFragment: true,
        });
      } else {
        refresh();
      }
    });
  });
  return {
    pageSize: computed(() => (phone() ? PHONE_PAGE_SIZE : MODEL_PAGE_SIZE)),
    cataloguePageSize: computed(() => (phone() ? PHONE_PAGE_SIZE : MAKER_PAGE_SIZE)),
  };
}
