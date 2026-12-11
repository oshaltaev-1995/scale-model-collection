import { LOCALE_ID } from '@angular/core';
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

for (const locale of ['en', 'ru']) {
  describe(`LegalPage (${locale})`, () => {
    let fixture: ComponentFixture<LegalPage>;
    let http: HttpTestingController;
    let route: { snapshot: { data: { document: string } } };

    beforeEach(async () => {
      route = { snapshot: { data: { document: 'contacts' } } };
      await TestBed.configureTestingModule({
        imports: [LegalPage],
        providers: [
          provideHttpClient(),
          provideHttpClientTesting(),
          provideRouter([]),
          { provide: LOCALE_ID, useValue: locale },
          { provide: API_BASE_URL, useValue: '/api/v1' },
          { provide: ActivatedRoute, useValue: route },
        ],
      }).compileComponents();
      http = TestBed.inject(HttpTestingController);
    });

    afterEach(() => {
      fixture?.destroy();
      http.verify();
    });

    function create(document = 'contacts'): HTMLElement {
      route.snapshot.data.document = document;
      fixture = TestBed.createComponent(LegalPage);
      fixture.detectChanges();
      return fixture.nativeElement;
    }

    it('renders distinct semantic email actions from the configured contact channel', () => {
      const root = create();
      http.expectOne('/api/v1/legal/configuration').flush({
        ...configuration,
        privacy_contact_email: 'privacy.requests.long-address@example.test',
      });
      fixture.detectChanges();
      const channels = root.querySelectorAll('.contact-channel');
      expect(channels).toHaveLength(2);
      expect(channels[0].textContent).toContain('Product support:');
      expect(channels[0].querySelector('a')?.getAttribute('href')).toBe(
        'mailto:support@omaverstas.com',
      );
      expect(channels[1].textContent).toContain('Privacy requests:');
      expect(channels[1].querySelector('a')?.getAttribute('href')).toBe(
        'mailto:privacy.requests.long-address@example.test',
      );
      expect(root.querySelector('.contact-unavailable')).toBeNull();
      expect(root.querySelector('.contact-loading')).toBeNull();
      expect(root.querySelector('form')).toBeNull();
      const registry = root.querySelector('a[href*="operators-registry"]');
      expect(registry?.textContent).toBe('10-26-011557');
      expect(registry?.getAttribute('href')).toBe(
        'https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557',
      );
    });

    it('shows loading without inventing a contact channel before configuration arrives', () => {
      const root = create();
      expect(root.querySelector('.contact-loading')?.getAttribute('role')).toBe('status');
      expect(root.querySelector('.contact-channels')).toBeNull();
      expect(root.querySelector('.contact-unavailable')).toBeNull();
      http
        .expectOne('/api/v1/legal/configuration')
        .flush({ ...configuration, privacy_contact_email: null });
    });

    it('keeps a truthful bounded status when configured contact channels are unavailable', () => {
      const root = create();
      http
        .expectOne('/api/v1/legal/configuration')
        .flush({ ...configuration, privacy_contact_email: null });
      fixture.detectChanges();
      const unavailable = root.querySelector('.contact-unavailable');
      expect(unavailable?.getAttribute('role')).toBe('status');
      expect(unavailable?.textContent).toContain('temporarily unavailable');
      expect(root.querySelector('.contact-channels')).toBeNull();
    });

    it('reports a configuration request failure without showing a fake privacy address or send action', () => {
      const root = create();
      http
        .expectOne('/api/v1/legal/configuration')
        .flush('Unavailable', { status: 503, statusText: 'Unavailable' });
      fixture.detectChanges();
      expect(root.querySelector('.contact-unavailable')?.textContent).toContain(
        'temporarily unavailable',
      );
      expect(root.querySelector('a[href^="mailto:"]')).toBeNull();
      expect(root.querySelector('form')).toBeNull();
    });

    for (const [document, title, version] of [
      ['terms', 'Terms of Use', '2026-11-17'],
      ['privacy', 'Personal Data Processing Policy', '2026-11-17'],
      ['community', 'Community Guidelines', null],
    ] as const) {
      it(`keeps the existing ${document} document public, with one labelled hero and unchanged version`, () => {
        const root = create(document);
        http.expectNone('/api/v1/legal/configuration');
        expect(root.querySelectorAll('h1')).toHaveLength(1);
        expect(root.querySelector('.legal-hero h1')?.textContent?.trim()).toBe(title);
        expect(root.querySelector('article')?.getAttribute('aria-labelledby')).toBe(
          'legal-document-title',
        );
        if (version)
          expect(root.querySelector('.legal-hero .eyebrow')?.textContent).toContain(version);
        expect(root.querySelectorAll('.legal-document h2').length).toBeGreaterThan(0);
        const links = [...root.querySelectorAll('.legal-index a')].map((link) =>
          link.getAttribute('href'),
        );
        expect(links).toEqual(['/terms', '/privacy-policy', '/contacts']);
        expect(root.querySelector('.legal-index a[href="/community-guidelines"]')).toBeNull();
        if (document !== 'community') {
          expect(
            root.querySelector('.legal-index a[aria-current="page"]')?.getAttribute('href'),
          ).toBe(document === 'privacy' ? '/privacy-policy' : '/terms');
        }
      });
    }
  });
}
