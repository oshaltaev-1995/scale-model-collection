import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';

import { API_BASE_URL } from '../core/api-base-url';
import { LegalPage } from './legal-page';

const configuration = {
  operator_name: 'Test operator',
  terms_version: '2026-11-17',
  privacy_policy_version: '2026-11-17',
  public_profile_consent_version: '2026-10-17',
  rkn_notification_status: 'registry_included',
};

describe('LegalPage', () => {
  let fixture: ComponentFixture<LegalPage>;
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [LegalPage],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: API_BASE_URL, useValue: '/api/v1' },
        { provide: ActivatedRoute, useValue: { snapshot: { data: { document: 'contacts' } } } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(LegalPage);
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it('renders distinct semantic email actions when contact channels are available', () => {
    http.expectOne('/api/v1/legal/configuration').flush({
      ...configuration,
      privacy_contact_email: 'privacy.requests.long-address@example.test',
    });
    fixture.detectChanges();

    const channels = fixture.nativeElement.querySelectorAll('.contact-channel');
    expect(channels).toHaveLength(2);
    expect(channels[0].textContent).toContain('Product support:');
    expect(channels[0].querySelector('a')?.getAttribute('href')).toBe(
      'mailto:support@omaverstas.com',
    );
    expect(channels[1].textContent).toContain('Privacy requests:');
    expect(channels[1].querySelector('a')?.getAttribute('href')).toBe(
      'mailto:privacy.requests.long-address@example.test',
    );
    expect(fixture.nativeElement.querySelector('.contact-unavailable')).toBeNull();
    const registry = fixture.nativeElement.querySelector('a[href*="operators-registry"]');
    expect(registry?.textContent).toBe('10-26-011557');
    expect(registry?.getAttribute('href')).toBe(
      'https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557',
    );
  });

  it('keeps a truthful bounded status when inbound channels are unavailable', () => {
    http.expectOne('/api/v1/legal/configuration').flush({
      ...configuration,
      privacy_contact_email: null,
    });
    fixture.detectChanges();

    const unavailable = fixture.nativeElement.querySelector('.contact-unavailable');
    expect(unavailable?.getAttribute('role')).toBe('status');
    expect(unavailable?.textContent).toContain('temporarily unavailable');
    expect(fixture.nativeElement.querySelector('.contact-channels')).toBeNull();
  });
});
