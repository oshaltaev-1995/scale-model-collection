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

  it('keeps community access independent of invitations on current and older servers', () => {
    for (const [settings, expected] of [
      [{ registration_invite_only: true }, { inviteOnly: true, participation: true }],
      [{ registration_invite_only: false }, { inviteOnly: false, participation: true }],
      [
        { registration_invite_only: false, closed_alpha_enforced: false },
        { inviteOnly: false, participation: false },
      ],
    ] as const) {
      service.registrationControls().subscribe((value) => expect(value).toEqual(expected));
      http.expectOne('/api/v1/legal/configuration').flush(settings);
    }
  });

  it('does not advertise invitation controls when configuration is unavailable', () => {
    service
      .registrationControls()
      .subscribe((value) => expect(value).toEqual({ inviteOnly: false, participation: false }));
    http
      .expectOne('/api/v1/legal/configuration')
      .flush({}, { status: 503, statusText: 'Unavailable' });
  });

  it('revokes an invitation with the required explicit empty JSON request', () => {
    service.revokeInvitation('invite/a').subscribe();
    const request = http.expectOne('/api/v1/admin/invitations/invite%2Fa');
    expect(request.request.method).toBe('DELETE');
    expect(request.request.body).toEqual({});
    expect(request.request.headers.get('Content-Type')).toBe('application/json');
    request.flush({});
  });
  it('omits a hidden moderator role from a partial delegated-capability update', () => {
    service
      .updateRoles('participant/a', {
        closed_alpha_participant: false,
        is_site_admin: true,
      })
      .subscribe();
    const request = http.expectOne('/api/v1/admin/users/participant%2Fa/roles');
    expect(request.request.method).toBe('PATCH');
    expect(request.request.body).toEqual({
      closed_alpha_participant: false,
      is_site_admin: true,
    });
    expect(request.request.body).not.toHaveProperty('is_community_moderator');
    request.flush({
      user_id: 'participant/a',
      closed_alpha_participant: false,
      is_site_admin: true,
      is_community_moderator: true,
    });
  });
});
