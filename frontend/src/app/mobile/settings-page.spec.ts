import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { vi } from 'vitest';
import { LocaleService } from '../core/locale.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { DesktopWorkspace } from '../desktop/workspace';
import { MobileSettings } from './settings-page';

vi.mock('@tauri-apps/api/app', () => ({ getVersion: async () => '0.4.0' }));

describe('Mobile settings external links', () => {
  function render(current: 'ru' | 'en') {
    const openExternal = vi.fn<NativeRuntimeService['openExternal']>().mockResolvedValue(true);
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: LocaleService, useValue: { current } },
        { provide: NativeRuntimeService, useValue: { openExternal } },
        {
          provide: DesktopWorkspace,
          useValue: { libraries: () => [], storage: { storageEstimate: async () => ({}) } },
        },
      ],
    });
    const fixture = TestBed.createComponent(MobileSettings);
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    const button = (label: string) =>
      Array.from(page.querySelectorAll('button')).find((item) => item.textContent.includes(label))!;
    return { fixture, page, button, openExternal };
  }

  it('keeps offline help available and opens an empty support email only on request', async () => {
    const { fixture, page, openExternal, button } = render('ru');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(page.querySelector('.mobile-help')?.textContent).toContain('0.4.0');
    expect(page.querySelector('.mobile-help a[href="/library"]')).toBeTruthy();
    expect(openExternal).not.toHaveBeenCalled();
    const mail = button('support@omaverstas.com');
    openExternal.mockRejectedValueOnce(new Error('Unavailable'));
    mail.click();
    await fixture.whenStable();
    expect(page.querySelector('.mobile-help [role="alert"]')).toBeTruthy();
    expect(openExternal).toHaveBeenCalledExactlyOnceWith('mailto:support@omaverstas.com');
    mail.click();
    await fixture.whenStable();
    expect(page.querySelector('.mobile-help [role="alert"]')).toBeNull();
  });

  it.each(['ru', 'en'] as const)('opens Telegram only on request in %s', async (locale) => {
    const { fixture, button, openExternal } = render(locale);
    const channel = button('Telegram channel');
    expect(channel.textContent).toContain('@omaverstas');
    expect(openExternal).not.toHaveBeenCalled();
    channel.click();
    await fixture.whenStable();
    expect(openExternal).toHaveBeenCalledExactlyOnceWith('https://t.me/omaverstas');
    button('Contacts').click();
    await fixture.whenStable();
    expect(openExternal).toHaveBeenLastCalledWith(`https://omaverstas.com/${locale}/contacts`);
  });

  it('keeps the handle visible when the native opener fails and clears the error on retry', async () => {
    const { fixture, page, button, openExternal } = render('en');
    openExternal.mockRejectedValueOnce(new Error('Unavailable'));
    button('Telegram channel').click();
    await fixture.whenStable();
    expect(page.querySelector('[role="alert"]')).not.toBeNull();
    button('Telegram channel').click();
    await fixture.whenStable();
    expect(openExternal).toHaveBeenCalledTimes(2);
    expect(page.querySelector('[role="alert"]')).toBeNull();
  });
});
