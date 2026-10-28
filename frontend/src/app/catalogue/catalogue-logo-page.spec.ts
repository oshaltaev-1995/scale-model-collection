import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { afterEach, vi } from 'vitest';

import {
  CatalogueLogoOperation,
  CatalogueLogoService,
  CatalogueLogoTargetDetail,
} from '../core/catalogue-logo.service';
import { CatalogueLogoPage } from './catalogue-logo-page';

const TARGET = {
  kind: 'manufacturer' as const,
  key: '11111111-1111-4111-8111-111111111111',
  label: 'Example manufacturer',
  parent_label: null,
  editorial_state: 'published',
};

const OPERATION: CatalogueLogoOperation = {
  id: '22222222-2222-4222-8222-222222222222',
  operation_kind: 'activate',
  target_kind: 'manufacturer',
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

interface PageHarness {
  selectTarget(key: string): void;
  loadOperation(id: string): Promise<void>;
  canSubmit(): boolean;
  targetKey: string;
  selectedFile: File | null;
  rightsBasis: string;
  rightsConfirmed: boolean;
  author: string;
  usageContext: string;
  legalNote: string;
}

describe('CatalogueLogoPage', () => {
  let fixture: ComponentFixture<CatalogueLogoPage>;
  let api: {
    searchTargets: ReturnType<typeof vi.fn>;
    getTarget: ReturnType<typeof vi.fn>;
    getOperation: ReturnType<typeof vi.fn>;
    createUploadIntent: ReturnType<typeof vi.fn>;
    finalizeOperation: ReturnType<typeof vi.fn>;
    retryVerification: ReturnType<typeof vi.fn>;
    disable: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      searchTargets: vi.fn(() => of({ items: [TARGET], next_cursor: null, limit: 20 })),
      getTarget: vi.fn(() => of(EMPTY_DETAIL)),
      getOperation: vi.fn(() => of(OPERATION)),
      createUploadIntent: vi.fn(() =>
        of({
          logo: {
            id: OPERATION.logo_id,
            target_kind: TARGET.kind,
            target_key: TARGET.key,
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
          operation: { ...OPERATION, status: 'awaiting_upload' },
          upload: {
            url: 'https://storage.test/upload',
            fields: { key: 'catalogue-logos/quarantine/exact' },
            expires_at: '2026-10-28T11:00:00Z',
            maximum_bytes: 20_000_000,
          },
        }),
      ),
      finalizeOperation: vi.fn(() => of(OPERATION)),
      retryVerification: vi.fn(() => of(OPERATION)),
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
      providers: [provideRouter([]), { provide: CatalogueLogoService, useValue: api }],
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

  async function selectTarget(detail: CatalogueLogoTargetDetail = EMPTY_DETAIL): Promise<void> {
    api.getTarget.mockReturnValue(of(detail));
    (fixture.componentInstance as unknown as PageHarness).selectTarget(TARGET.key);
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('uses a server-bounded picker and separates current from proposed imagery', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const root = fixture.nativeElement as HTMLElement;

    expect(root.querySelector('app-searchable-picker')).not.toBeNull();
    expect(root.textContent).toContain('Current public logo');
    expect(root.textContent).toContain('Proposed replacement');
    expect(root.querySelector<HTMLImageElement>('.current-card img')?.src).toContain(
      'current.webp',
    );
    expect(api.getTarget).toHaveBeenCalledWith('manufacturer', TARGET.key);
  });

  it('keeps legal confirmation explicit and shows only conditional statutory fields', async () => {
    await selectTarget();
    const root = fixture.nativeElement as HTMLElement;
    const select = root.querySelector<HTMLSelectElement>('[name="logoRights"]')!;
    select.value = 'statutory_exception';
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();

    expect(root.querySelector('[name="logoSource"]')).not.toBeNull();
    expect(root.querySelector('[name="logoAuthor"]')).not.toBeNull();
    expect(root.querySelector('[name="logoAttribution"]')).not.toBeNull();
    expect(root.querySelector('[name="logoRightsHolder"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('[name="logoRightsConfirmed"]')?.checked).toBe(
      false,
    );
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);
  });

  it('does not invent an external source field for generated artwork', async () => {
    await selectTarget();
    const root = fixture.nativeElement as HTMLElement;
    const select = root.querySelector<HTMLSelectElement>('[name="logoRights"]')!;
    select.value = 'generated';
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();

    expect(root.querySelector('[name="logoSource"]')).toBeNull();
    expect(root.querySelector('[name="logoAuthor"]')).toBeNull();
    expect(root.textContent).toContain('File-specific legal note');
  });

  it('uploads and activates one exact checked file through one primary action', async () => {
    await selectTarget();
    const root = fixture.nativeElement as HTMLElement;
    const file = new File([new Uint8Array([1, 2, 3, 4])], 'new.png', { type: 'image/png' });
    const fileInput = root.querySelector<HTMLInputElement>('input[type="file"]')!;
    Object.defineProperty(fileInput, 'files', { configurable: true, value: [file] });
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));

    const rights = root.querySelector<HTMLSelectElement>('[name="logoRights"]')!;
    rights.value = 'own_work';
    rights.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();

    const author = root.querySelector<HTMLInputElement>('[name="logoAuthor"]')!;
    author.value = 'Owner artist';
    author.dispatchEvent(new Event('input', { bubbles: true }));
    (fixture.componentInstance as unknown as PageHarness).author = 'Owner artist';
    const usage = root.querySelector<HTMLTextAreaElement>('[name="logoUsage"]')!;
    usage.value = 'Exact Catalogue navigation use.';
    usage.dispatchEvent(new Event('input', { bubbles: true }));
    const note = root.querySelector<HTMLTextAreaElement>('[name="logoLegal"]')!;
    note.value = 'Owner reviewed this exact local file.';
    note.dispatchEvent(new Event('input', { bubbles: true }));
    const confirmation = root.querySelector<HTMLInputElement>('[name="logoRightsConfirmed"]')!;
    confirmation.checked = true;
    confirmation.dispatchEvent(new Event('change', { bubbles: true }));
    await fixture.whenStable();
    fixture.detectChanges();

    const submit = root.querySelector<HTMLButtonElement>('button[type="submit"]')!;
    const page = fixture.componentInstance as unknown as PageHarness;
    expect({
      targetKey: page.targetKey,
      file: page.selectedFile?.name,
      basis: page.rightsBasis,
      confirmed: page.rightsConfirmed,
      author: page.author,
      usage: page.usageContext,
      note: page.legalNote,
      canSubmit: page.canSubmit(),
    }).toEqual({
      targetKey: TARGET.key,
      file: 'new.png',
      basis: 'own_work',
      confirmed: true,
      author: 'Owner artist',
      usage: 'Exact Catalogue navigation use.',
      note: 'Owner reviewed this exact local file.',
      canSubmit: true,
    });
    expect(submit.disabled).toBe(false);
    submit.click();
    await vi.waitFor(() => expect(api.finalizeOperation).toHaveBeenCalledWith(OPERATION.id));
    fixture.detectChanges();

    const command = api.createUploadIntent.mock.calls[0][0];
    expect(command.target_key).toBe(TARGET.key);
    expect(command.expected_active_logo_id).toBeNull();
    expect(command.rights_confirmed).toBe(true);
    expect(command.expected_content_sha256).toMatch(/^[a-f0-9]{64}$/);
    expect(fetch).toHaveBeenCalledOnce();
    expect(root.textContent).toContain('Logo saved and activated');
  });

  it('disables only the exact active version after an accessible confirmation', async () => {
    await selectTarget(ACTIVE_DETAIL);
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.danger-secondary')!.click();
    fixture.detectChanges();

    const dialog = root.querySelector<HTMLElement>('[role="dialog"]');
    expect(dialog).not.toBeNull();
    dialog!.querySelector<HTMLButtonElement>('.danger')!.click();
    await vi.waitFor(() => expect(api.disable).toHaveBeenCalledOnce());

    expect(api.disable.mock.calls[0][0]).toBe(ACTIVE_DETAIL.active!.id);
    expect(api.disable.mock.calls[0][1]).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
    );
  });

  it('recovers authoritative operation status without requesting a signed preview', async () => {
    await (fixture.componentInstance as unknown as PageHarness).loadOperation(OPERATION.id);
    fixture.detectChanges();

    expect(api.getOperation).toHaveBeenCalledWith(OPERATION.id);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Logo activated');
  });
});
