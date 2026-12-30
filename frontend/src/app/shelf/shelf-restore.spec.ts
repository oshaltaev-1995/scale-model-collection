import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { CollectionService } from '../core/collection.service';
import { ShelfReports } from './shelf-reports';
import { RestoreJob, TransferService } from '../core/transfer.service';
import { ShelfRestore } from './shelf-restore';

describe('Collection ZIP restore', () => {
  const ready = {
    id: 'preview-1',
    filename: 'my-copy.zip',
    status: 'ready_to_apply',
    source_sha256: 'a'.repeat(64),
    preview: {
      sections: { collection: 2, duplicates: 1, archive: 3, trash: 0 },
      existing_items: 1,
      photos: 7,
    },
    result: {},
  };
  const completed = {
    ...ready,
    status: 'completed',
    result: { items_created: 6, photos_restored: 7 },
  };
  function setup(preview = ready.preview as RestoreJob['preview']) {
    const transfers = {
      listRestores: vi.fn(() => of([])),
      createRestore: vi.fn(() => of({ job: { id: ready.id }, upload: { maximum_bytes: 1024 } })),
      uploadRestore: vi.fn(() => of(null)),
      finalizeRestore: vi.fn(() => of({ ...ready, preview })),
      applyRestore: vi.fn(() => of(completed)),
      getRestore: vi.fn(() => of(completed)),
    };
    TestBed.configureTestingModule({
      providers: [{ provide: TransferService, useValue: transfers }],
    });
    const fixture = TestBed.createComponent(ShelfRestore);
    const root = fixture.nativeElement as HTMLElement;
    const select = (name: string) => {
      const picker = root.querySelector('input[type=file]')!;
      Object.defineProperty(picker, 'files', {
        value: [new File(['test'], name)],
        configurable: true,
      });
      picker.dispatchEvent(new Event('change'));
      fixture.detectChanges();
    };
    fixture.detectChanges();
    return { root, select, transfers, fixture };
  }
  it.each([false, true])(
    'explains account transfer on both tabs and flags a non-empty collection (%s)',
    async (nonempty) => {
      const transfers = { listRestores: vi.fn(() => of([])), createRestore: vi.fn() };
      TestBed.configureTestingModule({
        providers: [
          provideRouter([]),
          { provide: TransferService, useValue: transfers },
          {
            provide: CollectionService,
            useValue: {
              shelfHistory: () =>
                of(nonempty ? [{ id: 'mine', name: 'My model', section: 'collection' }] : []),
            },
          },
        ],
      });
      const fixture = TestBed.createComponent(ShelfReports);
      const root = fixture.nativeElement as HTMLElement;
      fixture.detectChanges();
      const panel = root.querySelector('dialog')!;
      panel.showModal = () => {
        panel.open = true;
      };
      root.querySelectorAll<HTMLButtonElement>('.tool')[1].click();
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(panel.textContent).toContain('transfer it to another account');
      expect(panel.textContent).toContain('original photos');
      panel.querySelectorAll<HTMLButtonElement>('.backup-switch button')[1].click();
      fixture.detectChanges();
      expect(panel.textContent).toContain('sign in to another account');
      expect(panel.textContent).toContain('without unzipping');
      expect(panel.querySelector('.overlap') !== null).toBe(nonempty);
      expect(transfers.createRestore).not.toHaveBeenCalled();
    },
  );
  it('warns about duplicate expenses even without a detected overlap when the shelf has models', () => {
    const { select, fixture, root } = setup({ ...ready.preview, existing_items: 0 });
    fixture.componentRef.setInput('hasItems', true);
    select('my-copy.zip');
    expect(root.querySelector('.confirm')?.textContent).toContain('duplicate models and expenses');
    expect(
      root.querySelector<HTMLButtonElement>('.shelf-actions button:last-child')?.disabled,
    ).toBe(true);
  });
  it('only previews a ZIP and keeps the original collection unchanged on cancel', () => {
    const { root, select, transfers, fixture } = setup();
    select('models.xlsx');
    expect(transfers.createRestore).not.toHaveBeenCalled();
    select('my-copy.zip');
    expect(transfers.uploadRestore).toHaveBeenCalledTimes(1);
    expect(root.querySelector('.overlap')?.textContent).toContain('1');
    expect(Array.from(root.querySelectorAll('dd'), (e) => e.textContent)).toEqual([
      '2',
      '1',
      '3',
      '0',
      '7',
    ]);
    expect(
      root.querySelector<HTMLButtonElement>('.shelf-actions button:last-child')!.disabled,
    ).toBe(true);
    root.querySelector<HTMLButtonElement>('.outline')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.pick')).toBeTruthy();
    expect(transfers.applyRestore).not.toHaveBeenCalled();
  });
  it('does not offer to restore a previously applied archive', () => {
    const { root, select, transfers } = setup({ ...ready.preview, already_restored: true });
    select('renamed.zip');
    expect(root.querySelector('[role=alert]')?.textContent).toContain('already');
    expect(root.querySelector('input[type=checkbox]')).toBeNull();
    expect(transfers.applyRestore).not.toHaveBeenCalled();
  });
  it('rechecks the original job after a lost response and never reapplies it', () => {
    const { root, select, transfers, fixture } = setup();
    const done = vi.fn();
    fixture.componentInstance.completed.subscribe(done);
    transfers.applyRestore.mockReturnValueOnce(throwError(() => ({ status: 503 })));
    select('my-copy.zip');
    root.querySelector<HTMLInputElement>('input[type=checkbox]')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.shelf-actions button:last-child')!.click();
    fixture.detectChanges();
    expect(transfers.applyRestore).toHaveBeenCalledExactlyOnceWith(
      ready.id,
      ready.source_sha256,
      null,
    );
    expect(transfers.getRestore).toHaveBeenCalledExactlyOnceWith(ready.id);
    expect(done).toHaveBeenCalledTimes(1);
    expect(root.textContent).toContain('Backup restored');
  });
});
