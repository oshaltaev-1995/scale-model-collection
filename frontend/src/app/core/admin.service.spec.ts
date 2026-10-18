import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { AdminService } from './admin.service';
import { API_BASE_URL } from './api-base-url';

describe('AdminService', () => {
  let service: AdminService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(AdminService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('revokes an invitation with the required explicit empty JSON request', () => {
    service.revokeInvitation('invite/a').subscribe();
    const request = http.expectOne('/api/v1/admin/invitations/invite%2Fa');
    expect(request.request.method).toBe('DELETE');
    expect(request.request.body).toEqual({});
    expect(request.request.headers.get('Content-Type')).toBe('application/json');
    request.flush({});
  });
});
