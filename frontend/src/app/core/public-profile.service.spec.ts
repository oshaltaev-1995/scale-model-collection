import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { PublicProfileService } from './public-profile.service';

describe('PublicProfileService', () => {
  let service: PublicProfileService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(PublicProfileService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('separates owner mutations from the allowlisted public projection', () => {
    service.getOwn().subscribe();
    const own = http.expectOne('/api/v1/public-profile');
    expect(own.request.method).toBe('GET');
    own.flush({});

    service.getPublic('collector/unsafe').subscribe();
    const publicRead = http.expectOne('/api/v1/public-profiles/collector%2Funsafe');
    expect(publicRead.request.method).toBe('GET');
    publicRead.flush({});

    service.getPublicContent('collector/unsafe', 2, 3).subscribe();
    const contentRead = http.expectOne(
      (request) => request.url === '/api/v1/public-profiles/collector%2Funsafe/content',
    );
    expect(contentRead.request.method).toBe('GET');
    expect(contentRead.request.params.get('collections_page')).toBe('2');
    expect(contentRead.request.params.get('collections_page_size')).toBe('6');
    expect(contentRead.request.params.get('items_page')).toBe('3');
    expect(contentRead.request.params.get('items_page_size')).toBe('12');
    contentRead.flush({});

    service
      .create({
        handle: 'collector-43',
        display_name: 'Collector',
        bio: null,
        location: null,
        interests: [],
        links: [],
        publication_consent: {
          version: '2026-10-17',
          confirmed: true,
          fields: ['handle', 'display_name'],
        },
      })
      .subscribe();
    const create = http.expectOne('/api/v1/public-profile');
    expect(create.request.method).toBe('POST');
    create.flush({});

    service.update({ expected_updated_at: '2026-09-17T00:00:00Z', active: false }).subscribe();
    const update = http.expectOne('/api/v1/public-profile');
    expect(update.request.method).toBe('PATCH');
    expect(update.request.body).toEqual({
      expected_updated_at: '2026-09-17T00:00:00Z',
      active: false,
    });
    update.flush({});

    service.revokePublicationConsent().subscribe();
    const revoke = http.expectOne('/api/v1/public-profile/publication-consent/revoke');
    expect(revoke.request.method).toBe('POST');
    expect(revoke.request.body).toEqual({});
    revoke.flush({});
  });

  it('explains reserved, duplicate, and stale profile state', () => {
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'PUBLIC_PROFILE_HANDLE_RESERVED' } },
          status: 422,
        }),
      ),
    ).toContain('reserved');
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'PUBLIC_PROFILE_HANDLE_TAKEN' } },
          status: 409,
        }),
      ),
    ).toContain('already in use');
    expect(
      service.errorMessage(
        new HttpErrorResponse({
          error: { detail: { code: 'PUBLIC_PROFILE_STALE' } },
          status: 409,
        }),
      ),
    ).toContain('another session');
  });
});
