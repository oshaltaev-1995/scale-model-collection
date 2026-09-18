import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { CommunityAbuseService } from './community-abuse.service';

describe('CommunityAbuseService', () => {
  it('loads only the authenticated user posting-restriction state', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const service = TestBed.inject(CommunityAbuseService);
    const http = TestBed.inject(HttpTestingController);
    service.currentPostingRestriction().subscribe((state) => {
      expect(state).toEqual({ restricted: true, expires_at: '2026-10-02T12:00:00Z' });
    });
    const request = http.expectOne('/api/v1/community/posting-restriction');
    expect(request.request.method).toBe('GET');
    request.flush({ restricted: true, expires_at: '2026-10-02T12:00:00Z' });
    http.verify();
  });
});
