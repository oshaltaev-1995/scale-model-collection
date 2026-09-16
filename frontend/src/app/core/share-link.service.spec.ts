import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { ShareLinkService } from './share-link.service';

describe('ShareLinkService', () => {
  it('resolves only the opaque capability with bounded pagination', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const service = TestBed.inject(ShareLinkService);
    const http = TestBed.inject(HttpTestingController);
    service.resolve('opaque_token', 2).subscribe();
    const request = http.expectOne(
      (candidate) =>
        candidate.url === '/api/v1/shared/opaque_token' &&
        candidate.params.get('page') === '2' &&
        candidate.params.get('page_size') === '24',
    );
    expect(request.request.method).toBe('GET');
    request.flush({});
    http.verify();
  });
});
