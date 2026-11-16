import { ComponentFixture, TestBed } from '@angular/core/testing';
import { convertToParamMap, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { signal } from '@angular/core';
import { vi } from 'vitest';

import { CatalogueMediaReviewPage } from './media-review-page';
import { CatalogueMediaPage } from './media-page';
import { AuthService } from '../core/auth.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import {
  CatalogueIllustrationReviewDetail,
  CatalogueIllustrationReviewItem,
  CatalogueMediaService,
} from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';
import { ActivatedRoute, Router } from '@angular/router';

describe('CatalogueMediaReviewPage', () => {
  let fixture: ComponentFixture<CatalogueMediaReviewPage>;
  let queryParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let api: {
    listIllustrationReviewItems: ReturnType<typeof vi.fn>;
    previewIllustrationBatch: ReturnType<typeof vi.fn>;
    createIllustrationBatchPublication: ReturnType<typeof vi.fn>;
    getIllustrationBatchPublication: ReturnType<typeof vi.fn>;
    listIllustrationBatchPublications: ReturnType<typeof vi.fn>;
    getIllustrationReviewItem: ReturnType<typeof vi.fn>;
    decideIllustration: ReturnType<typeof vi.fn>;
    getIllustrationCohort: ReturnType<typeof vi.fn>;
    publishIllustrationCohort: ReturnType<typeof vi.fn>;
    unpublishIllustrationCohort: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  let router: { navigate: ReturnType<typeof vi.fn> };
  let authUser: ReturnType<typeof signal>;

  beforeEach(async () => {
    queryParams = new BehaviorSubject(convertToParamMap({}));
    router = { navigate: vi.fn(() => Promise.resolve(true)), url: '/catalogue/media-review' } as {
      navigate: ReturnType<typeof vi.fn>;
    };
    authUser = signal(user(false));
    api = {
      listIllustrationReviewItems: vi.fn(() => of(page([item()]))),
      previewIllustrationBatch: vi.fn(() =>
        of({ total: 1, ready: 0, blocked: 1, replacements: 0, unchanged: 0, items: [] }),
      ),
      createIllustrationBatchPublication: vi.fn(() => of(batchPublication())),
      getIllustrationBatchPublication: vi.fn(() => of(batchPublication())),
      listIllustrationBatchPublications: vi.fn(() =>
        of({ items: [], page: 1, page_size: 10, total: 0 }),
      ),
      getIllustrationReviewItem: vi.fn(() => of(detail())),
      decideIllustration: vi.fn((_item, decision) => of(decisionRecord(decision))),
      getIllustrationCohort: vi.fn(() => of(cohort())),
      publishIllustrationCohort: vi.fn(() =>
        of(cohort({ published: true, publication_state: 'active' })),
      ),
      unpublishIllustrationCohort: vi.fn(() => of(cohort())),
      errorMessage: vi.fn(() => 'Review failed'),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaReviewPage],
      providers: [
        { provide: CatalogueMediaService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            listManufacturers: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            listManufacturerGroups: vi.fn(() => of({ items: [], total: 0 })),
            listSeries: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            errorMessage: vi.fn(() => 'Catalogue failed'),
          },
        },
        { provide: AuthService, useValue: { user: authUser } },
        { provide: ActivatedRoute, useValue: { queryParamMap: queryParams } },
        { provide: Router, useValue: router },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueMediaReviewPage);
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('loads a URL-driven 24-release review grid with separate review and public states', () => {
    expect(api.listIllustrationReviewItems).toHaveBeenCalledWith(
      expect.objectContaining({ page: 1, pageSize: 24, openWorkOnly: true }),
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.review-card')).toHaveLength(1);
    expect(root.textContent).toContain('Needs review');
    expect(root.textContent).toContain('Not published');
  });

  it('keeps valid queue rows visible if auxiliary batch history fails', () => {
    api.listIllustrationBatchPublications.mockReturnValue(
      throwError(() => new Error('Batch history unavailable')),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(CatalogueMediaReviewPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.review-card')).not.toBeNull();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Review failed');
  });

  it('renders server-wide summary counts instead of recounting the current page', () => {
    api.listIllustrationReviewItems.mockReturnValue(
      of(
        page([item()], {
          item_count: 485,
          suitable_count: 320,
          requires_review_count: 101,
          replacement_required_count: 40,
          no_image_count: 24,
          published_count: 52,
          scope_kind: 'manufacturer',
        }),
      ),
    );
    queryParams.next(convertToParamMap({ maker: 'maker-a', page: '2' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.queue-overview')?.textContent).toContain('485');
    expect(root.querySelector('.queue-overview')?.textContent).toContain('101');
    expect(root.querySelector('.queue-overview')?.textContent).toContain(
      'Selected manufacturer / publisher',
    );
  });

  it('marks a current public image with calm text and a non-colour cue', () => {
    const currentItem = item({
      image_state: 'published',
      owner_action_required: false,
      public_state: 'published',
      publication_state: 'active',
      review_state: 'suitable',
    });
    api.listIllustrationReviewItems.mockReturnValue(of(page([currentItem])));
    api.getIllustrationReviewItem.mockReturnValue(
      of(
        detail({
          ...currentItem,
          public_state: 'published',
          publication_state: 'active',
        }),
      ),
    );

    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const gridStatus = root.querySelector('.publication-state.ui-status-current');
    expect(gridStatus?.textContent).toContain('Current public image');
    expect(gridStatus?.querySelector('[aria-hidden="true"]')?.textContent).toContain('✓');

    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    const detailStatus = root.querySelector(
      '.status-pair [data-state="published"].ui-status-current',
    );
    expect(detailStatus?.textContent).toContain('Published');
    expect(detailStatus?.querySelector('[aria-hidden="true"]')?.textContent).toContain('✓');
  });

  it('preserves filters in URL navigation and opens an item without losing the list state', () => {
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.open-item')?.click();
    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { item: 'item-a', focus: 'item-a' },
      queryParamsHandling: 'merge',
    });

    queryParams.next(
      convertToParamMap({
        q: 'GAI',
        maker: 'maker-a',
        series: 'series-a',
        status: 'ready',
        source: 'manual_upload',
        page: '2',
      }),
    );
    fixture.detectChanges();
    expect(api.listIllustrationReviewItems).toHaveBeenLastCalledWith({
      q: 'GAI',
      manufacturerId: 'maker-a',
      presentationGroup: undefined,
      seriesId: 'series-a',
      queueState: 'ready',
      openWorkOnly: true,
      candidateSource: 'manual_upload',
      page: 2,
      pageSize: 24,
    });
    const rootAfterFilters = fixture.nativeElement as HTMLElement;
    expect(rootAfterFilters.querySelector('.active-filter-chips')?.textContent).toContain(
      'Search: GAI',
    );
    expect(rootAfterFilters.querySelector('.active-filter-chips')?.textContent).toContain(
      'Ready to publish',
    );
  });

  it('clears incompatible audit parameters atomically when changing workspace views', () => {
    router.navigate.mockClear();
    const root = fixture.nativeElement as HTMLElement;
    const history = [...root.querySelectorAll<HTMLButtonElement>('.workspace-views button')].find(
      (button) => button.textContent?.includes('History'),
    );
    history?.click();

    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: expect.objectContaining({
        view: 'history',
        technical: null,
        rights: null,
        selected_state: null,
        suitability: null,
        publication: null,
        reason: null,
        orchestration: null,
        audit_path: null,
      }),
      queryParamsHandling: 'merge',
    });
  });

  it('keeps advanced filters behind an accessible mobile disclosure without losing their values', () => {
    queryParams.next(
      convertToParamMap({ maker: 'manufacturer:maker-a', series: 'series-a', source: 'factory' }),
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const toggle = root.querySelector<HTMLButtonElement>('.advanced-filter-toggle');
    const advanced = root.querySelector<HTMLElement>('.advanced-filter-fields');
    expect(toggle?.getAttribute('aria-controls')).toBe('catalogue-advanced-filters');
    expect(toggle?.getAttribute('aria-expanded')).toBe('false');
    expect(advanced?.classList.contains('open')).toBe(false);
    toggle?.click();
    fixture.detectChanges();
    expect(toggle?.getAttribute('aria-expanded')).toBe('true');
    expect(advanced?.classList.contains('open')).toBe(true);
    expect((fixture.componentInstance as unknown as { maker: string }).maker).toBe(
      'manufacturer:maker-a',
    );
    expect(root.querySelector<HTMLButtonElement>('.filter-actions .primary')?.disabled).toBe(false);
  });

  it('uses the real manufacturer cohort for a missing-series item without inventing a series', () => {
    api.getIllustrationReviewItem.mockReturnValue(
      of(
        detail({
          series_id: null,
          series_name: null,
          presentation_group: null,
          selection: null,
          review_state: 'no_image',
          public_state: 'withheld',
          public_reason: 'missing_series',
        }),
      ),
    );
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(api.getIllustrationCohort).toHaveBeenCalledWith('manufacturer', 'maker-a');
    expect(root.textContent).toContain('Series assignment is missing');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
  });

  it('saves a replacement decision against the selected media and selection fingerprint', () => {
    authUser.set(user(true));
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const comment = root.querySelector<HTMLTextAreaElement>('[name="decisionComment"]');
    if (!comment) throw new Error('Missing review comment');
    comment.value = 'Wrong livery';
    comment.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
    const replacement = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Require replacement'),
    );
    replacement?.click();
    expect(api.decideIllustration).toHaveBeenCalledWith(
      expect.objectContaining({
        id: 'item-a',
        selection: expect.objectContaining({ selection_fingerprint: 'a'.repeat(64) }),
      }),
      'replacement_required',
      'Wrong livery',
    );
  });

  it('keeps Catalogue Reviewer media inspection read-only', () => {
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Alternative media');
    expect(root.querySelector('[name="decisionComment"]')).toBeNull();
    expect(root.textContent).not.toContain('Mark suitable');
    expect(root.textContent).not.toContain('Require replacement');
    expect(root.textContent).not.toContain('Select this candidate');
    expect(root.querySelector('.media-technical code')).toBeNull();
    expect(root.querySelector('.technical-disclosure summary')?.textContent).toContain(
      'Technical details',
    );
    expect(root.querySelector('.historical-cohort summary')?.textContent).toContain(
      'Complete-cohort publication (advanced)',
    );
  });

  it('offers cohort publication only to Owner/Admin', () => {
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Publish complete cohort',
    );

    authUser.set(user(true));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const publish = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Publish complete cohort'),
    ) as HTMLButtonElement;
    expect(publish.disabled).toBe(false);
    publish.click();
    expect(api.publishIllustrationCohort).toHaveBeenCalledWith(
      'series',
      'series-a',
      'c'.repeat(64),
    );
  });

  it('does not claim publication success when the returned cohort already needs an update', () => {
    authUser.set(user(true));
    api.publishIllustrationCohort.mockReturnValue(
      of(cohort({ published: false, publication_state: 'update_required' })),
    );
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const publish = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Publish complete cohort'),
    ) as HTMLButtonElement;
    publish.click();
    fixture.detectChanges();
    expect(root.textContent).toContain(
      'The cohort changed after publication. Review the current readiness before publishing again.',
    );
    expect(root.textContent).not.toContain('Cohort published.');
  });

  it('offers owner selection only for an approved alternative, not the current media', () => {
    authUser.set(user(true));
    api.getIllustrationReviewItem.mockReturnValue(
      of(
        detail({
          media_history: [
            {
              id: 'media-a',
              source: 'catalogue_media',
              status: 'approved',
              url: '/media/current.jpg',
            },
            {
              id: 'media-b',
              source: 'catalogue_media',
              status: 'approved',
              url: '/media/alternative.jpg',
            },
          ],
        }),
      ),
    );
    queryParams.next(convertToParamMap({ item: 'item-a' }));
    fixture.detectChanges();

    const buttons = [...(fixture.nativeElement as HTMLElement).querySelectorAll('button')].filter(
      (button) => button.textContent?.includes('Select this candidate'),
    );
    expect(buttons).toHaveLength(1);
  });

  it('restores real keyboard focus to the returning card after detail navigation', () => {
    const component = fixture.componentInstance as unknown as {
      focusItemId: string;
      restoreGridFocus(): void;
    };
    component.focusItemId = 'item-a';
    component.restoreGridFocus();
    expect(document.activeElement?.id).toBe('review-item-item-a');
  });

  it('falls back to the review summary without stealing focus from an active filter', () => {
    const component = fixture.componentInstance as unknown as {
      focusItemId: string;
      restoreGridFocus(): void;
    };
    component.focusItemId = 'missing-item';
    component.restoreGridFocus();
    expect(document.activeElement?.id).toBe('review-grid-return');

    const search = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>(
      'input[type="search"]',
    );
    search?.focus();
    component.focusItemId = 'item-a';
    component.restoreGridFocus();
    expect(document.activeElement).toBe(search);
  });

  it('restores a bounded cross-page selection from the URL and keeps the candidate image first', () => {
    const selectedId = '11111111-1111-4111-8111-111111111111';
    api.listIllustrationReviewItems.mockReturnValue(
      of(
        page([
          item({
            id: selectedId,
            candidate_thumbnail_url: '/media/new-candidate.jpg',
            selection: { ...selection(), thumbnail_url: '/media/old-public.jpg' },
          }),
        ]),
      ),
    );
    queryParams.next(convertToParamMap({ selected: selectedId, page: '2' }));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector<HTMLInputElement>('.card-select input')?.checked).toBe(true);
    expect(root.querySelector<HTMLImageElement>('.card-media img')?.getAttribute('src')).toBe(
      '/media/new-candidate.jpg',
    );
    expect(root.querySelector('.selection-bar')?.textContent).toContain('Selected: 1');
  });

  it('previews an exact selected subset without offering a batch mutation', () => {
    const selectedId = '11111111-1111-4111-8111-111111111111';
    api.listIllustrationReviewItems.mockReturnValue(of(page([item({ id: selectedId })])));
    api.previewIllustrationBatch.mockReturnValue(
      of({
        total: 1,
        ready: 0,
        blocked: 1,
        replacements: 0,
        unchanged: 0,
        items: [
          {
            item_id: selectedId,
            name: 'VAZ-2101 GAI',
            manufacturer_name: 'Saratov',
            ready: false,
            blockers: ['suitability_missing'],
            readiness_fingerprint: 'f'.repeat(64),
            selected_media_id: 'media-a',
            published_media_id: null,
            publication_state: 'unpublished' as const,
            public_projection_available: false,
            effect: 'withheld' as const,
          },
        ],
      }),
    );
    queryParams.next(convertToParamMap({ selected: selectedId }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const preview = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Preview readiness'),
    );
    preview?.click();
    fixture.detectChanges();

    expect(api.previewIllustrationBatch).toHaveBeenCalledWith([selectedId]);
    expect(root.querySelector('.batch-preview')?.textContent).toContain(
      'Suitability has not been confirmed.',
    );
    expect(root.querySelector('.batch-preview')?.textContent).toContain(
      'We checked the selected models. This action has not published their images yet.',
    );
    expect(root.querySelector('.batch-preview .preview-technical')).not.toBeNull();
    expect(root.textContent).not.toContain('Publish selected');
  });

  it('gives the Owner one confirmation and renders an independently verified result', () => {
    authUser.set(user(true));
    const selectedId = '11111111-1111-4111-8111-111111111111';
    const preview = {
      total: 1,
      ready: 1,
      blocked: 0,
      replacements: 0,
      unchanged: 0,
      items: [
        {
          item_id: selectedId,
          name: 'VAZ-2101 GAI',
          manufacturer_name: 'Saratov',
          ready: true,
          blockers: [],
          readiness_fingerprint: 'f'.repeat(64),
          selected_media_id: 'media-a',
          published_media_id: null,
          publication_state: 'unpublished' as const,
          public_projection_available: false,
          effect: 'new' as const,
        },
      ],
    };
    api.previewIllustrationBatch.mockReturnValue(of(preview));
    queryParams.next(convertToParamMap({ selected: selectedId }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    [...root.querySelectorAll('button')]
      .find((button) => button.textContent?.includes('Preview readiness'))
      ?.click();
    fixture.detectChanges();
    const publish = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Publish: 1'),
    );
    expect(publish).toBeTruthy();
    publish?.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')?.textContent).toContain(
      'Every model receives an independent, verified result.',
    );
    const confirmation = root.querySelector<HTMLElement>('[role="dialog"]')!;
    const confirmationButtons = confirmation.querySelectorAll<HTMLButtonElement>('button');
    confirmationButtons[1].focus();
    confirmationButtons[1].dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }),
    );
    expect(document.activeElement).toBe(confirmationButtons[0]);
    confirmationButtons[0].dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(confirmationButtons[1]);
    root.querySelector<HTMLButtonElement>('#batch-confirm-publish')?.click();
    fixture.detectChanges();

    expect(api.createIllustrationBatchPublication).toHaveBeenCalledWith(
      preview,
      expect.any(String),
    );
    expect(root.querySelector('.batch-progress')?.textContent).toContain('Batch complete');
    expect(root.querySelector('.batch-progress')?.textContent).toContain('Published');
  });

  it.each([0, 1, 2, 5, 11, 21])(
    'renders stable batch count labels without English plural fragments for %i',
    (count) => {
      authUser.set(user(true));
      const preview = {
        total: count,
        ready: count,
        blocked: count,
        replacements: count,
        unchanged: count,
        items: [],
      };
      api.previewIllustrationBatch.mockReturnValue(of(preview));
      const component = fixture.componentInstance as unknown as {
        batchPreview: { set(value: typeof preview): void };
      };
      component.batchPreview.set(preview);
      fixture.detectChanges();

      const text = (fixture.nativeElement as HTMLElement).querySelector(
        '.batch-preview',
      )?.textContent;
      expect(text).toMatch(new RegExp(`Ready:\\s*${count}`, 'u'));
      expect(text).toMatch(new RegExp(`Blocked:\\s*${count}`, 'u'));
      expect(text).toMatch(new RegExp(`Replacements:\\s*${count}`, 'u'));
      expect(text).toMatch(new RegExp(`Already published:\\s*${count}`, 'u'));
      expect(text).not.toMatch(new RegExp(`${count}\\s+(images|models|ready)`, 'iu'));
    },
  );
});

function user(owner: boolean) {
  return {
    id: 'user-a',
    email: 'reviewer@example.com',
    preferred_locale: 'en' as const,
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-a',
    default_collection_name: 'Collection',
    is_catalogue_reviewer: true,
    is_owner_admin: owner,
  };
}

function decisionRecord(decision: 'suitable' | 'replacement_required') {
  return {
    id: 'decision-a',
    decision,
    comment: 'Reviewed',
    decision_source: 'owner',
    reviewer_user_id: 'user-a',
    source_ref: null,
    selection_fingerprint: 'a'.repeat(64),
  };
}

function selection() {
  return {
    media_id: 'media-a',
    attempt_id: 'attempt-a',
    content_sha256: 'b'.repeat(64),
    selection_fingerprint: 'a'.repeat(64),
    processing_status: 'approved',
    thumbnail_url: '/media/a-thumbnail.jpg',
    detail_url: '/media/a.jpg',
  };
}

function batchPublication() {
  return {
    id: 'batch-a',
    status: 'completed' as const,
    item_count: 1,
    completed_items: 1,
    success: 1,
    skipped: 0,
    stale: 0,
    blocked: 0,
    failed: 0,
    failure_code: null,
    created_at: '2026-10-28T12:00:00Z',
    started_at: '2026-10-28T12:00:01Z',
    completed_at: '2026-10-28T12:00:02Z',
    items: [
      {
        item_id: '11111111-1111-4111-8111-111111111111',
        ordinal: 1,
        name: 'VAZ-2101 GAI',
        manufacturer_name: 'Saratov',
        execution_state: 'completed' as const,
        result: 'success' as const,
        outcome_code: 'CATALOGUE_BATCH_ITEM_PUBLISHED',
        blockers: [],
        attempt_count: 1,
        publication_id: 'publication-a',
        verified: true,
      },
    ],
  };
}

function item(
  overrides: Partial<CatalogueIllustrationReviewItem> = {},
): CatalogueIllustrationReviewItem {
  return {
    id: 'item-a',
    item_lock_version: 1,
    name: 'VAZ-2101 GAI',
    display_name_ru: 'ВАЗ-2101 ГАИ',
    editorial_state: 'published',
    manufacturer_id: 'maker-a',
    manufacturer_name: 'Saratov',
    series_id: 'series-a',
    series_name: 'Numbered',
    presentation_group: null,
    issue_number: 'A17',
    article_number: null,
    selection: selection(),
    review_state: 'requires_review',
    decision: null,
    public_state: 'withheld',
    public_reason: 'no_matching_complete_cohort_publication',
    image_state: 'needs_review',
    owner_action_required: true,
    candidate_media_id: 'media-a',
    candidate_status: 'approved',
    candidate_thumbnail_url: '/media/a-thumbnail.jpg',
    candidate_source: 'factory',
    candidate_count: 2,
    publication_ready: false,
    publication_blockers: ['suitability_missing'],
    publication_state: 'unpublished',
    ...overrides,
  };
}

function detail(
  overrides: Partial<CatalogueIllustrationReviewDetail> = {},
): CatalogueIllustrationReviewDetail {
  return {
    ...item(),
    media_history: [
      {
        id: 'attempt-a',
        source: 'illustration_attempt',
        url: '/media/a.jpg',
        qa_recommendation: 'pass',
      },
    ],
    decision_history: [],
    related_releases: [],
    ...overrides,
  };
}

function page(items: CatalogueIllustrationReviewItem[], summary = {}) {
  return {
    items,
    page: 1,
    page_size: 24,
    total: items.length,
    summary: {
      scope_kind: 'catalogue' as const,
      scope_key: null,
      search_applied: false,
      item_count: items.length,
      suitable_count: 0,
      requires_review_count: items.filter((entry) => entry.review_state === 'requires_review')
        .length,
      replacement_required_count: 0,
      no_image_count: 0,
      published_count: 0,
      ...summary,
    },
    cohort: null,
  };
}

function cohort(overrides: Record<string, unknown> = {}) {
  return {
    scope_kind: 'series' as const,
    scope_key: 'series-a',
    item_count: 1,
    ready_count: 1,
    missing_count: 0,
    requires_review_count: 0,
    replacement_required_count: 0,
    readiness_fingerprint: 'c'.repeat(64),
    ready: true,
    published: false,
    publication_state: 'unpublished' as const,
    ...overrides,
  };
}

describe('CatalogueMediaReviewPage routing contract', () => {
  const manufacturerId = '10000000-0000-4000-8000-000000000011';
  const seriesId = '10000000-0000-4000-8000-000000000012';
  const libraryUser = signal(user(true));

  beforeEach(async () => {
    libraryUser.set(user(true));
    const routingApi = {
      listIllustrationReviewItems: vi.fn(() => of(page([item()]))),
      previewIllustrationBatch: vi.fn(() =>
        of({ total: 0, ready: 0, blocked: 0, replacements: 0, unchanged: 0, items: [] }),
      ),
      createIllustrationBatchPublication: vi.fn(() => of(batchPublication())),
      getIllustrationBatchPublication: vi.fn(() => of(batchPublication())),
      listIllustrationBatchPublications: vi.fn(() =>
        of({ items: [], page: 1, page_size: 10, total: 0 }),
      ),
      getIllustrationReviewItem: vi.fn(() => of(detail())),
      decideIllustration: vi.fn(() => of(decisionRecord('suitable'))),
      getIllustrationCohort: vi.fn(() => of(cohort())),
      publishIllustrationCohort: vi.fn(() => of(cohort())),
      unpublishIllustrationCohort: vi.fn(() => of(cohort())),
      listMediaAudit: vi.fn(() =>
        of({ view: 'images', items: [], next_cursor: null, returned_count: 0 }),
      ),
      listMediaAuditHistory: vi.fn(() => of({ items: [], next_cursor: null, returned_count: 0 })),
      listR7ReviewCandidates: vi.fn(() =>
        of({ items: [], next_cursor: null, page_size: 24, total: 0 }),
      ),
      listMine: vi.fn(() =>
        of({
          items: [
            {
              id: 'my-media',
              target: { id: 'my-item', name: 'A submitted model' },
              status: 'withdrawn',
              derivatives: [],
            },
          ],
          page: 1,
          page_size: 20,
          total: 1,
        }),
      ),
      errorMessage: vi.fn(() => 'Review failed'),
    };
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'catalogue/media-review', component: CatalogueMediaReviewPage },
          { path: 'catalogue/media', component: CatalogueMediaPage },
        ]),
        { provide: CatalogueMediaService, useValue: routingApi },
        { provide: CatalogueAuthoringService, useValue: {} },
        {
          provide: CatalogueService,
          useValue: {
            listManufacturers: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            listManufacturerGroups: vi.fn(() => of({ items: [], total: 0 })),
            listSeries: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
            errorMessage: vi.fn(() => 'Catalogue failed'),
          },
        },
        { provide: AuthService, useValue: { user: libraryUser } },
      ],
    }).compileComponents();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('uses the same images navigation in both libraries and returns to the applied filter', async () => {
    const origin = '/catalogue/media-review?view=images&q=Volga&source=manual_upload';
    const harness = await RouterTestingHarness.create(origin);
    const router = TestBed.inject(Router);
    const root = () => harness.routeNativeElement as HTMLElement;
    expect(root().querySelector('.library-scope [aria-current="page"]')?.textContent).toContain(
      'All available images',
    );
    const submissions = root().querySelector<HTMLAnchorElement>('.library-scope a:last-child');
    submissions?.click();
    await vi.waitFor(() => expect(router.url).toMatch(/^\/catalogue\/media\?return=/u));
    harness.detectChanges();

    expect(root().querySelector('.workspace-views [aria-current="page"]')?.textContent).toContain(
      'Images',
    );
    expect(root().querySelector('.library-scope [aria-current="page"]')?.textContent).toContain(
      'My submissions',
    );
    expect(root().querySelector('.submission-list')?.textContent).toContain('A submitted model');
    const editor = new URL(root().querySelector<HTMLAnchorElement>('.submission-action a')!.href);
    expect(editor.pathname).toBe('/catalogue/manage/items/my-item');
    expect(editor.searchParams.get('candidate')).toBe('my-media');
    expect(editor.searchParams.get('return')).toBe(router.url);
    root().querySelector<HTMLAnchorElement>('.library-scope a')?.click();
    await vi.waitFor(() => expect(router.url).toBe(origin));
  });

  it('keeps the personal scope out of Reviewer navigation', async () => {
    libraryUser.set(user(false));
    const harness = await RouterTestingHarness.create('/catalogue/media-review?view=images');
    const root = harness.routeNativeElement as HTMLElement;
    expect(root.querySelectorAll('.workspace-views button')).toHaveLength(3);
    expect(root.querySelector('.library-scope')).toBeNull();
    expect(root.querySelector<HTMLButtonElement>('.library-attention')).not.toBeNull();
  });

  it('preserves shared filters and normalizes manufacturer scope across real view links', async () => {
    const harness = await RouterTestingHarness.create(
      `/catalogue/media-review?q=${encodeURIComponent('Москвич 408')}` +
        `&maker=manufacturer:${manufacturerId}&series=${seriesId}` +
        '&status=no_image&source=factory&selected=10000000-0000-4000-8000-000000000099' +
        '&technical=approved&publication=current',
    );
    const router = TestBed.inject(Router);
    const clickView = async (label: string, expectedView: string | null): Promise<void> => {
      harness.detectChanges();
      const button = [
        ...(harness.routeNativeElement?.querySelectorAll<HTMLButtonElement>(
          '.workspace-views button, .workspace-lenses button, .library-attention',
        ) ?? []),
      ].find((candidate) => candidate.textContent?.trim() === label);
      expect(button).toBeTruthy();
      button?.click();
      await vi.waitFor(() => {
        const view = router.parseUrl(router.url).queryParams['view'] ?? null;
        expect(view).toBe(expectedView);
      });
      harness.detectChanges();
    };

    await clickView('Images', 'images');
    let params = router.parseUrl(router.url).queryParams;
    expect(params).toEqual(
      expect.objectContaining({
        q: 'Москвич 408',
        maker: manufacturerId,
        series: seriesId,
        source: 'factory',
        technical: 'approved',
        publication: 'current',
      }),
    );
    expect(params['status']).toBeUndefined();
    expect(params['selected']).toBeUndefined();

    await clickView('Needs attention', 'attention');
    params = router.parseUrl(router.url).queryParams;
    expect(params['technical']).toBe('approved');
    expect(params['publication']).toBe('current');

    await clickView('History', 'history');
    params = router.parseUrl(router.url).queryParams;
    expect(params).toEqual(
      expect.objectContaining({
        q: 'Москвич 408',
        maker: manufacturerId,
        series: seriesId,
        source: 'factory',
      }),
    );
    expect(params['technical']).toBeUndefined();
    expect(params['publication']).toBeUndefined();

    await clickView('Review queue', null);
    params = router.parseUrl(router.url).queryParams;
    expect(params['maker']).toBe(`manufacturer:${manufacturerId}`);
    expect(params['q']).toBe('Москвич 408');
    expect(params['series']).toBe(seriesId);
    expect(params['source']).toBe('factory');

    await clickView('Prepared candidates', 'r7');
    params = router.parseUrl(router.url).queryParams;
    expect(params['technical']).toBeUndefined();
    expect(params['publication']).toBeUndefined();
    expect(params['maker']).toBeUndefined();
  });

  it('clears an unsupported manufacturer group when entering the audit', async () => {
    const harness = await RouterTestingHarness.create(
      '/catalogue/media-review?q=Саратов&maker=group:saratov-lineage&source=migration',
    );
    const router = TestBed.inject(Router);
    harness.detectChanges();
    const images = [
      ...(harness.routeNativeElement?.querySelectorAll<HTMLButtonElement>(
        '.workspace-views button, .workspace-lenses button',
      ) ?? []),
    ].find((button) => button.textContent?.trim() === 'Images');
    images?.click();
    await vi.waitFor(() => expect(router.parseUrl(router.url).queryParams['view']).toBe('images'));
    const params = router.parseUrl(router.url).queryParams;
    expect(params['maker']).toBeUndefined();
    expect(params['q']).toBe('Саратов');
    expect(params['source']).toBe('migration');
  });
});
