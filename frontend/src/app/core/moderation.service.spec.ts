import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { ModerationService } from './moderation.service';

describe('ModerationService', () => {
  let service: ModerationService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(ModerationService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('loads the private capability and bounded queue', () => {
    service.loadCapabilities().subscribe();
    const capability = http.expectOne('/api/v1/moderation/capabilities');
    expect(capability.request.method).toBe('GET');
    capability.flush({ can_moderate_community: true });
    expect(service.canModerate()).toBe(true);

    service.list('open', 2).subscribe();
    const queue = http.expectOne((request) => request.url === '/api/v1/moderation/reports');
    expect(queue.request.params.get('status')).toBe('open');
    expect(queue.request.params.get('page')).toBe('2');
    expect(queue.request.params.get('page_size')).toBe('25');
    queue.flush({ reports: [], page: 2, page_size: 25, total: 0 });
  });

  it('loads a detail and submits only the explicit immutable decision fields', () => {
    service.detail('report/a').subscribe();
    const detail = http.expectOne('/api/v1/moderation/reports/report%2Fa');
    expect(detail.request.method).toBe('GET');
    http.expectNone('/api/v1/moderation/reports/report/a');
    detail.flush({});

    service.resolve('report/a', 'content_removed', 'Private note').subscribe();
    const request = http.expectOne('/api/v1/moderation/reports/report%2Fa/resolve');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ outcome: 'content_removed', note: 'Private note' });
    request.flush({});

    service.imposePostingRestriction('report/a', '7d', 'Private reason').subscribe();
    const restrict = http.expectOne('/api/v1/moderation/reports/report%2Fa/posting-restrictions');
    expect(restrict.request.method).toBe('POST');
    expect(restrict.request.body).toEqual({ duration: '7d', reason: 'Private reason' });
    restrict.flush({});

    service.revokePostingRestriction('restriction/a').subscribe();
    const revoke = http.expectOne('/api/v1/moderation/posting-restrictions/restriction%2Fa/revoke');
    expect(revoke.request.method).toBe('POST');
    revoke.flush({});
  });
});
