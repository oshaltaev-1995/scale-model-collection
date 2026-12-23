import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Meta, Title } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';

import { LocaleService } from '../core/locale.service';
import { AppsPage } from './apps-page';
import { APP_PLATFORM_RELEASES } from './apps-platform.config';

describe('AppsPage', () => {
  let fixture: ComponentFixture<AppsPage>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [AppsPage],
      providers: [provideRouter([]), { provide: LocaleService, useValue: { current: 'en' } }],
    }).compileComponents();
    fixture = TestBed.createComponent(AppsPage);
    fixture.detectChanges();
  });

  afterEach(() => {
    document.head.querySelector('link[rel="canonical"]')?.remove();
  });

  it('presents every client without rendering unverified native download links', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('OMA VERSTAS for macOS');
    expect(root.textContent).toContain('OMA VERSTAS for iPhone');
    expect(root.textContent).toContain('OMA VERSTAS in your browser');
    expect(root.querySelectorAll('.platform-card a')).toHaveLength(0);
    expect(root.querySelectorAll('.availability')).toHaveLength(2);
    expect(root.querySelector('a[href="/login"]')?.textContent).toContain('Open web version');
    expect(
      [...root.querySelectorAll('section')]
        .find((section) => section.querySelector('h2'))
        ?.querySelector('h2')?.textContent,
    ).toContain('OMA VERSTAS in your browser');
    expect(APP_PLATFORM_RELEASES.macos.publicUrl).toBeNull();
    expect(APP_PLATFORM_RELEASES.ios.publicUrl).toBeNull();
  });

  it('states the storage boundary and automatic-sync limitation', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Data and photos stay on the device.');
    expect(text).toContain('do not yet synchronize automatically');
    expect(text).toContain('Portable ZIP');
  });

  it('sets localized runtime metadata and a canonical public URL', () => {
    expect(TestBed.inject(Title).getTitle()).toBe('OMA VERSTAS apps — macOS, iPhone and Web');
    expect(TestBed.inject(Meta).getTag("property='og:image'")?.content).toBe(
      'https://omaverstas.com/brand/oma-verstas-social-preview.png',
    );
    expect(document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href).toBe(
      'https://omaverstas.com/en/apps',
    );
  });
});
