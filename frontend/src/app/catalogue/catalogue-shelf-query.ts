import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';

// Only carry the garage destination across drill-down links. Search terms,
// paging and filters belong to their original catalogue level.
export function catalogueShelfQuery(route: ActivatedRoute) {
  const params = toSignal(route.queryParamMap ?? of(route.snapshot?.queryParamMap), {
    initialValue: route.snapshot?.queryParamMap,
  });
  return computed<{ shelf?: 'archive' | 'duplicates' }>(() => {
    const shelf = params()?.get('shelf');
    return shelf === 'duplicates' || shelf === 'archive' ? { shelf } : {};
  });
}
