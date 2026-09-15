import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueMediaReviewPage } from './media-review-page';
import { CatalogueMediaService, CatalogueMediaSubmission } from '../core/catalogue-media.service';

describe('CatalogueMediaReviewPage', () => {
  let fixture: ComponentFixture<CatalogueMediaReviewPage>;
  let api: {
    listReviewQueue: ReturnType<typeof vi.fn>;
    approve: ReturnType<typeof vi.fn>;
    reject: ReturnType<typeof vi.fn>;
    hide: ReturnType<typeof vi.fn>;
    unhide: ReturnType<typeof vi.fn>;
    setPrimary: ReturnType<typeof vi.fn>;
    illustrationAction: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    const pending = row();
    api = {
      listReviewQueue: vi.fn(() => of({ items: [pending], page: 1, page_size: 20, total: 1 })),
      approve: vi.fn(() => of({ ...pending, status: 'approved' })),
      reject: vi.fn(() => of({ ...pending, status: 'rejected' })),
      hide: vi.fn(() => of({ ...pending, status: 'hidden' })),
      unhide: vi.fn(() => of({ ...pending, status: 'approved' })),
      setPrimary: vi.fn(() => of({ ...pending, status: 'approved', is_primary: true })),
      illustrationAction: vi.fn(() => of({ ...pending, status: 'rejected' })),
      errorMessage: vi.fn(() => 'Review failed'),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaReviewPage],
      providers: [{ provide: CatalogueMediaService, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueMediaReviewPage);
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('shows technical and rights evidence and requires an explicit decision reason', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Maker · Model');
    expect(root.textContent).toContain('collector@example.com');
    expect(root.textContent).toContain('Own work');
    expect(root.textContent).toContain('image/jpeg · 100 × 80');
    const reject = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Reject'),
    ) as HTMLButtonElement;
    expect(reject.disabled).toBe(true);
    const approve = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Approve'),
    ) as HTMLButtonElement;
    expect(approve.disabled).toBe(true);
    const reason = root.querySelector<HTMLTextAreaElement>('[name="reason"]');
    if (!reason) throw new Error('Missing decision reason');
    reason.value = 'Useful image';
    reason.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
    approve.click();
    expect(api.approve).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'media-a' }),
      'Useful image',
    );
  });

  it('blocks approval in the UI for an exact duplicate while retaining evidence', () => {
    const duplicate = row({ duplicate_of_id: 'media-existing', status: 'duplicate' });
    api.listReviewQueue.mockReturnValue(
      of({ items: [duplicate], page: 1, page_size: 20, total: 1 }),
    );
    fixture = TestBed.createComponent(CatalogueMediaReviewPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Exact checksum duplicate detected');
    const approve = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Approve'),
    ) as HTMLButtonElement;
    expect(approve.disabled).toBe(true);
  });

  it('labels real-prototype artwork and exposes bounded follow-up actions', () => {
    const generated = row({
      content_kind: 'prototype_illustration',
      prototype_granularity: 'vehicle_family',
      rights_basis: 'generated',
      illustration_evidence: {
        prototype_key: 'uaz-452',
        canonical_name: 'UAZ-452',
        display_name: 'УАЗ-452',
        identity_confidence: 'high',
        granularity: 'vehicle_family',
        workflow_status: 'needs_human_review',
        catalogue_item_count: 5,
        catalogue_items: [
          { id: 'item-a', manufacturer: 'Maker', name: 'First release' },
          { id: 'item-b', manufacturer: 'Maker', name: 'Second release' },
        ],
        selected_attempt_number: 2,
        retry_count: 1,
        template_version: 'COLLECTOR_CATALOGUE_ILLUSTRATION_V2',
        final_qa_result: 'pass',
        final_qa_score: 94,
        qa_warnings: ['Inspect the grille'],
        correction_reason: 'Orientation standardized',
        selected_references: [],
        attempts: [],
        warnings: [],
      },
    });
    api.listReviewQueue.mockReturnValue(
      of({ items: [generated], page: 1, page_size: 20, total: 1 }),
    );
    fixture = TestBed.createComponent(CatalogueMediaReviewPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;

    expect(root.textContent).toContain('Prototype illustration');
    expect(root.textContent).toContain('УАЗ-452');
    expect(root.textContent).not.toContain('UAZ-452');
    expect(root.textContent).toContain('Orientation standardized');
    expect(root.textContent).toContain('Vehicle family fallback');
    expect(root.textContent).toContain('not a photo of the physical scale model');
    expect(root.textContent).toContain('94/100');
    expect(root.textContent).toContain('Inspect the grille');
    expect(root.textContent).toContain('Maker · First release');
    expect(root.textContent).toContain('Regenerate');
    expect(root.textContent).toContain('Leave missing');
  });

  it('reloads with compact review filters and requests the next page', () => {
    const root = fixture.nativeElement as HTMLElement;
    const granularity = root.querySelector<HTMLSelectElement>('[name="granularity"]');
    if (!granularity) throw new Error('Missing granularity filter');
    granularity.value = 'base_vehicle';
    granularity.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(api.listReviewQueue).toHaveBeenLastCalledWith('review', 1, 50, {
      granularity: 'base_vehicle',
    });

    api.listReviewQueue.mockReturnValue(of({ items: [row()], page: 1, page_size: 50, total: 51 }));
    granularity.value = '';
    granularity.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    const next = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Next'),
    ) as HTMLButtonElement;
    expect(next.disabled).toBe(false);
    next.click();
    expect(api.listReviewQueue).toHaveBeenLastCalledWith('review', 2, 50, {});
  });
});

function row(overrides: Partial<CatalogueMediaSubmission> = {}): CatalogueMediaSubmission {
  return {
    id: 'media-a',
    target: { id: 'item-a', manufacturer: 'Maker', name: 'Model', merged_from_id: null },
    original_target_catalogue_item_id: 'item-a',
    status: 'pending_review',
    error_code: null,
    view_type: 'front',
    content_kind: 'photograph',
    prototype_granularity: null,
    caption: null,
    detected_media_type: 'image/jpeg',
    byte_size: 102400,
    width: 100,
    height: 80,
    checksum_sha256: 'b'.repeat(64),
    rights_basis: 'own_work',
    rights_declaration_version: 'catalogue-media-rights-v1',
    rights_declared_at: '2026-09-02T00:00:00Z',
    source_url: null,
    licence_name: null,
    licence_url: null,
    permission_reference: null,
    evidence_note: 'Original photograph',
    attribution_required: false,
    public_attribution: null,
    review_fingerprint: 'a'.repeat(64),
    review_reason: null,
    reviewed_at: null,
    duplicate_of_id: null,
    is_primary: false,
    upload_expires_at: '2026-09-03T00:00:00Z',
    created_at: '2026-09-02T00:00:00Z',
    derivatives: [],
    submitter_email: 'collector@example.com',
    illustration_evidence: null,
    ...overrides,
  };
}
