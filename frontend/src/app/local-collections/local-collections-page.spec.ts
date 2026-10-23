import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { LocalCollectionService } from '../core/local-collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { LocalCollectionsPage } from './local-collections-page';

describe('LocalCollectionsPage native shell', () => {
  let fixture: ComponentFixture<LocalCollectionsPage>;
  let storage: {
    listCollections: ReturnType<typeof vi.fn>;
    storageEstimate: ReturnType<typeof vi.fn>;
    listItems: ReturnType<typeof vi.fn>;
    stats: ReturnType<typeof vi.fn>;
  };
  let native: { isNative: boolean; openExternal: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    storage = {
      listCollections: vi.fn().mockResolvedValue([]),
      storageEstimate: vi.fn().mockResolvedValue({ usage: 1024, quota: 1024 * 1024 }),
      listItems: vi.fn().mockResolvedValue([]),
      stats: vi.fn().mockResolvedValue(null),
    };
    native = {
      isNative: true,
      openExternal: vi.fn().mockResolvedValue(true),
    };
    await TestBed.configureTestingModule({
      imports: [LocalCollectionsPage],
      providers: [
        provideRouter([]),
        { provide: LocalCollectionService, useValue: storage },
        { provide: NativeRuntimeService, useValue: native },
      ],
    }).compileComponents();
  });

  it('uses native open/save controls and keeps account storage visibly separate', async () => {
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Your collection, stored on this device');
    expect(root.textContent).toContain('Choose Portable ZIP');
    expect(root.querySelector('input[type="file"][accept*="zip"]')).toBeNull();

    const accountButton = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Use account storage'),
    );
    accountButton?.click();
    await fixture.whenStable();
    expect(native.openExternal).toHaveBeenCalledWith('https://omaverstas.com/en/login');
  });

  it('shows a recoverable error surface when native storage cannot be opened', async () => {
    storage.listCollections.mockRejectedValue(new Error('BROKEN_NATIVE_STORAGE'));
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    fixture.detectChanges();

    const alert = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('local operation could not be completed');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Restore Portable ZIP on this device',
    );
  });
});
