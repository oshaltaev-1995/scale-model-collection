import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { Subject, of } from 'rxjs';
import { afterEach, vi } from 'vitest';

import {
  CatalogueLogoOperation,
  CatalogueLogoLocaleScope,
  CatalogueLogoService,
  CatalogueLogoTarget,
  CatalogueLogoTargetDetail,
  CatalogueLogoTargetSearch,
} from '../core/catalogue-logo.service';
import { AuthService } from '../core/auth.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueLogoPage } from './catalogue-logo-page';

const TARGET = {
  kind: 'manufacturer' as const,
  key: '11111111-1111-4111-8111-111111111111',
  label: 'Example manufacturer',
  parent_label: null,
  editorial_state: 'published',
};

const TARGET_B = {
  ...TARGET,
  key: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  label: 'Second manufacturer',
};

const TARGET_A2: CatalogueLogoTarget = {
  ...TARGET,
  key: 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  label: 'Old Alpha result',
};

const OPERATION: CatalogueLogoOperation = {
  id: '22222222-2222-4222-8222-222222222222',
  operation_kind: 'activate',
  locale_scope: 'default',
  target_kind: TARGET.kind,
  target_key: TARGET.key,
  logo_id: '33333333-3333-4333-8333-333333333333',
  expected_active_logo_id: null,
  status: 'succeeded',
  result_code: 'CATALOGUE_LOGO_ACTIVATED',
  failure_code: null,
  retryable: false,
  reconciliation_required: false,
  activated_at: '2026-10-28T10:00:00Z',
  verified_at: '2026-10-28T10:00:01Z',
  completed_at: '2026-10-28T10:00:01Z',
  created_at: '2026-10-28T10:00:00Z',
  updated_at: '2026-10-28T10:00:01Z',
};

const EMPTY_DETAIL: CatalogueLogoTargetDetail = {
  target: TARGET,
  locale_scope: 'default',
  active: null,
  history: [],
  history_next_cursor: null,
  latest_operation: null,
};

const ACTIVE_DETAIL: CatalogueLogoTargetDetail = {
  ...EMPTY_DETAIL,
  active: {
    id: '44444444-4444-4444-8444-444444444444',
    status: 'active',
    locale_scope: 'default',
    original_filename: 'current.png',
    rights_basis: 'own_work',
    public_attribution: 'OMA VERSTAS',
    preview_state: 'available',
    preview_url: 'https://storage.test/current.webp',
    preview_expires_at: '2026-10-28T11:00:00Z',
    created_at: '2026-10-28T10:00:00Z',
    technical: {
      logo_id: '44444444-4444-4444-8444-444444444444',
      content_sha256: 'a'.repeat(64),
      width: 900,
      height: 600,
    },
  },
};

const DETAIL_B: CatalogueLogoTargetDetail = {
  ...EMPTY_DETAIL,
  target: TARGET_B,
};

interface PageHarness {
  selectTarget(key: string): void;
  changeTargetKind(kind: string): void;
  changeLocaleScope(scope: CatalogueLogoLocaleScope): void;
  loadMoreHistory(): Promise<void>;
  localeScope: CatalogueLogoLocaleScope;
  history: () => CatalogueLogoTargetDetail['history'];
  historyNextCursor: () => string | null;
  disableDialogOpen: () => boolean;
  searchTargets(query: string): void;
  loadMoreTargets(): Promise<void>;
  chooseFile(event: Event): void;
  chooseLogo(): void;
  cancelEditing(): void;
  saveAndActivate(): Promise<void>;
  resumeOperation(): Promise<void>;
  startNewAttempt(): void;
  invalidateReview(): void;
  rightsBasisChanged(): void;
  confirmRights(confirmed: boolean): void;
  legalNoteChanged(): void;
  loadOperation(id: string): Promise<void>;
  canSubmit(): boolean;
  canDeleteLogo(): boolean;
  openDisableDialog(): void;
  confirmDisable(): Promise<void>;
  detail: () => CatalogueLogoTargetDetail | null;
  operation: () => CatalogueLogoOperation | null;
  editing: () => boolean;
  newAttemptRequired: () => boolean;
  busy: () => boolean;
  error: () => string;
  notice: () => string;
  targets: () => CatalogueLogoTarget[];
  targetNextCursor: () => string | null;
  targetLoading: () => boolean;
  publicPreviewLoading: () => boolean;
  previewUrl: () => string | null;
  targetKey: string;
  targetKind: 'manufacturer' | 'series' | 'manufacturer_group';
  selectedFile: File | null;
  rightsBasis: string;
  rightsConfirmed: boolean;
  sourceUrl: string;
  rightsHolder: string;
  author: string;
  usageContext: string;
  legalNote: string;
  publicAttribution: string;
  sha256(file: File): Promise<string>;
}

describe('CatalogueLogoPage', () => {
  let fixture: ComponentFixture<CatalogueLogoPage>;
  let catalogue: {
    getManufacturer: ReturnType<typeof vi.fn>;
    getSeries: ReturnType<typeof vi.fn>;
    listManufacturerGroups: ReturnType<typeof vi.fn>;
  };
  let api: {
    searchTargets: ReturnType<typeof vi.fn>;
    getTarget: ReturnType<typeof vi.fn>;
    getOperation: ReturnType<typeof vi.fn>;
    createUploadIntent: ReturnType<typeof vi.fn>;
    resumeUpload: ReturnType<typeof vi.fn>;
    finalizeOperation: ReturnType<typeof vi.fn>;
    retryVerification: ReturnType<typeof vi.fn>;
    disable: ReturnType<typeof vi.fn>;
    clearTarget: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    catalogue = {
      getManufacturer: vi.fn(() => of({ manufacturer: { logo_url: null } })),
      getSeries: vi.fn(() => of({ series: { logo_url: null } })),
      listManufacturerGroups: vi.fn(() => of({ items: [] })),
    };
    api = {
      searchTargets: vi.fn(() => of({ items: [TARGET, TARGET_B], next_cursor: null, limit: 20 })),
      getTarget: vi.fn(() => of(EMPTY_DETAIL)),
      getOperation: vi.fn(() => of(OPERATION)),
      createUploadIntent: vi.fn(() =>
        of(uploadIntent({ ...OPERATION, status: 'awaiting_upload' })),
      ),
      resumeUpload: vi.fn(() =>
        of({
          ...uploadIntent({ ...OPERATION, status: 'awaiting_upload' }),
          expected_content_sha256: '0'.repeat(64),
        }),
      ),
      finalizeOperation: vi.fn(() => of(OPERATION)),
      retryVerification: vi.fn(() => of(OPERATION)),
      clearTarget: vi.fn(() =>
        of({
          ...OPERATION,
          operation_kind: 'clear',
          logo_id: ACTIVE_DETAIL.active!.id,
          result_code: 'CATALOGUE_LOGO_CLEARED',
        }),
      ),
      disable: vi.fn(() =>
        of({
          ...OPERATION,
          operation_kind: 'disable',
          logo_id: ACTIVE_DETAIL.active!.id,
          expected_active_logo_id: ACTIVE_DETAIL.active!.id,
          result_code: 'CATALOGUE_LOGO_DISABLED',
        }),
      ),
    };
    Object.defineProperty(URL, 'createObjectURL', {
      configurable: true,
      value: vi.fn(() => 'blob:logo-preview'),
    });
    Object.defineProperty(URL, 'revokeObjectURL', {
      configurable: true,
      value: vi.fn(),
    });
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve({ ok: true })),
    );

    await TestBed.configureTestingModule({
      imports: [CatalogueLogoPage],
      providers: [
        provideRouter([]),
        { provide: CatalogueLogoService, useValue: api },
        { provide: CatalogueService, useValue: catalogue },
        { provide: AuthService, useValue: { user: signal({ is_owner_admin: true }) } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueLogoPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    TestBed.resetTestingModule();
  });

  function page(): PageHarness {
    return fixture.componentInstance as unknown as PageHarness;
  }

  async function selectTarget(detail: CatalogueLogoTargetDetail = EMPTY_DETAIL): Promise<void> {
    api.getTarget.mockReturnValue(of(detail));
    page().selectTarget(detail.target.key);
    await fixture.whenStable();
    fixture.detectChanges();
  }

  function selectFile(file: File): void {
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>(
      'input[type="file"]',
    )!;
    Object.defineProperty(input, 'files', { configurable: true, value: [file] });
    input.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
  }

  function completeOwnWork(file = pngFile('new.png')): void {
    selectFile(file);
    const component = page();
    component.rightsBasis = 'own_work';
    component.author = 'Owner artist';
    component.usageContext = 'Exact Catalogue navigation use.';
    component.legalNote = 'Owner reviewed this exact local file.';
    component.rightsConfirmed = true;
    fixture.detectChanges();
  }

  async function reviewContextChange(choice: 'Stay' | 'Leave without saving'): Promise<void> {
    fixture.detectChanges();
    const dialog = (fixture.nativeElement as HTMLElement).querySelector('[role=alertdialog]');
    expect(dialog?.textContent).toContain('Unsaved changes');
    [...dialog!.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === choice)!
      .click();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  function changeContext(choice: 'category' | 'target' | 'language'): void {
    const root = fixture.nativeElement as HTMLElement;
    if (choice === 'target') {
      root.querySelector<HTMLInputElement>('[role=combobox]')!.dispatchEvent(new Event('focus'));
      fixture.detectChanges();
      [...root.querySelectorAll<HTMLElement>('[role=option]')]
        .find((option) => option.textContent?.includes(TARGET_B.label))!
        .click();
    } else {
      const selector = choice === 'category' ? '[name=logoTargetKind]' : '[name=logoLocaleScope]';
      const control = root.querySelector<HTMLSelectElement>(selector)!;
      control.value = choice === 'category' ? 'series' : 'en';
      control.dispatchEvent(new Event('change', { bubbles: true }));
    }
    fixture.detectChanges();
  }

  it('keeps malformed local preview readable without a broken image or hiding rights', async () => {
    await selectTarget(ACTIVE_DETAIL);
    completeOwnWork();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.proposed-preview img')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(root.querySelector('.proposed-preview img')).toBeNull();
    expect(root.querySelector('.proposed-preview')?.textContent).toContain('Preview unavailable');
    expect(root.querySelector('[name="logoRightsConfirmed"]')).not.toBeNull();
    expect(root.textContent).toContain('Current logo');
  });

  it('shows a compact current state before opening the replacement editor', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const root = fixture.nativeElement as HTMLElement;

    expect(root.querySelector('app-searchable-picker')).not.toBeNull();
    expect(root.querySelector<HTMLImageElement>('.current-stage img')?.src).toContain(
      'current.webp',
    );
    expect(root.textContent).toContain('Replace logo');
    expect(root.querySelector('.logo-editor')).toBeNull();
    expect(root.textContent).not.toContain('Refresh status');
    expect(root.textContent).toContain('Category');
    expect(root.textContent).toContain('Manufacturer');
    expect(root.querySelector('.picker-selection:not(.sr-only)')).toBeNull();
  });

  it('protects a selected local logo until cancellation or a successful save', async () => {
    await selectTarget();
    const dirty = vi.fn();
    fixture.componentInstance.dirtyChange.subscribe(dirty);
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
    selectFile(pngFile('unsaved-logo.png'));
    expect(dirty).toHaveBeenLastCalledWith(true);
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    page().cancelEditing();
    fixture.detectChanges();
    expect(dirty).toHaveBeenLastCalledWith(false);
    completeOwnWork();
    await page().saveAndActivate();
    fixture.detectChanges();
    expect(dirty).toHaveBeenLastCalledWith(false);
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
  });

  it('lets the administrator stay with a local logo and guards a browser reload', async () => {
    await selectTarget();
    const component = fixture.componentInstance;
    expect(component.canDeactivate('/catalogue')).toBe(true);
    selectFile(pngFile('keep-this-logo.png'));
    const pending = component.canDeactivate('/catalogue');
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const dialog = root.querySelector('[role=alertdialog]');
    expect(dialog?.textContent).toContain('Unsaved changes');
    [...dialog!.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === 'Stay')!
      .click();
    fixture.detectChanges();
    expect(await pending).toBe(false);
    expect(page().selectedFile?.name).toBe('keep-this-logo.png');
    const reload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(true);
    page().cancelEditing();
    const cleanReload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(cleanReload);
    expect(cleanReload.defaultPrevented).toBe(false);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
  });

  it.each(['category', 'target', 'language'] as const)(
    'reviews a dirty %s choice before changing the exact logo context',
    async (choice) => {
      await selectTarget(ACTIVE_DETAIL);
      await vi.waitFor(() => expect(page().targets()).toContainEqual(TARGET_B));
      const file = pngFile('keep-reviewed-logo.png');
      completeOwnWork(file);
      const currentDetail = page().detail();
      const readsBefore = api.getTarget.mock.calls.length;
      const hash = vi.spyOn(page(), 'sha256');
      const navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const root = fixture.nativeElement as HTMLElement;

      const expectPreserved = () => {
        expect(page().targetKind).toBe('manufacturer');
        expect(page().targetKey).toBe(TARGET.key);
        expect(page().localeScope).toBe('default');
        expect(page().selectedFile).toBe(file);
        expect(page().previewUrl()).toBe('blob:logo-preview');
        expect(page().rightsBasis).toBe('own_work');
        expect(page().rightsConfirmed).toBe(true);
        expect(page().author).toBe('Owner artist');
        expect(page().legalNote).toBe('Owner reviewed this exact local file.');
        expect(page().detail()).toBe(currentDetail);
        expect(root.querySelector<HTMLSelectElement>('[name=logoTargetKind]')!.value).toBe(
          'manufacturer',
        );
        expect(root.querySelector<HTMLSelectElement>('[name=logoLocaleScope]')!.value).toBe(
          'default',
        );
        expect(root.querySelector<HTMLInputElement>('[role=combobox]')!.placeholder).toBe(
          TARGET.label,
        );
        expect(api.getTarget).toHaveBeenCalledTimes(readsBefore);
        expect(navigation).not.toHaveBeenCalled();
        expect(URL.revokeObjectURL).not.toHaveBeenCalled();
      };
      const expectNoWrite = () => {
        expect(hash).not.toHaveBeenCalled();
        expect(api.createUploadIntent).not.toHaveBeenCalled();
        expect(api.finalizeOperation).not.toHaveBeenCalled();
        expect(api.clearTarget).not.toHaveBeenCalled();
        expect(api.disable).not.toHaveBeenCalled();
        expect(fetch).not.toHaveBeenCalled();
      };

      changeContext(choice);
      expectPreserved();
      expectNoWrite();
      await reviewContextChange('Stay');
      expectPreserved();
      expectNoWrite();
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);

      api.getTarget.mockImplementation((_kind, key, _cursor, scope) =>
        of(scoped(scope, key === TARGET_B.key ? DETAIL_B : EMPTY_DETAIL)),
      );
      changeContext(choice);
      await reviewContextChange('Leave without saving');
      expect(page().targetKind).toBe(choice === 'category' ? 'series' : 'manufacturer');
      expect(page().targetKey).toBe(
        choice === 'category' ? '' : choice === 'target' ? TARGET_B.key : TARGET.key,
      );
      expect(page().localeScope).toBe(choice === 'language' ? 'en' : 'default');
      expect(page().selectedFile).toBeNull();
      expect(page().previewUrl()).toBeNull();
      expect(page().rightsConfirmed).toBe(false);
      expect(page().editing()).toBe(false);
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(false);
      expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:logo-preview');
      expect(navigation).toHaveBeenCalledOnce();
      expectNoWrite();
    },
  );

  it('guards another logo URL even when it shares the editor pathname', async () => {
    await selectTarget();
    const file = pngFile('same-editor-navigation.png');
    completeOwnWork(file);
    const pending = fixture.componentInstance.canDeactivate(
      `/catalogue/logos?kind=manufacturer&target=${TARGET_B.key}&locale_scope=en`,
    );
    await reviewContextChange('Stay');
    expect(await pending).toBe(false);
    expect(page().targetKey).toBe(TARGET.key);
    expect(page().selectedFile).toBe(file);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
  });

  it('keeps saving URL updates inside the reviewed target without a leave prompt', async () => {
    await selectTarget();
    completeOwnWork();
    const component = fixture.componentInstance;
    const navigation = vi
      .spyOn(TestBed.inject(Router), 'navigate')
      .mockImplementation((_commands, extras) => {
        const params = new URLSearchParams();
        for (const [key, value] of Object.entries(extras?.queryParams ?? {})) {
          if (value !== null && value !== undefined) params.set(key, String(value));
        }
        expect(component.canDeactivate(`/ru/catalogue/logos?${params}`)).toBe(true);
        return Promise.resolve(true);
      });

    await page().saveAndActivate();
    fixture.detectChanges();
    expect(navigation).toHaveBeenCalled();
    expect(component.leaveState.open()).toBe(false);
    expect(api.createUploadIntent).toHaveBeenCalledOnce();
    expect(api.finalizeOperation).toHaveBeenCalledOnce();
    expect(page().selectedFile).toBeNull();
  });

  it('keeps a selected standalone logo on locale Stay and consumes only its approved unload', async () => {
    await selectTarget();
    const file = pngFile('language-draft.png');
    completeOwnWork(file);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const pending = navigation.request();
    await reviewContextChange('Stay');
    expect(await pending).toBe(false);
    expect(page().selectedFile).toBe(file);
    expect(page().rightsConfirmed).toBe(true);
    expect(page().previewUrl()).toBe('blob:logo-preview');
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    const leave = navigation.request();
    await reviewContextChange('Leave without saving');
    expect(await leave).toBe(true);
    expect(navigation.armUnload()).toBe(true);
    const approved = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(approved);
    expect(approved.defaultPrevented).toBe(false);
    const ordinary = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(ordinary);
    expect(ordinary.defaultPrevented).toBe(true);
    navigation.cancel();
  });
  it('uses a natural-height text fallback instead of an empty logo frame', async () => {
    await selectTarget(EMPTY_DETAIL);
    const root = fixture.nativeElement as HTMLElement;

    expect(root.querySelector('.current-stage')).toBeNull();
    expect(root.querySelector('.no-logo-state')).not.toBeNull();
    expect(root.textContent).toContain(
      'Choose a transparent PNG, JPEG or WebP file when it is ready.',
    );
    expect(root.textContent).toContain('Add logo');
  });

  it('discards an obsolete load-more page after the query changes', async () => {
    const oldLoadMore = new Subject<CatalogueLogoTargetSearch>();
    api.searchTargets.mockImplementation(({ q, cursor }: { q: string; cursor?: string | null }) => {
      if (cursor === 'alpha-next') return oldLoadMore;
      if (q === 'Alpha') {
        return of({ items: [TARGET], next_cursor: 'alpha-next', limit: 20 });
      }
      if (q === 'Beta') {
        return of({ items: [TARGET_B], next_cursor: 'beta-next', limit: 20 });
      }
      return of({ items: [TARGET, TARGET_B], next_cursor: null, limit: 20 });
    });

    page().searchTargets('Alpha');
    await vi.waitFor(() => expect(page().targetNextCursor()).toBe('alpha-next'));
    const oldRequest = page().loadMoreTargets();
    await vi.waitFor(() => expect(page().targetLoading()).toBe(true));

    page().searchTargets('Beta');
    await vi.waitFor(() => {
      expect(
        page()
          .targets()
          .map((target) => target.key),
      ).toEqual([TARGET_B.key]);
      expect(page().targetNextCursor()).toBe('beta-next');
      expect(page().targetLoading()).toBe(false);
    });

    oldLoadMore.next({ items: [TARGET_A2], next_cursor: 'alpha-third', limit: 20 });
    oldLoadMore.complete();
    await oldRequest;

    expect(
      page()
        .targets()
        .map((target) => target.key),
    ).toEqual([TARGET_B.key]);
    expect(page().targetNextCursor()).toBe('beta-next');
    expect(page().targetLoading()).toBe(false);
    expect(page().error()).toBe('');
  });

  it('keeps legal confirmation explicit and shows only conditional statutory fields', async () => {
    await selectTarget();
    selectFile(pngFile('statutory.png'));
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const rights = root.querySelector<HTMLSelectElement>('[name="logoRights"]')!;
    rights.value = 'statutory_exception';
    rights.dispatchEvent(new Event('change', { bubbles: true }));
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page().editing()).toBe(true);
    expect(page().selectedFile?.name).toBe('statutory.png');
    expect(page().rightsBasis).toBe('statutory_exception');
    expect(page().operation()).toBeNull();
    expect(root.querySelector('[name="logoSource"]')).not.toBeNull();
    expect(root.querySelector('[name="logoAuthor"]')).not.toBeNull();
    expect(root.querySelector('[name="logoAttribution"]')).not.toBeNull();
    expect(root.querySelector('[name="logoRightsHolder"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('[name="logoRightsConfirmed"]')?.checked).toBe(
      false,
    );
  });

  it('uploads one immutable reviewed command through the primary action', async () => {
    await selectTarget();
    completeOwnWork();
    expect(page().canSubmit()).toBe(true);

    await page().saveAndActivate();
    fixture.detectChanges();

    const command = api.createUploadIntent.mock.calls[0][0];
    expect(command.target_key).toBe(TARGET.key);
    expect(command.expected_active_logo_id).toBeNull();
    expect(command.rights_confirmed).toBe(true);
    expect(command.expected_content_sha256).toMatch(/^[a-f0-9]{64}$/);
    expect(fetch).toHaveBeenCalledOnce();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Logo saved and activated',
    );
  });

  it('clears an obsolete terminal success when a new edit or file starts', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const noticeSignal = (
      fixture.componentInstance as unknown as {
        notice: { set(value: string): void };
      }
    ).notice;
    noticeSignal.set('Logo activated');

    page().chooseLogo();
    expect(page().notice()).toBe('');

    noticeSignal.set('Logo activated');
    selectFile(pngFile('replacement.png'));
    expect(page().notice()).toBe('');
  });

  it('ignores an obsolete target detail response that arrives last', async () => {
    const first = new Subject<CatalogueLogoTargetDetail>();
    const second = new Subject<CatalogueLogoTargetDetail>();
    api.getTarget.mockImplementation((_kind: string, key: string) =>
      key === TARGET.key ? first : second,
    );

    page().selectTarget(TARGET.key);
    page().selectTarget(TARGET_B.key);
    second.next(DETAIL_B);
    second.complete();
    await Promise.resolve();
    first.next(EMPTY_DETAIL);
    first.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page().targetKey).toBe(TARGET_B.key);
    expect(page().detail()?.target.key).toBe(TARGET_B.key);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(TARGET_B.label);
  });

  it('captures target, file and rights before delayed hashing', async () => {
    await selectTarget();
    const originalFile = pngFile('reviewed.png');
    completeOwnWork(originalFile);
    let releaseHash!: (value: string) => void;
    const delayedHash = new Promise<string>((resolve) => {
      releaseHash = resolve;
    });
    vi.spyOn(page(), 'sha256').mockReturnValue(delayedHash);

    const saving = page().saveAndActivate();
    await vi.waitFor(() => expect(page().busy()).toBe(true));
    page().targetKey = TARGET_B.key;
    page().rightsBasis = 'generated';
    page().selectedFile = pngFile('changed.png');
    releaseHash('b'.repeat(64));
    await saving;

    expect(api.createUploadIntent.mock.calls[0][0]).toMatchObject({
      target_kind: TARGET.kind,
      target_key: TARGET.key,
      filename: originalFile.name,
      rights_basis: 'own_work',
      author: 'Owner artist',
    });
  });

  it('invalidates confirmation when the reviewed file, rights or target changes', async () => {
    await selectTarget();
    completeOwnWork();
    expect(page().rightsConfirmed).toBe(true);

    page().rightsBasis = 'generated';
    page().invalidateReview();
    expect(page().rightsConfirmed).toBe(false);
    page().rightsConfirmed = true;
    selectFile(pngFile('other.png'));
    expect(page().rightsConfirmed).toBe(false);
    page().rightsConfirmed = true;
    page().selectTarget(TARGET_B.key);
    expect(page().rightsConfirmed).toBe(true);
    await reviewContextChange('Leave without saving');
    expect(page().rightsConfirmed).toBe(false);
  });

  it('uses a new idempotency key only after an explicit stale new attempt', async () => {
    await selectTarget(ACTIVE_DETAIL);
    completeOwnWork(pngFile('same-file.png'));
    const stale = {
      ...OPERATION,
      expected_active_logo_id: ACTIVE_DETAIL.active!.id,
      status: 'stale' as const,
      result_code: 'CATALOGUE_LOGO_ACTIVE_STALE',
      failure_code: 'CATALOGUE_LOGO_ACTIVE_STALE',
    };
    api.finalizeOperation.mockReturnValueOnce(of(stale)).mockReturnValueOnce(of(OPERATION));

    await page().saveAndActivate();
    const firstKey = api.createUploadIntent.mock.calls[0][0].idempotency_key;
    expect(page().newAttemptRequired()).toBe(true);
    expect(page().selectedFile?.name).toBe('same-file.png');

    page().startNewAttempt();
    expect(page().rightsConfirmed).toBe(false);
    page().rightsConfirmed = true;
    await page().saveAndActivate();
    const secondKey = api.createUploadIntent.mock.calls[1][0].idempotency_key;
    expect(secondKey).not.toBe(firstKey);
  });

  it('resumes an interrupted exact upload without creating a new intent', async () => {
    await selectTarget();
    const file = pngFile('recover.png');
    selectFile(file);
    const checksum = await page().sha256(file);
    const pending = { ...OPERATION, status: 'awaiting_upload' as const };
    // Signals are callable objects; use the real setter exposed at runtime.
    const operationSignal = (
      fixture.componentInstance as unknown as {
        operation: { set(value: CatalogueLogoOperation): void };
      }
    ).operation;
    operationSignal.set(pending);
    api.getOperation.mockReturnValue(of(pending));
    api.resumeUpload.mockReturnValue(
      of({ ...uploadIntent(pending), expected_content_sha256: checksum }),
    );

    await page().resumeOperation();

    expect(api.resumeUpload).toHaveBeenCalledWith(OPERATION.id);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    expect(fetch).toHaveBeenCalledOnce();
    expect(api.finalizeOperation).toHaveBeenCalledOnce();
  });

  it('keeps repeated preview verification failure as a successful activation', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const previewUnavailable = {
      ...OPERATION,
      status: 'succeeded_preview_unavailable' as const,
      result_code: 'CATALOGUE_LOGO_ACTIVATED_PREVIEW_UNAVAILABLE',
      failure_code: 'CATALOGUE_LOGO_PREVIEW_UNAVAILABLE',
      retryable: true,
    };
    const operationSignal = (
      fixture.componentInstance as unknown as {
        operation: { set(value: CatalogueLogoOperation): void };
      }
    ).operation;
    operationSignal.set(previewUnavailable);
    api.getOperation.mockReturnValue(of(previewUnavailable));
    api.retryVerification.mockReturnValue(of(previewUnavailable));

    await page().resumeOperation();
    await page().resumeOperation();

    expect(api.retryVerification).toHaveBeenCalledTimes(2);
    expect(api.finalizeOperation).not.toHaveBeenCalled();
    expect(page().error()).toBe('');
    expect(page().notice()).toContain('Logo activated');
  });

  it('clears only the reviewed target, language and active version after confirmation', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.disable-action')!.click();
    fixture.detectChanges();
    root
      .querySelector<HTMLElement>('[role="dialog"]')!
      .querySelector<HTMLButtonElement>('.danger')!
      .click();
    await vi.waitFor(() => expect(api.clearTarget).toHaveBeenCalledOnce());
    expect(api.clearTarget).toHaveBeenCalledWith(
      TARGET.kind,
      TARGET.key,
      expect.objectContaining({
        locale_scope: 'default',
        expected_active_logo_id: ACTIVE_DETAIL.active!.id,
      }),
    );
    expect(api.disable).not.toHaveBeenCalled();
  });

  function scoped(
    scope: CatalogueLogoLocaleScope,
    detail = EMPTY_DETAIL,
  ): CatalogueLogoTargetDetail {
    return {
      ...detail,
      locale_scope: scope,
      active: detail.active ? { ...detail.active, locale_scope: scope } : null,
      history: detail.history.map((row) => ({ ...row, locale_scope: scope })),
      latest_operation: detail.latest_operation
        ? { ...detail.latest_operation, locale_scope: scope }
        : null,
    };
  }

  it('clears every reviewed language slot only after an explicit discard', async () => {
    const oldHistory = {
      ...ACTIVE_DETAIL.active!,
      actor_label: 'Owner',
      result_code: null,
      failure_code: null,
      disabled_at: null,
    };
    await selectTarget({
      ...ACTIVE_DETAIL,
      history: [oldHistory],
      history_next_cursor: 'old-cursor',
      latest_operation: { ...OPERATION, status: 'awaiting_upload' },
    });
    completeOwnWork();
    const root = fixture.nativeElement as HTMLElement;
    const scope = root.querySelector<HTMLSelectElement>('#logo-locale-scope')!;
    expect(scope.value).toBe('default');
    expect(root.textContent).toContain(
      'A general logo may be used until you save or delete a language logo.',
    );
    const pending = new Subject<CatalogueLogoTargetDetail>();
    api.getTarget.mockReturnValueOnce(pending);
    scope.value = 'en';
    scope.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(page().localeScope).toBe('default');
    expect(page().selectedFile?.name).toBe('new.png');
    expect(page().rightsConfirmed).toBe(true);
    await reviewContextChange('Leave without saving');
    expect(page().localeScope).toBe('en');
    expect(page().detail()).toBeNull();
    expect(page().history()).toEqual([]);
    expect(page().historyNextCursor()).toBeNull();
    expect(page().operation()).toBeNull();
    expect(page().selectedFile).toBeNull();
    expect(page().rightsConfirmed).toBe(false);
    expect(page().editing()).toBe(false);
    expect(page().disableDialogOpen()).toBe(false);
    expect(api.getTarget).toHaveBeenLastCalledWith(TARGET.kind, TARGET.key, undefined, 'en');
    pending.next(scoped('en'));
    pending.complete();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(page().detail()?.locale_scope).toBe('en');
    expect(URL.revokeObjectURL).toHaveBeenCalled();
  });

  it('ignores late old-language details even when the target UUID is unchanged', async () => {
    const old = new Subject<CatalogueLogoTargetDetail>();
    const current = new Subject<CatalogueLogoTargetDetail>();
    api.getTarget.mockImplementation(
      (_kind: string, _key: string, _cursor: unknown, scope: string) =>
        scope === 'en' ? current : old,
    );
    page().selectTarget(TARGET.key);
    page().changeLocaleScope('en');
    current.next(scoped('en'));
    current.complete();
    old.next({ ...ACTIVE_DETAIL, latest_operation: OPERATION });
    old.complete();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(page().detail()?.locale_scope).toBe('en');
    expect(page().detail()?.active).toBeNull();
    expect(page().operation()).toBeNull();
  });

  it('activates only the reviewed English slot and locks language selection while saving', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const english = scoped('en', ACTIVE_DETAIL);
    english.active = { ...english.active!, id: '55555555-5555-4555-8555-555555555555' };
    api.getTarget.mockReturnValue(of(english));
    page().changeLocaleScope('en');
    await fixture.whenStable();
    const englishOperation = { ...OPERATION, locale_scope: 'en' as const };
    api.createUploadIntent.mockReturnValue(
      of(uploadIntent({ ...englishOperation, status: 'awaiting_upload' })),
    );
    api.finalizeOperation.mockReturnValue(of(englishOperation));
    completeOwnWork();
    expect(page().canSubmit()).toBe(true);
    let release!: (value: string) => void;
    vi.spyOn(page(), 'sha256').mockReturnValue(
      new Promise<string>((resolve) => {
        release = resolve;
      }),
    );
    const saving = page().saveAndActivate();
    fixture.detectChanges();
    expect(page().busy()).toBe(true);
    await vi.waitFor(() =>
      expect(
        (fixture.nativeElement as HTMLElement).querySelector<HTMLSelectElement>(
          '#logo-locale-scope',
        )!.disabled,
      ).toBe(true),
    );
    page().changeLocaleScope('ru');
    page().changeTargetKind('series');
    page().selectTarget(TARGET_B.key);
    expect(page().localeScope).toBe('en');
    expect(page().targetKind).toBe('manufacturer');
    expect(page().targetKey).toBe(TARGET.key);
    expect(page().selectedFile?.name).toBe('new.png');
    expect(page().rightsConfirmed).toBe(true);
    expect(fixture.componentInstance.leaveState.open()).toBe(false);
    release('c'.repeat(64));
    await saving;
    fixture.detectChanges();
    expect(api.createUploadIntent.mock.calls[0][0]).toMatchObject({
      locale_scope: 'en',
      expected_active_logo_id: english.active.id,
    });
    expect(fetch).toHaveBeenCalledOnce();
    expect(page().operation()?.locale_scope).toBe('en');
    expect(page().notice()).toContain('saved and activated');
  });

  it('refuses to recover or resume an operation from another language', async () => {
    await selectTarget();
    api.getTarget.mockReturnValue(of(scoped('en')));
    page().changeLocaleScope('en');
    await fixture.whenStable();
    api.getOperation.mockReturnValue(of({ ...OPERATION, status: 'awaiting_upload' }));
    await page().loadOperation(OPERATION.id);
    expect(page().operation()).toBeNull();
    expect(page().error()).toContain('another logo language');
    (
      fixture.componentInstance as unknown as {
        operation: { set(value: CatalogueLogoOperation): void };
      }
    ).operation.set({ ...OPERATION, status: 'awaiting_upload' });
    const count = api.getOperation.mock.calls.length;
    await page().resumeOperation();
    expect(api.getOperation).toHaveBeenCalledTimes(count);
    expect(api.resumeUpload).not.toHaveBeenCalled();
    expect(api.finalizeOperation).not.toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it('checks resumed upload response language before sending the saved file', async () => {
    await selectTarget();
    api.getTarget.mockReturnValue(of(scoped('en')));
    page().changeLocaleScope('en');
    await fixture.whenStable();
    const pending = {
      ...OPERATION,
      locale_scope: 'en' as const,
      status: 'awaiting_upload' as const,
    };
    (
      fixture.componentInstance as unknown as {
        operation: { set(value: CatalogueLogoOperation): void };
      }
    ).operation.set(pending);
    selectFile(pngFile('same.png'));
    api.getOperation.mockReturnValue(of(pending));
    // Deliberately wrong default-language response for an English operation.
    api.resumeUpload.mockReturnValue(
      of({
        ...uploadIntent({ ...OPERATION, status: 'awaiting_upload' }),
        expected_content_sha256: '0'.repeat(64),
      }),
    );
    await page().resumeOperation();
    expect(page().error()).toContain('another logo language');
    expect(fetch).not.toHaveBeenCalled();
    expect(api.finalizeOperation).not.toHaveBeenCalled();
  });

  it('keeps history cursors and clear commands inside the selected language', async () => {
    const english = scoped('en', ACTIVE_DETAIL);
    english.active = { ...english.active!, id: '55555555-5555-4555-8555-555555555555' };
    english.history_next_cursor = 'english-cursor';
    await selectTarget();
    api.getTarget.mockReturnValue(of(english));
    page().changeLocaleScope('en');
    await fixture.whenStable();
    api.getTarget.mockReturnValueOnce(of({ ...english, history_next_cursor: null }));
    await page().loadMoreHistory();
    expect(api.getTarget).toHaveBeenLastCalledWith(TARGET.kind, TARGET.key, 'english-cursor', 'en');
    api.clearTarget.mockReturnValue(
      of({
        ...OPERATION,
        locale_scope: 'en',
        operation_kind: 'clear',
        logo_id: english.active.id,
      }),
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.disable-action')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role="dialog"] .danger')!.click();
    await vi.waitFor(() => expect(api.clearTarget).toHaveBeenCalledOnce());
    expect(api.clearTarget).toHaveBeenCalledWith(
      TARGET.kind,
      TARGET.key,
      expect.objectContaining({ locale_scope: 'en', expected_active_logo_id: english.active.id }),
    );
    expect(api.clearTarget.mock.calls[0][2].expected_active_logo_id).not.toBe(
      ACTIVE_DETAIL.active!.id,
    );
    expect(api.disable).not.toHaveBeenCalled();
  });

  it('rejects a saved operation that belongs to another selected target', async () => {
    await selectTarget(DETAIL_B);
    await page().loadOperation(OPERATION.id);

    expect(page().operation()).toBeNull();
    expect(page().error()).toContain('another Catalogue target');
  });
  async function embedded(
    target: CatalogueLogoTarget = TARGET,
    detail = EMPTY_DETAIL,
    locale?: 'ru' | 'en',
  ) {
    api.getTarget.mockImplementation((kind, key, _cursor, locale) =>
      of(scoped(locale, { ...detail, target: { ...target, kind, key } })),
    );
    const child = TestBed.createComponent(CatalogueLogoPage);
    child.componentRef.setInput('embeddedTarget', { kind: target.kind, key: target.key });
    child.componentRef.setInput('authorName', 'Mila');
    if (locale) child.componentRef.setInput('embeddedLocale', locale);
    child.detectChanges();
    await child.whenStable();
    if (TestBed.inject(AuthService).user()?.is_owner_admin) {
      await vi.waitFor(() => {
        const inline = child.componentInstance as unknown as PageHarness;
        expect(inline.detail()).not.toBeNull();
        expect(inline.publicPreviewLoading()).toBe(false);
      });
    }
    child.detectChanges();
    return child;
  }

  it.each(['manufacturer', 'series'] as const)(
    'keeps a staged logo when the new %s receives its ID and clears it on a later switch',
    async (kind) => {
      fixture.destroy();
      api.getTarget.mockClear();
      const child = await embedded({ ...TARGET, kind, key: '' }, EMPTY_DETAIL, 'ru');
      const inline = child.componentInstance as unknown as PageHarness;
      expect(api.getTarget).not.toHaveBeenCalled();
      const file = pngFile('new-logo.png');
      inline.chooseFile({ target: { files: [file] } } as unknown as Event);
      child.detectChanges();
      expect(inline.selectedFile).toBe(file);
      expect(child.nativeElement.textContent).not.toContain('Save the record');
      child.nativeElement.querySelector('.editor-heading .info-trigger').click();
      child.detectChanges();
      expect(child.nativeElement.querySelector('[role=note]').textContent).toContain(
        'Save the record',
      );
      child.componentRef.setInput('embeddedTarget', { kind, key: TARGET.key });
      child.detectChanges();
      await child.whenStable();
      child.detectChanges();
      expect(api.getTarget).toHaveBeenLastCalledWith(kind, TARGET.key, undefined, 'ru');
      expect(inline.selectedFile).toBe(file);
      expect(inline.editing()).toBe(true);
      expect(child.nativeElement.textContent).not.toContain('Save the record');
      child.componentRef.setInput('embeddedTarget', { kind, key: TARGET_B.key });
      child.detectChanges();
      await child.whenStable();
      expect(inline.selectedFile).toBeNull();
      child.destroy();
    },
  );

  it('keeps an inline target fixed and never rewrites its parent metadata route', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    // Cancel the standalone picker's debounced search before testing the embedded editor.
    fixture.destroy();
    api.searchTargets.mockClear();
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    expect(api.getTarget).toHaveBeenLastCalledWith(TARGET.kind, TARGET.key, undefined, 'en');
    expect(child.nativeElement.querySelector('.target-picker')).toBeNull();
    expect(child.nativeElement.querySelector('.breadcrumb')).toBeNull();
    expect(api.searchTargets).not.toHaveBeenCalled();
    inline.selectTarget(TARGET_B.key);
    expect(inline.targetKey).toBe(TARGET.key);
    inline.changeLocaleScope('ru');
    await child.whenStable();
    child.detectChanges();
    expect(api.getTarget).toHaveBeenLastCalledWith(TARGET.kind, TARGET.key, undefined, 'ru');
    expect(navigate).not.toHaveBeenCalled();
    child.destroy();
  });

  it('shows the actual public language logo without inventing activation metadata', async () => {
    catalogue.getManufacturer.mockReturnValue(
      of({ manufacturer: { logo_url: '/api/v1/preview/logos/current-en.webp' } }),
    );
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    const root = child.nativeElement as HTMLElement;
    expect(catalogue.getManufacturer).toHaveBeenLastCalledWith(TARGET.key, 'en');
    expect(root.querySelector<HTMLImageElement>('.current-stage img')?.getAttribute('src')).toBe(
      '/api/v1/preview/logos/current-en.webp',
    );
    expect(root.textContent).not.toContain('Shown in the Catalogue');
    expect(root.textContent).toContain('Replace logo');
    expect(root.querySelector('.disable-action')?.textContent).toContain('Delete logo');
    expect(inline.detail()?.active).toBeNull();
    expect(inline.history()).toEqual([]);
    inline.chooseLogo();
    child.detectChanges();
    expect(root.querySelector('.logo-editor')).toBeNull();
    inline.chooseFile({ target: { files: [pngFile('replacement.png')] } } as unknown as Event);
    child.detectChanges();
    expect(root.querySelector('.image-comparison .image-card img')?.getAttribute('src')).toBe(
      '/api/v1/preview/logos/current-en.webp',
    );
    expect(root.querySelector('.editor-heading')?.textContent).toContain('Replace logo');
    child.destroy();
  });

  it('loads the configured group projection instead of manufacturing a UUID logo', async () => {
    const target: CatalogueLogoTarget = {
      ...TARGET,
      kind: 'manufacturer_group',
      key: 'deagostini',
    };
    catalogue.listManufacturerGroups.mockReturnValue(
      of({
        items: [
          { key: 'other', logo_url: '/other.webp' },
          { key: target.key, logo_url: '/deag-en.webp' },
        ],
      }),
    );
    const child = await embedded(target);
    expect(catalogue.listManufacturerGroups).toHaveBeenLastCalledWith('en');
    expect(catalogue.getManufacturer).not.toHaveBeenCalled();
    expect(child.nativeElement.querySelector('.current-stage img')?.getAttribute('src')).toBe(
      '/deag-en.webp',
    );
    child.destroy();
  });

  it('does not resurrect a public fallback after recorded local disable or pending mutation', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/old.webp' } }));
    const history = {
      ...ACTIVE_DETAIL.active!,
      actor_label: 'Owner',
      result_code: null,
      failure_code: null,
      disabled_at: '2026-12-12T20:00:00Z',
      status: 'disabled',
    };
    const disabled = await embedded(TARGET, { ...EMPTY_DETAIL, history: [history] });
    expect(catalogue.getManufacturer).not.toHaveBeenCalled();
    expect(disabled.nativeElement.querySelector('.public-current-logo')).toBeNull();
    disabled.destroy();
    const pending = await embedded(TARGET, {
      ...EMPTY_DETAIL,
      latest_operation: { ...OPERATION, status: 'processing' },
    });
    expect(catalogue.getManufacturer).not.toHaveBeenCalled();
    expect(pending.nativeElement.querySelector('.public-current-logo')).toBeNull();
    pending.destroy();
  });

  it('ignores a late public preview after switching language and never infers a General slot', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/en.webp' } }));
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    const delayed = new Subject<{ manufacturer: { logo_url: string } }>();
    catalogue.getManufacturer.mockReturnValueOnce(delayed);
    inline.changeLocaleScope('ru');
    await vi.waitFor(() =>
      expect(catalogue.getManufacturer).toHaveBeenLastCalledWith(TARGET.key, 'ru'),
    );
    inline.changeLocaleScope('en');
    await child.whenStable();
    delayed.next({ manufacturer: { logo_url: '/old-ru.webp' } });
    delayed.complete();
    await child.whenStable();
    child.detectChanges();
    expect(child.nativeElement.querySelector('.current-stage img')?.getAttribute('src')).toBe(
      '/en.webp',
    );
    const calls = catalogue.getManufacturer.mock.calls.length;
    inline.changeLocaleScope('default');
    await child.whenStable();
    child.detectChanges();
    expect(catalogue.getManufacturer.mock.calls.length).toBe(calls);
    expect(child.nativeElement.querySelector('.public-current-logo')).toBeNull();
    child.destroy();
  });

  it('keeps an unavailable public preview honest and permits replacement', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/missing.webp' } }));
    const child = await embedded();
    child.nativeElement.querySelector('.current-stage img').dispatchEvent(new Event('error'));
    child.detectChanges();
    expect(child.nativeElement.querySelector('.current-stage img')).toBeNull();
    expect(child.nativeElement.textContent).toContain('Preview unavailable');
    expect(child.nativeElement.textContent).not.toContain('Shown in the Catalogue');
    expect(child.nativeElement.textContent).toContain('Replace logo');
    child.destroy();
  });

  it('shows a fixed language card without a locale selector or a usage badge', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/ru.webp' } }));
    const child = await embedded(TARGET, EMPTY_DETAIL, 'ru');
    const inline = child.componentInstance as unknown as PageHarness;
    const root = child.nativeElement as HTMLElement;
    expect(api.getTarget).toHaveBeenLastCalledWith(TARGET.kind, TARGET.key, undefined, 'ru');
    expect(root.querySelector('.language-heading h3')?.textContent).toBe('RU');
    expect(root.querySelector('select[name="logoLocaleScope"]')).toBeNull();
    expect(root.querySelector('.locale-help')).toBeNull();
    expect(root.querySelector('.status-chip')).toBeNull();
    expect(root.querySelector('.language-heading app-info-disclosure')).not.toBeNull();
    inline.changeLocaleScope('en');
    expect(inline.localeScope).toBe('ru');
    child.destroy();
  });

  it('selects and previews a file locally before the separate Save logo action creates an intent', async () => {
    const child = await embedded(TARGET, EMPTY_DETAIL, 'ru');
    const inline = child.componentInstance as unknown as PageHarness;
    const root = child.nativeElement as HTMLElement;
    inline.chooseLogo();
    child.detectChanges();
    expect(inline.editing()).toBe(false);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    inline.chooseFile({ target: { files: [pngFile('selected-ru.png')] } } as unknown as Event);
    inline.rightsBasis = 'generated';
    inline.rightsBasisChanged();
    inline.confirmRights(true);
    child.detectChanges();
    expect(root.querySelector('.proposed-preview img')?.getAttribute('src')).toBe(
      'blob:logo-preview',
    );
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    const save = root.querySelector<HTMLButtonElement>('.activation-actions button[type=submit]')!;
    expect(save.textContent?.trim()).toBe('Save logo');
    expect(save.disabled).toBe(false);
    api.createUploadIntent.mockReturnValue(
      of(uploadIntent({ ...OPERATION, locale_scope: 'ru', status: 'awaiting_upload' })),
    );
    api.finalizeOperation.mockReturnValue(of({ ...OPERATION, locale_scope: 'ru' }));
    await inline.saveAndActivate();
    expect(api.createUploadIntent).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        locale_scope: 'ru',
        filename: 'selected-ru.png',
        expected_active_logo_id: null,
      }),
    );
    child.destroy();
  });

  it('clears a fallback-only logo and shows the server-confirmed empty state', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/ru.webp' } }));
    const child = await embedded(TARGET, EMPTY_DETAIL, 'ru');
    const inline = child.componentInstance as unknown as PageHarness;
    inline.openDisableDialog();
    child.detectChanges();
    expect(child.nativeElement.querySelector('[role=dialog]')).not.toBeNull();
    expect(api.clearTarget).not.toHaveBeenCalled();
    const clear = {
      ...OPERATION,
      operation_kind: 'clear' as const,
      locale_scope: 'ru' as const,
      logo_id: null,
    };
    api.clearTarget.mockReturnValue(of(clear));
    api.getTarget.mockReturnValue(of({ ...scoped('ru'), cleared: true, latest_operation: clear }));
    await inline.confirmDisable();
    child.detectChanges();
    expect(api.clearTarget).toHaveBeenCalledWith(
      TARGET.kind,
      TARGET.key,
      expect.objectContaining({ locale_scope: 'ru', expected_active_logo_id: null }),
    );
    expect(child.nativeElement.querySelector('.current-stage img')).toBeNull();
    expect(
      child.nativeElement.querySelector('button.empty-logo-preview.upload-tile'),
    ).not.toBeNull();
    expect(child.nativeElement.querySelector('.history-section')).toBeNull();
    expect(child.nativeElement.textContent).toContain('Logo deleted');
    expect(inline.canDeleteLogo()).toBe(false);
    child.destroy();
  });

  it('honours a global cleared slot even when another Owner performed the deletion', async () => {
    catalogue.getManufacturer.mockReturnValue(of({ manufacturer: { logo_url: '/stale-ru.webp' } }));
    const child = await embedded(TARGET, { ...EMPTY_DETAIL, cleared: true }, 'ru');
    expect(catalogue.getManufacturer).not.toHaveBeenCalled();
    expect(
      child.nativeElement.querySelector('button.empty-logo-preview.upload-tile'),
    ).not.toBeNull();
    expect(child.nativeElement.querySelector('.history-section')).toBeNull();
    expect(child.nativeElement.querySelector('.current-stage img')).toBeNull();
    child.destroy();
  });

  it('records compact own-work attestation only after explicit confirmation for the selected file', async () => {
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    const file = pngFile('specific-logo.png');
    inline.chooseFile({ target: { files: [file] } } as unknown as Event);
    expect(inline.rightsBasis).toBe('');
    expect(inline.rightsConfirmed).toBe(false);
    inline.rightsBasis = 'own_work';
    inline.rightsBasisChanged();
    expect(inline.author).toBe('Mila');
    expect(inline.legalNote).toBe('');
    expect(inline.canSubmit()).toBe(false);
    inline.confirmRights(true);
    expect(inline.legalNote).toContain(file.name);
    expect(inline.usageContext).toContain(TARGET.label);
    expect(inline.canSubmit()).toBe(true);
    inline.legalNote = 'Custom evidence for this exact navigation artwork.';
    inline.legalNoteChanged();
    expect(inline.rightsConfirmed).toBe(false);
    inline.confirmRights(true);
    expect(inline.legalNote).toBe('Custom evidence for this exact navigation artwork.');
    inline.chooseFile({ target: { files: [pngFile('other.png')] } } as unknown as Event);
    expect(inline.rightsConfirmed).toBe(false);
    child.destroy();
  });

  it('discards generated attestation when its exact file or rights basis changes', async () => {
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    inline.chooseFile({ target: { files: [pngFile('first.png')] } } as unknown as Event);
    inline.rightsBasis = 'own_work';
    inline.rightsBasisChanged();
    inline.confirmRights(true);
    expect(inline.legalNote).toContain('first.png');
    inline.chooseFile({ target: { files: [pngFile('second.png')] } } as unknown as Event);
    expect(inline.rightsConfirmed).toBe(false);
    expect(inline.legalNote).toBe('');
    inline.confirmRights(true);
    expect(inline.legalNote).toContain('second.png');
    inline.rightsBasis = 'licensed';
    inline.rightsBasisChanged();
    expect(inline.legalNote).toBe('');
    expect(inline.rightsConfirmed).toBe(false);
    expect(inline.canSubmit()).toBe(false);
    child.destroy();
  });

  it('invalidates an inline file and ignores late details when its parent switches identities', async () => {
    const child = await embedded();
    const inline = child.componentInstance as unknown as PageHarness;
    inline.chooseFile({ target: { files: [pngFile('old-target.png')] } } as unknown as Event);
    inline.rightsBasis = 'own_work';
    inline.rightsBasisChanged();
    inline.confirmRights(true);
    const delayed = new Subject<CatalogueLogoTargetDetail>();
    api.getTarget.mockReturnValueOnce(delayed);
    inline.changeLocaleScope('ru');
    child.componentRef.setInput('embeddedTarget', { kind: TARGET_B.kind, key: TARGET_B.key });
    child.detectChanges();
    await child.whenStable();
    delayed.next(scoped('ru', EMPTY_DETAIL));
    delayed.complete();
    await child.whenStable();
    child.detectChanges();
    expect(inline.detail()?.target.key).toBe(TARGET_B.key);
    expect(inline.selectedFile).toBeNull();
    expect(inline.rightsBasis).toBe('');
    expect(inline.rightsConfirmed).toBe(false);
    expect(URL.revokeObjectURL).toHaveBeenCalled();
    child.destroy();
  });

  it('keeps two inline language controls independently labelled without duplicate IDs', async () => {
    const first = await embedded();
    const second = await embedded(TARGET_B);
    const a = first.nativeElement.querySelector(
      'select[name="logoLocaleScope"]',
    ) as HTMLSelectElement;
    const b = second.nativeElement.querySelector(
      'select[name="logoLocaleScope"]',
    ) as HTMLSelectElement;
    expect(a.id).not.toBe(b.id);
    expect(first.nativeElement.querySelector(`label[for="${a.id}"]`)).not.toBeNull();
    expect(second.nativeElement.querySelector(`label[for="${b.id}"]`)).not.toBeNull();
    first.destroy();
    second.destroy();
  });

  it('does not expose logo mutation forms or privileged reads to a Reviewer', async () => {
    (TestBed.inject(AuthService).user as unknown as ReturnType<typeof signal>).set({
      is_owner_admin: false,
    });
    api.getTarget.mockClear();
    api.searchTargets.mockClear();
    const child = await embedded();
    expect(child.nativeElement.querySelector('form')).toBeNull();
    expect(child.nativeElement.querySelector('input[type="file"]')).toBeNull();
    expect(api.getTarget).not.toHaveBeenCalled();
    expect(api.searchTargets).not.toHaveBeenCalled();
    child.destroy();
  });
});

function pngFile(name: string): File {
  return new File([new Uint8Array([1, 2, 3, 4])], name, { type: 'image/png' });
}

function uploadIntent(operation: CatalogueLogoOperation) {
  return {
    logo: {
      id: operation.logo_id,
      target_kind: TARGET.kind,
      target_key: TARGET.key,
      locale_scope: operation.locale_scope,
      status: 'awaiting_upload',
      original_filename: 'new.png',
      rights_basis: 'own_work',
      source_url: null,
      rights_holder: null,
      author: 'Owner',
      usage_context: 'Catalogue navigation context.',
      legal_note: 'Owner reviewed exact local file.',
      public_attribution: null,
      created_at: '2026-10-28T10:00:00Z',
    },
    operation,
    upload: {
      url: 'https://storage.test/upload',
      fields: { key: 'catalogue-logos/quarantine/exact' },
      expires_at: '2026-10-28T11:00:00Z',
      maximum_bytes: 20_000_000,
    },
  };
}
