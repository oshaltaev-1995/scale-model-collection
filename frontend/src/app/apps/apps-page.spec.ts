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

  it('announces one desktop purchase with no payment or installer links', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('macOS and Windows');
    expect(root.textContent).toContain('iPhone and Android');
    expect(root.textContent).toContain('₽499');
    expect(root.textContent).toContain('one-time price');
    expect(root.querySelectorAll('a,button')).toHaveLength(1);
    expect(root.querySelector('a')?.getAttribute('href')).toBe('/catalogue');
    expect(APP_PLATFORM_RELEASES.macos.publicUrl).toBeNull();
    expect(APP_PLATFORM_RELEASES.windows.publicUrl).toBeNull();
    expect(APP_PLATFORM_RELEASES.ios.publicUrl).toBeNull();
  });

  it('explains the local storage and manual transfer boundary', () => {
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('photos will stay on your computer');
    expect(text).toContain('will not sync automatically');
    expect(text).toContain('ZIP backup');
  });

  it('sets localized runtime metadata and a canonical public URL', () => {
    expect(TestBed.inject(Title).getTitle()).toBe(
      'OMA VERSTAS apps — macOS, Windows, iPhone and Android',
    );
    expect(TestBed.inject(Meta).getTag("property='og:image'")?.content).toBe(
      'https://omaverstas.com/brand/oma-verstas-social-preview.png',
    );
    expect(document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href).toBe(
      'https://omaverstas.com/en/apps',
    );
  });
});
