import { HttpErrorResponse, HttpInterceptorFn, HttpResponse } from '@angular/common/http';
import { inject } from '@angular/core';
import { defer, map } from 'rxjs';
import type { AnalyticsRequest } from '../core/analytics.service';
import { LocaleService } from '../core/locale.service';
import { resolveDemoAnalytics } from './demo-analytics';
import { catalogueRequest } from './demo-catalogue-api';
import {
  collectionRequest,
  demoError,
  demoUnsupported,
  type DemoRequest,
} from './demo-collections';
import { demoCatalogue } from './demo-seed';
import { DemoChangedError, DemoStateStore, type DemoState } from './demo-state';

/** Terminal transport for the public demo route. There is deliberately no downstream HTTP. */
export const demoHttpInterceptor: HttpInterceptorFn = (request) => {
  const store = inject(DemoStateStore);
  const locale = inject(LocaleService).current;
  return defer(async () => {
    if (!request.url.startsWith('/api/v1/') || request.url.includes('\\')) throw demoUnsupported();
    const url = new URL(request.urlWithParams, 'https://demo.invalid');
    if (url.origin !== 'https://demo.invalid' || !url.pathname.startsWith('/api/v1/')) {
      throw demoUnsupported();
    }
    const path = url.pathname.slice('/api/v1/'.length).split('/').map(decodeURIComponent);
    if (path.some((p) => !p || p.includes('/'))) throw demoUnsupported();
    const body = request.body;
    const req: DemoRequest = {
      method: request.method,
      path,
      query: url.searchParams,
      body:
        body && typeof body === 'object' && !Array.isArray(body)
          ? (body as Record<string, unknown>)
          : {},
    };
    const catalogue = demoCatalogue(locale);
    const run = (state: DemoState) => {
      if (path[0] === 'catalogue') return catalogueRequest(state, catalogue, req);
      if (path.join('/') === 'analytics/summary' && req.method === 'GET') {
        const scope = req.query.get('scope'),
          period = req.query.get('period'),
          valuationScope = req.query.get('valuation_scope');
        const requested = req.query.getAll('collection_id');
        const collectionIds = [...new Set(requested)].sort();
        if (
          (scope !== 'all' && scope !== 'collection' && scope !== 'selected') ||
          (period !== 'month' && period !== 'year') ||
          (valuationScope !== 'curated' &&
            valuationScope !== 'duplicates' &&
            valuationScope !== 'owned') ||
          (scope === 'collection' && requested.length !== 1) ||
          (scope === 'selected' &&
            (!collectionIds.length || collectionIds.length > 50 || requested.length > 100)) ||
          (scope === 'all' && collectionIds.length > 0) ||
          collectionIds.some((key) => !state.collections.some((x) => x.id === key))
        ) {
          throw demoError(422, 'DEMO_INPUT_INVALID');
        }
        const analytics: AnalyticsRequest = {
          scope,
          period,
          valuationScope,
          collectionId: collectionIds[0],
          collectionIds,
        };
        return resolveDemoAnalytics(state, analytics);
      }
      return collectionRequest(state, catalogue, req);
    };
    try {
      return request.method === 'GET' ? await store.read(run) : await store.write(run);
    } catch (error) {
      if (error instanceof HttpErrorResponse) throw error;
      if (error instanceof DemoChangedError) throw demoError(409, 'DEMO_STATE_RESET');
      throw demoError(503, 'DEMO_STORAGE_UNAVAILABLE');
    }
  }).pipe(map((body) => new HttpResponse({ body, status: 200, url: request.urlWithParams })));
};
