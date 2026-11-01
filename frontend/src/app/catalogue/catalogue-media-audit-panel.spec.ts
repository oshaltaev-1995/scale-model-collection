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
    const current = root.querySelector('[data-state="current"]');
    expect(current?.classList).toContain('ui-status-current');
    expect(current?.querySelector('[aria-hidden="true"]')?.textContent).toContain('✓');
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

  it('keeps applied filter chips stable while the next filter draft is being edited', () => {
    queryParams.next(convertToParamMap({ view: 'images', q: 'applied model' }));
    fixture.detectChanges();

    const component = fixture.componentInstance as unknown as { search: string };
    component.search = 'unsubmitted draft';
    fixture.detectChanges();

    const chips = (fixture.nativeElement as HTMLElement).querySelector('.filter-chips');
    expect(chips?.textContent).toContain('Search: applied model');
    expect(chips?.textContent).not.toContain('unsubmitted draft');
  });

  it('keeps URL requests and chips aligned through apply clear back and forward', () => {
    queryParams.next(convertToParamMap({ view: 'images' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.filter-chips')).toBeNull();

    const component = fixture.componentInstance as unknown as { search: string };
    component.search = 'first filter';
    (fixture.nativeElement as HTMLElement)
      .querySelector<HTMLFormElement>('.audit-toolbar')
      ?.dispatchEvent(new Event('submit'));
    expect(router.navigate).toHaveBeenLastCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({ q: 'first filter', audit_path: null }),
      }),
    );

    queryParams.next(convertToParamMap({ view: 'images', q: 'first filter' }));
    fixture.detectChanges();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.filter-chips')?.textContent,
    ).toContain('Search: first filter');
    queryParams.next(convertToParamMap({ view: 'images', q: 'second filter' }));
    fixture.detectChanges();
    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'second filter' }),
    );
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.filter-chips')?.textContent,
    ).toContain('Search: second filter');

    (fixture.nativeElement as HTMLElement)
      .querySelectorAll<HTMLButtonElement>('.filter-actions button')[1]
      ?.click();
    expect(router.navigate).toHaveBeenLastCalledWith(
      [],
      expect.objectContaining({ queryParams: expect.objectContaining({ q: null }) }),
    );
    queryParams.next(convertToParamMap({ view: 'images' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.filter-chips')).toBeNull();

    queryParams.next(convertToParamMap({ view: 'images', q: 'second filter' }));
    fixture.detectChanges();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.filter-chips')?.textContent,
    ).toContain('Search: second filter');
    queryParams.next(convertToParamMap({ view: 'images' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.filter-chips')).toBeNull();
  });

  it('keeps a later-page deep link bounded and offers an explicit first-page action', () => {
    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({ view: 'images', q: 'changed', cursor: 'opaque', audit_page: '2' }),
    );
    fixture.detectChanges();

    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'changed', cursor: 'opaque' }),
    );
    const previous = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.cursor-navigation button:first-child',
    );
    expect(previous?.textContent).toContain('First page');
    previous?.click();
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        cursor: null,
        audit_page: null,
        audit_path: null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  });

  it('canonicalizes filters that are incompatible with the selected audit view', () => {
    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({
        view: 'history',
        event: 'media.approved',
        reason: 'review_needed',
        technical: 'approved',
        publication: 'current',
      }),
    );
    fixture.detectChanges();

    expect(api.listMediaAuditHistory).toHaveBeenLastCalledWith(
      expect.objectContaining({
        eventTypes: ['media.approved'],
        attentionReason: undefined,
        technicalState: undefined,
        publication: undefined,
      }),
    );
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: expect.objectContaining({
        reason: null,
        technical: null,
        publication: null,
      }),
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  });

  it('clears attention and history-only filters before issuing an Images request', () => {
    queryParams.next(
      convertToParamMap({ view: 'attention', reason: 'processing_failed', q: 'failed model' }),
    );
    fixture.detectChanges();
    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({
        view: 'attention',
        q: 'failed model',
        attentionReason: 'processing_failed',
      }),
    );

    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({ view: 'images', reason: 'processing_failed', q: 'failed model' }),
    );
    fixture.detectChanges();
    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({
        view: 'images',
        q: 'failed model',
        attentionReason: undefined,
      }),
    );
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: expect.objectContaining({ reason: null }),
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });

    queryParams.next(
      convertToParamMap({ view: 'history', event: 'media.approved', q: 'approved model' }),
    );
    fixture.detectChanges();
    expect(api.listMediaAuditHistory).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'approved model', eventTypes: ['media.approved'] }),
    );

    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({ view: 'images', event: 'media.approved', q: 'approved model' }),
    );
    fixture.detectChanges();
    expect(api.listMediaAudit).toHaveBeenLastCalledWith(
      expect.objectContaining({
        view: 'images',
        q: 'approved model',
        eventTypes: undefined,
      }),
    );
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: expect.objectContaining({ event: null }),
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  });

  it('uses a bounded explicit cursor path for next and previous pages', () => {
    api.listMediaAudit.mockReturnValue(
      of({ ...page([candidate()]), next_cursor: 'cursor-for-page-2' }),
    );
    router.navigate.mockClear();
    queryParams.next(convertToParamMap({ view: 'images' }));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.cursor-navigation button:last-child')?.click();
    const nextNavigation = router.navigate.mock.calls.at(-1)?.[1];
    expect(nextNavigation?.queryParams).toEqual(
      expect.objectContaining({
        cursor: 'cursor-for-page-2',
        audit_page: 2,
        audit_path: expect.any(String),
      }),
    );

    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({
        view: 'images',
        cursor: 'cursor-for-page-2',
        audit_page: '2',
        audit_path: nextNavigation?.queryParams?.audit_path,
      }),
    );
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.cursor-navigation button:first-child')?.click();
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        cursor: null,
        audit_page: null,
        audit_path: null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  });

  it('continues forward after the bounded return path reaches its retention limit', () => {
    api.listMediaAudit.mockReturnValue(
      of({ ...page([candidate()]), next_cursor: 'next-page-cursor' }),
    );
    queryParams.next(convertToParamMap({ view: 'images' }));
    fixture.detectChanges();

    let auditPath: unknown;
    for (let pageNumber = 1; pageNumber <= 14; pageNumber += 1) {
      router.navigate.mockClear();
      const next = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
        '.cursor-navigation button:last-child',
      );
      expect(next?.disabled).toBe(false);
      next?.click();
      const navigation = router.navigate.mock.calls.at(-1)?.[1];
      expect(navigation?.queryParams?.audit_page).toBe(pageNumber + 1);
      auditPath = navigation?.queryParams?.audit_path;
      queryParams.next(
        convertToParamMap({
          view: 'images',
          cursor: 'next-page-cursor',
          audit_page: String(pageNumber + 1),
          audit_path: auditPath,
        }),
      );
      fixture.detectChanges();
    }
  });

  it('round-trips a Unicode filter context through the bounded page path', () => {
    api.listMediaAudit.mockReturnValue(
      of({ ...page([candidate()]), next_cursor: 'unicode-page-cursor' }),
    );
    queryParams.next(
      convertToParamMap({
        view: 'images',
        q: 'Москвич «Турист» café',
        maker: '10000000-0000-4000-8000-000000000011',
      }),
    );
    fixture.detectChanges();

    expect(() =>
      (fixture.nativeElement as HTMLElement)
        .querySelector<HTMLButtonElement>('.cursor-navigation button:last-child')
        ?.click(),
    ).not.toThrow();
    const navigation = router.navigate.mock.calls.at(-1)?.[1];
    const encodedPath = navigation?.queryParams?.audit_path;
    expect(encodedPath).toEqual(expect.any(String));

    router.navigate.mockClear();
    queryParams.next(
      convertToParamMap({
        view: 'images',
        q: 'Москвич «Турист» café',
        maker: '10000000-0000-4000-8000-000000000011',
        cursor: 'unicode-page-cursor',
        audit_page: '2',
        audit_path: encodedPath,
      }),
    );
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement)
      .querySelector<HTMLButtonElement>('.cursor-navigation button:first-child')
      ?.click();
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        cursor: null,
        audit_page: null,
        audit_path: null,
        audit_focus: null,
      },
      queryParamsHandling: 'merge',
    });
  });

  it('rejects an oversized page path without crashing or trusting its cursors', () => {
    router.navigate.mockClear();
    expect(() => {
      queryParams.next(
        convertToParamMap({
          view: 'images',
          q: 'Москвич',
          cursor: 'opaque-page-cursor',
          audit_page: '2',
          audit_path: 'a'.repeat(40_001),
        }),
      );
      fixture.detectChanges();
    }).not.toThrow();
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { audit_path: null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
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

  it('uses event identity for history focus even when events share one media candidate', () => {
    const baseEvent = {
      event_type: 'media.approved',
      occurred_at: '2026-10-29T08:00:00Z',
      catalogue_item: candidate().current_item,
      media_id: 'media-a',
      source_kind: 'media_audit',
      source_id: 'source-a',
      outcome: 'approved',
      actor_label: 'Owner',
      actor_relationship: 'performed_by' as const,
      legacy_review_basis: null,
      preview: { state: 'missing' as const, url: null },
    };
    api.listMediaAuditHistory.mockReturnValue(
      of({
        items: [
          { ...baseEvent, event_id: 'event-approval' },
          { ...baseEvent, event_id: 'event-hide', event_type: 'media.hidden', outcome: 'hidden' },
        ],
        next_cursor: null,
        returned_count: 2,
      }),
    );
    queryParams.next(convertToParamMap({ view: 'history', audit_focus: 'event:event-hide' }));
    fixture.detectChanges();

    const cards = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>('.history-card'),
    ];
    expect(cards.map((card) => card.id)).toEqual([
      'media-audit-event-event-approval',
      'media-audit-event-event-hide',
    ]);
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
