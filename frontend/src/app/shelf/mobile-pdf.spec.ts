import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { CollectionService } from '../core/collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { TransferService } from '../core/transfer.service';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { ShelfPdf } from './shelf-pdf';
import { ShelfReports } from './shelf-reports';

function setup(report: boolean, mobile = true) {
  const saveBlob = vi.fn<(file: Blob, name: string) => Promise<boolean>>().mockResolvedValue(false);
  const api = {
    shelfHistory: () => of([]),
    shelf: (_page: number, _size: number, section: string) =>
      of(
        section === 'collection'
          ? { total: 1, items: [{ id: 'one', name: 'Model' }] }
          : { total: 0, items: [] },
      ),
  };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      { provide: MOBILE_WORKSPACE, useValue: mobile },
      { provide: NativeRuntimeService, useValue: { isNative: true, saveBlob } },
      { provide: CollectionService, useValue: api },
      { provide: TransferService, useValue: {} },
    ],
  });
  const f = report ? TestBed.createComponent(ShelfReports) : TestBed.createComponent(ShelfPdf);
  if (!report) {
    f.componentRef.setInput('section', 'collection');
    f.componentRef.setInput('total', 1);
    f.componentRef.setInput('list', false);
  }
  f.detectChanges();
  const root = f.nativeElement as HTMLElement;
  const panel = root.querySelector('dialog')!;
  panel.showModal = () => (panel.open = true);
  panel.close = () => {
    panel.open = false;
    panel.dispatchEvent(new Event('close'));
  };
  const button = (selector: string) => root.querySelector<HTMLButtonElement>(selector)!;
  const click = (selector: string) => {
    button(selector).click();
    f.detectChanges();
  };
  const open = async () => {
    click(report ? '.tool' : '.pdf');
    await f.whenStable();
    f.detectChanges();
  };
  const prepare = async () => {
    click('.prepare-pdf');
    await vi.waitFor(() => {
      f.detectChanges();
      expect(button('.save-pdf')).toBeTruthy();
    });
  };
  return { f, root, panel, saveBlob, button, click, open, prepare };
}

describe('Mobile PDF export', () => {
  const fonts = Object.getOwnPropertyDescriptor(document, 'fonts');
  beforeEach(() => {
    Object.defineProperty(document, 'fonts', { configurable: true, value: { load: vi.fn() } });
    vi.stubGlobal('Path2D', class {});
    vi.stubGlobal(
      'Image',
      class {
        decode = () => Promise.resolve();
      },
    );
    const pen = {
      scale: vi.fn(),
      beginPath: vi.fn(),
      roundRect: vi.fn(),
      clip: vi.fn(),
      fill: vi.fn(),
      drawImage: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      translate: vi.fn(),
      stroke: vi.fn(),
      measureText: () => ({ width: 10 }),
      fillText: vi.fn(),
    };
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
      pen as unknown as CanvasRenderingContext2D,
    );
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) =>
      done(new Blob(['page'])),
    );
  });
  afterEach(() => {
    if (fonts) Object.defineProperty(document, 'fonts', fonts);
    else Reflect.deleteProperty(document, 'fonts');
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  for (const report of [false, true]) {
    const kind = report ? 'analytics' : 'collection';
    it('saves the same ' + kind + ' PDF on a new tap after a dismissal or error', async () => {
      const { f, panel, saveBlob, click, open, prepare, root } = setup(report);
      await open();
      await prepare();
      expect(root.querySelector('.pdf-ready')).toBeTruthy();
      expect(saveBlob).not.toHaveBeenCalled();
      click('.save-pdf');
      // Must already have requested the native share sheet before the first await.
      expect(saveBlob).toHaveBeenCalledOnce();
      const [file, name] = saveBlob.mock.calls[0];
      expect(file.type).toBe('application/pdf');
      expect(name).toMatch(/\.pdf$/);
      await f.whenStable();
      f.detectChanges();
      expect(panel.open).toBe(true);
      saveBlob.mockRejectedValueOnce(new Error('Unavailable'));
      click('.save-pdf');
      await f.whenStable();
      f.detectChanges();
      expect(root.querySelector('[role=alert]')?.textContent).toContain('Could not save');
      saveBlob.mockResolvedValueOnce(true);
      click('.save-pdf');
      await f.whenStable();
      expect(saveBlob.mock.calls[2][0]).toBe(file);
      expect(panel.open).toBe(false);
      await open();
      expect(root.querySelector('.save-pdf')).toBeNull();
    });
    it('discards the ' + kind + ' file on closing and changing options', async () => {
      const { f, click, root, open, prepare, saveBlob } = setup(report);
      await open();
      await prepare();
      click(report ? '.periods button:last-child' : '.formats button:last-child');
      expect(root.querySelector('.save-pdf')).toBeNull();
      await prepare();
      const input = root.querySelector<HTMLInputElement | HTMLSelectElement>(
        report ? '.range input' : 'select',
      )!;
      input.value = report ? '2001-01-01' : 'collection';
      input.dispatchEvent(new Event(report ? 'input' : 'change'));
      f.detectChanges();
      expect(root.querySelector('.save-pdf')).toBeNull();
      await prepare();
      click('.close-dialog');
      await open();
      expect(root.querySelector('.save-pdf')).toBeNull();
      expect(saveBlob).not.toHaveBeenCalled();
    });
    it('ignores a late ' + kind + ' response after closing and reopening', async () => {
      const { f, panel, saveBlob, click, open, prepare, button } = setup(report);
      let finish!: (saved: boolean) => void;
      saveBlob.mockReturnValueOnce(new Promise<boolean>((resolve) => (finish = resolve)));
      await open();
      await prepare();
      click('.save-pdf');
      expect(button('.save-pdf').disabled).toBe(true);
      click('.save-pdf');
      expect(saveBlob).toHaveBeenCalledOnce();
      click('.close-dialog');
      await open();
      await prepare();
      finish(true);
      await f.whenStable();
      f.detectChanges();
      expect(panel.open).toBe(true);
      expect(button('.save-pdf').disabled).toBe(false);
      click('.save-pdf');
      expect(saveBlob.mock.calls[1][0]).not.toBe(saveBlob.mock.calls[0][0]);
    });
    it('retains the single-step desktop ' + kind + ' download', async () => {
      const { click, root, open, saveBlob } = setup(report, false);
      await open();
      expect(root.querySelector('.prepare-pdf')).toBeNull();
      click('.shelf-actions button:last-child');
      await vi.waitFor(() => expect(saveBlob).toHaveBeenCalledOnce());
      expect(root.querySelector('.save-pdf')).toBeNull();
    });
  }
});
