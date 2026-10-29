import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, Router } from '@angular/router';
import { BehaviorSubject, of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import {
  CatalogueMediaAuditItem,
  CatalogueMediaAuditPage,
  CatalogueMediaService,
} from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueMediaAuditPanel } from './catalogue-media-audit-panel';

describe('CatalogueMediaAuditPanel', () => {
  let fixture: ComponentFixture<CatalogueMediaAuditPanel>;
  let queryParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let api: {
    listMediaAudit: ReturnType<typeof vi.fn>;
    listMediaAuditHistory: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  let router: {
    url: string;
    navigate: ReturnType<typeof vi.fn>;
    parseUrl: ReturnType<typeof vi.fn>;
    serializeUrl: ReturnType<typeof vi.fn>;
    createUrlTree: ReturnType<typeof vi.fn>;
    events: Subject<unknown>;
  };

  beforeEach(async () => {
    queryParams = new BehaviorSubject(convertToParamMap({ view: 'images' }));
    api = {
      listMediaAudit: vi.fn(() => of(page([candidate(), candidate('media-b', false)]))),
      listMediaAuditHistory: vi.fn(() =>
        of({
          items: [
            {
              event_id: 'event-a',
              event_type: 'automation.quick_step',
              occurred_at: '2026-10-29T08:00:00Z',
              catalogue_item: candidate().current_item,
              media_id: 'media-a',
              source_kind: 'quick_publish_step',
              source_id: 'step-a',
              outcome: 'failed',
              actor_label: 'Owner',
              actor_relationship: 'authorized_by',
              legacy_review_basis: null,
              preview: { state: 'missing', url: null },
            },
          ],
          next_cursor: null,
          returned_count: 1,
        }),
      ),
      errorMessage: vi.fn(() => 'Audit failed'),
    };
    router = {
      url: '/catalogue/media-review?view=images',
      navigate: vi.fn(() => Promise.resolve(true)),
      parseUrl: vi.fn(() => ({ queryParams: { view: 'images' } })),
      serializeUrl: vi.fn(() => '/catalogue/media-review?view=images&audit_focus=media-a'),
      createUrlTree: vi.fn(() => ({})),
      events: new Subject(),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaAuditPanel],
      providers: [
        { provide: CatalogueMediaService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            listManufacturers: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            listSeries: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            errorMessage: vi.fn(() => 'Catalogue failed'),
          },
        },
        { provide: AuthService, useValue: { user: signal({ is_owner_admin: false }) } },
        { provide: ActivatedRoute, useValue: { queryParamMap: queryParams } },
        { provide: Router, useValue: router },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueMediaAuditPanel);
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('renders every candidate with its own exact selection and publication facts', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.candidate-card')).toHaveLength(2);
    expect(root.textContent).toContain('Selected now');
    expect(root.textContent).toContain('Visible in the Catalogue');
    expect(root.textContent).toContain('Never selected');
    expect(root.textContent).toContain('Never published');
    expect(root.textContent).toContain('Read-only review');
    expect(api.listMediaAudit).toHaveBeenCalledWith(
      expect.objectContaining({ view: 'images', limit: 25 }),
    );
  });

  it('switches to server-derived attention filtering and preserves exact URL filters', () => {
    queryParams.next(
      convertToParamMap({
        view: 'attention',
        reason: 'stale_suitability',
        audit_media: '10000000-0000-4000-8000-000000000001',
      }),
    );
    fixture.detectChanges();
    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({
        view: 'attention',
        attentionReason: 'stale_suitability',
        mediaId: '10000000-0000-4000-8000-000000000001',
      }),
    );
  });

  it('fences a delayed response after the view or filter changes', () => {
    const oldRequest = new Subject<CatalogueMediaAuditPage>();
    const newRequest = new Subject<CatalogueMediaAuditPage>();
    api.listMediaAudit.mockReturnValueOnce(oldRequest).mockReturnValueOnce(newRequest);
    queryParams.next(convertToParamMap({ view: 'images', q: 'old' }));
    queryParams.next(convertToParamMap({ view: 'images', q: 'new' }));
    newRequest.next(page([candidate('media-new')]));
    newRequest.complete();
    oldRequest.next(page([candidate('media-old')]));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('media-new');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('media-old');
  });

  it('shows authorization and failed outcome truthfully in recorded history', () => {
    queryParams.next(convertToParamMap({ view: 'history' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Quick Publish step');
    expect(root.textContent).toContain('Failed');
    expect(root.textContent).toContain('Authorized by');
    expect(api.listMediaAuditHistory).toHaveBeenCalled();
  });

  it('replaces a failed protected preview with a readable fallback', () => {
    const image = (fixture.nativeElement as HTMLElement).querySelector<HTMLImageElement>(
      '.candidate-preview img',
    );
    expect(image).not.toBeNull();
    image?.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Preview unavailable');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Audit vehicle');
  });
});

function page(items: CatalogueMediaAuditItem[]): CatalogueMediaAuditPage {
  return { view: 'images', items, next_cursor: null, returned_count: items.length };
}

function candidate(id = 'media-a', current = true): CatalogueMediaAuditItem {
  return {
    media_id: id,
    current_item: {
      id: '10000000-0000-4000-8000-000000000010',
      name: `Audit vehicle ${id}`,
      manufacturer_id: '10000000-0000-4000-8000-000000000011',
      manufacturer_name: 'Audit Models',
      series_id: null,
      series_name: null,
      editorial_state: 'published',
      is_tombstone: false,
      survivor_item_id: null,
    },
    original_item: {
      id: '10000000-0000-4000-8000-000000000010',
      name: `Audit vehicle ${id}`,
      is_tombstone: false,
      survivor_item_id: null,
    },
    moved_after_merge: false,
    created_at: '2026-10-29T08:00:00Z',
    updated_at: '2026-10-29T08:00:00Z',
    technical_state: 'approved',
    error_code: null,
    content_kind: 'photograph',
    media_type: 'front',
    width: 1200,
    height: 800,
    duplicate_of_id: null,
    lineage: 'manual_upload',
    rights_state: 'complete',
    relationship: {
      selection_state: current ? 'active' : 'unselected',
      selection_id: current ? 'selection-a' : null,
      suitability_state: current ? 'suitable' : 'none',
      decision_id: current ? 'decision-a' : null,
      publication_state: current ? 'current' : 'never',
      publication_id: current ? 'publication-a' : null,
      currently_public: current,
      quick_publish_state: null,
      batch_state: null,
      batch_result: null,
    },
    attention_reasons: current ? [] : ['review_needed'],
    preview: { state: 'available', url: `/api/preview/${id}` },
  };
}
