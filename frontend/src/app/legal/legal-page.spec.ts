import { LOCALE_ID } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute } from '@angular/router';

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

    function expectTelegramChannel(root: HTMLElement): void {
      const link = root.querySelector<HTMLAnchorElement>('a[href="https://t.me/omaverstas"]');
      expect(link?.textContent).toContain('Telegram channel');
      expect(link?.textContent).toContain('@omaverstas');
      expect(link?.target).toBe('_blank');
      expect(link?.rel).toContain('noopener');
      expect(link?.rel).toContain('noreferrer');
    }

    it('shows the Telegram channel separately from the support and privacy email links', () => {
      const root = create();
      http.expectOne('/api/v1/legal/configuration').flush({
        ...configuration,
        privacy_contact_email: 'privacy.requests.long-address@example.test',
      });
      fixture.detectChanges();
      const channels = root.querySelectorAll('.contact-channel');
      expect(channels).toHaveLength(3);
      expect(channels[0].textContent).toContain('Product support:');
      expect(channels[0].querySelector('a')?.getAttribute('href')).toBe(
        'mailto:support@omaverstas.com',
      );
      expect(channels[1].textContent).toContain('Privacy requests:');
      expect(channels[1].querySelector('a')?.getAttribute('href')).toBe(
        'mailto:privacy.requests.long-address@example.test',
      );
      expectTelegramChannel(root);
      expect(root.querySelector('.contact-unavailable')).toBeNull();
      expect(root.querySelector('.contact-loading')).toBeNull();
      expect(root.querySelector('form')).toBeNull();
      expect(root.querySelector('nav')).toBeNull();
      expect(root.textContent).toContain('Manage your account');
      expect(root.querySelector('a[href="/account"]')).toBeNull();
      const registry = root.querySelector('a[href*="operators-registry"]');
      expect(registry?.textContent).toBe('10-26-011557');
      expect(registry?.getAttribute('href')).toBe(
        'https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557',
      );
    });

    function expectStaticChannels(root: HTMLElement): void {
      expectTelegramChannel(root);
      const links = root.querySelectorAll('a[href^="mailto:"]');
      expect(links).toHaveLength(1);
      expect(links[0].getAttribute('href')).toBe('mailto:support@omaverstas.com');
      expect(links[0].textContent).toBe('support@omaverstas.com');
      expect(root.querySelector('form')).toBeNull();
    }

    it('offers product support while the privacy address is loading', () => {
      const root = create();
      expectStaticChannels(root);
      expect(root.querySelector('.contact-loading')?.getAttribute('role')).toBe('status');
      expect(root.querySelector('.contact-unavailable')).toBeNull();
      http
        .expectOne('/api/v1/legal/configuration')
        .flush({ ...configuration, privacy_contact_email: null });
    });

    it.each([null, '', '  '])(
      'keeps support visible for a missing privacy address (%j)',
      (address) => {
        const root = create();
        http
          .expectOne('/api/v1/legal/configuration')
          .flush({ ...configuration, privacy_contact_email: address });
        fixture.detectChanges();
        expectStaticChannels(root);
        const unavailable = root.querySelector('.contact-unavailable');
        expect(unavailable?.getAttribute('role')).toBe('status');
        expect(unavailable?.textContent).toContain('privacy requests is temporarily unavailable');
        expect(root.querySelector('.contact-loading')).toBeNull();
      },
    );

    it('keeps the support link without inventing a privacy address on a 503', () => {
      const root = create();
      http
        .expectOne('/api/v1/legal/configuration')
        .flush('Unavailable', { status: 503, statusText: 'Unavailable' });
      fixture.detectChanges();
      expectStaticChannels(root);
      expect(root.querySelector('.contact-unavailable')?.textContent).toContain(
        'privacy requests is temporarily unavailable',
      );
      expect(root.querySelector('.contact-loading')).toBeNull();
    });

    it('organises community guidelines by topic without a duplicate subtitle', () => {
      const root = create('community');
      expect(root.querySelector('.legal-hero .eyebrow')).toBeNull();
      expect(root.querySelectorAll('article > section > h2')).toHaveLength(5);
      expect(root.querySelector('article')?.textContent).toContain('Administrators review reports');
    });

    for (const [document, title, version] of [
      ['terms', 'Terms of Use', '2026-11-17'],
      ['privacy', 'Personal Data Processing Policy', '2026-11-17'],
      ['community', 'Community Guidelines', null],
    ] as const) {
      it(`keeps the existing ${document} document public, with one labelled hero and unchanged version`, () => {
        const root = create(document);
        http.expectNone('/api/v1/legal/configuration');
        expect(root.querySelector('a[href="https://t.me/omaverstas"]')).toBeNull();
        expect(root.querySelectorAll('h1')).toHaveLength(1);
        expect(root.querySelector('.legal-hero h1')?.textContent?.trim()).toBe(title);
        expect(root.querySelector('article')?.getAttribute('aria-labelledby')).toBe(
          'legal-document-title',
        );
        if (document === 'terms') {
          expect(root.querySelector('article > h2:first-child')?.textContent?.trim()).toBe(
            'General provisions',
          );
        }
        if (document === 'privacy') {
          const heading = root.querySelector('article > h2:first-child');
          expect(heading?.textContent?.trim()).toBe('Data controller');
          expect(heading?.nextElementSibling?.textContent).toContain('10-26-011557');
        }
        if (version)
          expect(root.querySelector('.legal-hero .eyebrow')?.textContent).toContain(version);
        expect(root.querySelectorAll('.legal-document h2').length).toBeGreaterThan(0);
        expect(root.querySelector('.legal-index')).toBeNull();
        expect(root.querySelector('nav')).toBeNull();
      });
    }
  });
}
