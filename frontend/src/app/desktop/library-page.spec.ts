import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { describe, expect, it, vi } from 'vitest';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { DesktopCatalogue } from './catalogue';
import { LibraryPage } from './library-page';
import { DesktopWorkspace } from './workspace';

describe('Library project link', () => {
  function render(mobile = false) {
    const file = new File(['backup'], 'backup.zip');
    const pickPortableZip = vi
      .fn<NativeRuntimeService['pickPortableZip']>()
      .mockResolvedValue({ path: file.name, file });
    const saveBlob = vi.fn<NativeRuntimeService['saveBlob']>().mockResolvedValue(false);
    const inspectPortableZip = vi
      .fn()
      .mockResolvedValue({ names: ['Garage'], collections: 1, items: 1, photos: 1 });
    const workspace = {
      libraries: () => [{ id: 'one', name: 'Garage' }],
      active: () => 'one',
      storage: { inspectPortableZip, exportPortableZip: async () => file },
    };
    const openExternal = vi.fn<NativeRuntimeService['openExternal']>().mockResolvedValue(true);
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: MOBILE_WORKSPACE, useValue: mobile },
        { provide: NativeRuntimeService, useValue: { openExternal, pickPortableZip, saveBlob } },
        { provide: DesktopWorkspace, useValue: workspace },
        { provide: DesktopCatalogue, useValue: { pack: async () => ({}) } },
      ],
    });
    const fixture = TestBed.createComponent(LibraryPage);
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    const link = page.querySelector<HTMLAnchorElement>('a[href="https://t.me/omaverstas"]');
    return { fixture, page, link, openExternal, pickPortableZip, saveBlob, inspectPortableZip };
  }

  it.each([true, false])(
    'only offers separate catalogue downloads on desktop (mobile=%s)',
    (mobile) => {
      const { page } = render(mobile);
      expect(page.querySelector('#offline-title')).toBeTruthy();
      expect(!!page.querySelector('.update-actions button')).toBe(!mobile);
    },
  );

  it('only opens the channel on request and keeps the library in the desktop window', () => {
    const { link, openExternal } = render();
    expect(link?.textContent).toContain('Telegram channel');
    expect(link?.textContent).toContain('@omaverstas');
    expect(openExternal).not.toHaveBeenCalled();
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    link!.dispatchEvent(click);
    expect(click.defaultPrevented).toBe(true);
    expect(openExternal).toHaveBeenCalledExactlyOnceWith('https://t.me/omaverstas');
  });

  it('shows a browser error and clears it after a successful retry', async () => {
    const { fixture, link, page, openExternal } = render();
    openExternal.mockRejectedValueOnce(new Error('Cannot open browser'));
    link!.click();
    await fixture.whenStable();
    expect(page.querySelector('[role="alert"]')?.textContent).toContain('Could not open the link');
    link!.click();
    await fixture.whenStable();
    expect(openExternal).toHaveBeenCalledTimes(2);
    expect(page.querySelector('[role="alert"]')).toBeNull();
  });

  it('focuses the mobile ZIP error, then the successful preview, and clears it on cancellation', async () => {
    const { fixture, page, pickPortableZip, inspectPortableZip } = render(true);
    const choose = page.querySelector<HTMLButtonElement>('.panels button.outline')!;
    inspectPortableZip.mockRejectedValueOnce(new Error('LOCAL_RESTORE_FORMAT'));
    choose.click();
    await fixture.whenStable();
    expect(document.activeElement).toBe(page.querySelector('[role="alert"]'));
    choose.click();
    await fixture.whenStable();
    expect(page.querySelector('[role="alert"]')).toBeNull();
    expect(document.activeElement).toBe(page.querySelector('.zip-result'));
    expect(document.activeElement?.textContent).toContain('Garage');
    pickPortableZip.mockResolvedValueOnce(null);
    choose.click();
    await fixture.whenStable();
    expect(page.querySelector('.zip-result')).toBeNull();
  });

  it('replaces a pending import with one save action, allows retry, then drops the focus target', async () => {
    const { fixture, page, saveBlob } = render(true);
    page.querySelector<HTMLButtonElement>('.panels button.outline')!.click();
    await fixture.whenStable();
    page.querySelector<HTMLButtonElement>('.panels button[title]')!.click();
    await fixture.whenStable();
    const save = page.querySelector<HTMLButtonElement>('.phone-share')!;
    expect(page.querySelectorAll('.zip-result')).toHaveLength(1);
    expect(document.activeElement).toBe(save.closest('.zip-result'));
    save.click();
    await fixture.whenStable();
    expect(save.isConnected).toBe(true);
    saveBlob.mockResolvedValueOnce(true);
    save.click();
    await fixture.whenStable();
    expect(page.querySelector('.zip-result')).toBeNull();
    expect(saveBlob).toHaveBeenCalledTimes(2);
  });

  it('uses the local calendar day in the ZIP name just after midnight', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    try {
      vi.setSystemTime(new Date(2026, 11, 30, 0, 15));
      const { fixture, page, saveBlob } = render(true);
      page.querySelector<HTMLButtonElement>('.panels button[title]')!.click();
      await fixture.whenStable();
      page.querySelector<HTMLButtonElement>('.phone-share')!.click();
      await fixture.whenStable();
      expect(saveBlob).toHaveBeenCalledWith(expect.any(Blob), 'OMA-Verstas-2026-12-30.zip');
    } finally {
      vi.useRealTimers();
    }
  });

  it('keeps focus on desktop while previewing a ZIP', async () => {
    const { fixture, page } = render();
    const choose = page.querySelector<HTMLButtonElement>('.panels button.outline')!;
    choose.focus();
    choose.click();
    await fixture.whenStable();
    expect(page.querySelector('.zip-result')).toBeTruthy();
    expect(document.activeElement).toBe(choose);
  });

  it('leaves the mobile channel link to the settings page', () => {
    expect(render(true).link).toBeNull();
  });
});
