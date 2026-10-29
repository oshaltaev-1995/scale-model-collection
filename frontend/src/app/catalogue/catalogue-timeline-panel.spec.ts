import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  CatalogueTimelineEvent,
  CatalogueTimelineFamily,
  CatalogueTimelinePage,
  CatalogueTimelineService,
} from '../core/catalogue-timeline.service';
import { CatalogueTimelinePanel } from './catalogue-timeline-panel';

const ITEM_ID = '11111111-1111-4111-8111-111111111111';

function timelineEvent(overrides: Partial<CatalogueTimelineEvent> = {}): CatalogueTimelineEvent {
  return {
    event_id: 'audit:22222222-2222-4222-8222-222222222222',
    catalogue_item_id: ITEM_ID,
    event_type: 'record.authoring_updated',
    family: 'record',
    occurred_at: '2026-10-29T10:00:00Z',
    message_code: 'catalogue.timeline.record.authoring_updated',
    parameters: {
      state: null,
      fact: null,
      origin: null,
      decision: null,
      source: null,
      action: 'update',
      step: null,
      result: null,
      scope_kind: null,
      scope_key: null,
      role: null,
      outcome: null,
      review_basis: null,
    },
    actor_label: 'Owner Example',
    actor_relationship: 'performed_by',
    source: { kind: 'audit_event', id: '22222222-2222-4222-8222-222222222222' },
    related: {
      media_id: null,
      selection_id: null,
      decision_id: null,
      publication_id: null,
      intent_id: null,
      batch_id: null,
      merge_id: null,
      original_catalogue_item_id: null,
      survivor_catalogue_item_id: null,
      duplicate_catalogue_item_id: null,
    },
    technical_details: {
      state_code: null,
      action_code: 'catalogue.authoring.update',
      source_id: null,
      source_record_id: null,
      source_link_id: null,
      fact_key: null,
      evidence_origin: null,
      evidence_status: null,
      content_kind: null,
      media_type: null,
      rights_basis: null,
      rights_complete: null,
      decision: null,
      decision_source: null,
      selection_source: null,
      superseded: null,
      event_number: null,
      policy_version: null,
      scope_kind: null,
      scope_key: null,
      step_name: null,
      step_status: null,
      outcome_code: null,
      ordinal: null,
      result: null,
      initial_editorial_state: null,
      authorize_record_publication: null,
      viewed_merge_role: null,
      current_status: null,
      lock_version: null,
      review_basis: null,
    },
    preview: null,
    ...overrides,
  };
}

function page(
  events: CatalogueTimelineEvent[],
  nextCursor: string | null = null,
): CatalogueTimelinePage {
  return {
    item: {
      id: ITEM_ID,
      name: 'Synthetic model',
      editorial_state: 'published',
      is_tombstone: false,
      survivor_item_id: null,
      survivor_name: null,
    },
    items: events,
    next_cursor: nextCursor,
  };
}

interface TimelineHarness {
  chooseFamily(family: CatalogueTimelineFamily | null): void;
  loadMore(): void;
  retry(): void;
  events(): CatalogueTimelineEvent[];
  nextCursor(): string | null;
  loadingMore(): boolean;
  error(): string;
}

describe('CatalogueTimelinePanel', () => {
  let fixture: ComponentFixture<CatalogueTimelinePanel>;
  let api: { get: ReturnType<typeof vi.fn> };

  async function render(
    options: {
      openInitially?: boolean;
      initialPage?: CatalogueTimelinePage | null;
    } = {},
  ): Promise<void> {
    api = { get: vi.fn(() => of(page([]))) };
    await TestBed.configureTestingModule({
      imports: [CatalogueTimelinePanel],
      providers: [provideRouter([]), { provide: CatalogueTimelineService, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueTimelinePanel);
    fixture.componentRef.setInput('itemId', ITEM_ID);
    fixture.componentRef.setInput('openInitially', options.openInitially ?? false);
    if (options.initialPage !== undefined) {
      fixture.componentRef.setInput('initialPage', options.initialPage);
    }
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  function component(): TimelineHarness {
    return fixture.componentInstance as unknown as TimelineHarness;
  }

  afterEach(() => TestBed.resetTestingModule());

  it('loads the first page only after the collapsed History panel is opened', async () => {
    await render();
    expect(api.get).not.toHaveBeenCalled();

    api.get.mockReturnValueOnce(of(page([timelineEvent()])));
    const details = (fixture.nativeElement as HTMLElement).querySelector<HTMLDetailsElement>(
      '.timeline-panel',
    )!;
    details.open = true;
    details.dispatchEvent(new Event('toggle'));

    await vi.waitFor(() => expect(api.get).toHaveBeenCalledTimes(1));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Catalogue details updated',
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.event-summary')).toBeNull();
    expect(root.querySelector('.event-technical')?.textContent).toContain('action=update');
    expect(api.get).toHaveBeenCalledWith(ITEM_ID, { cursor: null, families: [] });
  });

  it('discards an obsolete load-more result after the family changes', async () => {
    const first = timelineEvent();
    await render({ openInitially: true, initialPage: page([first], 'record-next') });
    const stalePage = new Subject<CatalogueTimelinePage>();
    const media = timelineEvent({
      event_id: 'media:33333333-3333-4333-8333-333333333333',
      event_type: 'media.submitted',
      family: 'media',
      occurred_at: '2026-10-29T11:00:00Z',
    });
    api.get.mockImplementation(
      (_itemId: string, options: { cursor: string | null; families: CatalogueTimelineFamily[] }) =>
        options.cursor === 'record-next' ? stalePage : of(page([media])),
    );

    component().loadMore();
    await vi.waitFor(() => expect(component().loadingMore()).toBe(true));
    component().chooseFamily('media');
    await vi.waitFor(() =>
      expect(
        component()
          .events()
          .map((event) => event.event_id),
      ).toEqual([media.event_id]),
    );

    stalePage.next(
      page([
        timelineEvent({
          event_id: 'audit:44444444-4444-4444-8444-444444444444',
          occurred_at: '2026-10-29T09:00:00Z',
        }),
      ]),
    );
    stalePage.complete();
    await Promise.resolve();

    expect(
      component()
        .events()
        .map((event) => event.event_id),
    ).toEqual([media.event_id]);
    expect(component().nextCursor()).toBeNull();
    expect(component().loadingMore()).toBe(false);
  });

  it('deduplicates a repeated boundary event while appending the next page', async () => {
    const first = timelineEvent();
    const second = timelineEvent({
      event_id: 'publication:55555555-5555-4555-8555-555555555555',
      event_type: 'publication.item_published',
      family: 'publication',
    });
    await render({ openInitially: true, initialPage: page([first], 'next') });
    api.get.mockReturnValueOnce(of(page([first, second])));

    component().loadMore();
    await vi.waitFor(() => expect(component().events()).toHaveLength(2));
    expect(
      component()
        .events()
        .map((event) => event.event_id),
    ).toEqual([first.event_id, second.event_id]);
  });

  it('shows a retryable error and an honest empty state', async () => {
    await render();
    api.get
      .mockReturnValueOnce(throwError(() => new Error('network unavailable')))
      .mockReturnValueOnce(of(page([])));
    const details = (fixture.nativeElement as HTMLElement).querySelector<HTMLDetailsElement>(
      '.timeline-panel',
    )!;
    details.open = true;
    details.dispatchEvent(new Event('toggle'));
    await vi.waitFor(() => expect(component().error()).not.toBe(''));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('[role="alert"]')).not.toBeNull();

    component().retry();
    await vi.waitFor(() => expect(component().error()).toBe(''));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'No recorded events match this view.',
    );
  });

  it('renders an unavailable preview safely and closes technical details with Escape', async () => {
    const event = timelineEvent({
      actor_label: null,
      preview: { state: 'unavailable', url: null },
    });
    await render({ openInitially: true, initialPage: page([event]) });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('[aria-label="Preview unavailable"]')).not.toBeNull();
    expect(root.textContent).toContain('Historical actor unavailable');

    const technical = root.querySelector<HTMLDetailsElement>('.event-technical')!;
    const summary = technical.querySelector<HTMLElement>('summary')!;
    technical.open = true;
    summary.focus();
    summary.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();

    expect(technical.open).toBe(false);
    expect(document.activeElement).toBe(summary);
  });

  it('replaces a failed protected preview with a local readable fallback', async () => {
    const event = timelineEvent({
      preview: { state: 'available', url: '/protected/timeline/preview.webp' },
    });
    await render({ openInitially: true, initialPage: page([event]) });
    const root = fixture.nativeElement as HTMLElement;
    const image = root.querySelector<HTMLImageElement>('.event-preview:not(.unavailable)');
    expect(image).not.toBeNull();

    image?.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(root.querySelector<HTMLImageElement>('.event-preview:not(.unavailable)')).toBeNull();
    expect(root.querySelector('[aria-label="Preview unavailable"]')).not.toBeNull();
    expect(root.textContent).toContain('Catalogue details updated');
  });

  it('labels automation ownership as authorization and shows ordinary outcomes', async () => {
    const quick = timelineEvent({
      event_id: 'quick-step:33333333-3333-4333-8333-333333333333',
      event_type: 'automation.quick_step',
      family: 'automation',
      actor_relationship: 'authorized_by',
      parameters: {
        ...timelineEvent().parameters,
        result: 'succeeded',
        outcome: 'CATALOGUE_QUICK_PUBLISH_PUBLIC_VERIFIED',
      },
    });
    const suitability = timelineEvent({
      event_id: 'decision:44444444-4444-4444-8444-444444444444',
      event_type: 'media.suitability_recorded',
      family: 'media',
      parameters: {
        ...timelineEvent().parameters,
        decision: 'replacement_required',
        outcome: 'replacement_required',
      },
    });
    await render({ openInitially: true, initialPage: page([quick, suitability]) });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(text).toContain('Authorized by Owner Example');
    expect(text).toContain('Completed successfully.');
    expect(text).toContain('Replacement required.');
    expect(text).not.toContain('System');
  });

  it('qualifies a row-state legacy review without relabelling recorded audit evidence', async () => {
    const fallback = timelineEvent({
      event_id: 'catalogue_media:33333333-3333-4333-8333-333333333333:reviewed',
      event_type: 'media.approved',
      family: 'media',
      parameters: {
        ...timelineEvent().parameters,
        review_basis: 'legacy_current_state',
      },
      technical_details: {
        ...timelineEvent().technical_details,
        review_basis: 'legacy_current_state',
      },
    });
    const legacyAudit = timelineEvent({
      event_id: 'audit:44444444-4444-4444-8444-444444444444',
      event_type: 'media.approved',
      family: 'media',
      parameters: {
        ...timelineEvent().parameters,
        review_basis: 'legacy_unmoved_audit',
      },
      technical_details: {
        ...timelineEvent().technical_details,
        review_basis: 'legacy_unmoved_audit',
      },
    });
    const recordedAudit = timelineEvent({
      event_id: 'audit:55555555-5555-4555-8555-555555555555',
      event_type: 'media.approved',
      family: 'media',
    });
    await render({
      openInitially: true,
      initialPage: page([fallback, legacyAudit, recordedAudit]),
    });

    const cards = (fixture.nativeElement as HTMLElement).querySelectorAll('.event-card');
    expect(cards[0]?.querySelector('.event-evidence')?.textContent).toContain(
      'Legacy review state; no separate action record.',
    );
    expect(cards[1]?.querySelector('.event-evidence')).toBeNull();
    expect(cards[2]?.querySelector('.event-evidence')).toBeNull();
    expect(cards[0]?.textContent).toContain('review_basis=legacy_current_state');
    expect(cards[1]?.textContent).toContain('review_basis=legacy_unmoved_audit');
  });

  it('links a survivor merge event back to the original duplicate history', async () => {
    const merge = timelineEvent({
      event_id: 'merge:55555555-5555-4555-8555-555555555555',
      event_type: 'merge.completed',
      family: 'merge',
      related: {
        ...timelineEvent().related,
        survivor_catalogue_item_id: ITEM_ID,
        duplicate_catalogue_item_id: '66666666-6666-4666-8666-666666666666',
      },
      parameters: { ...timelineEvent().parameters, role: 'survivor' },
    });
    await render({ openInitially: true, initialPage: page([merge]) });

    const link = (fixture.nativeElement as HTMLElement).querySelector<HTMLAnchorElement>(
      '.related-link',
    );
    expect(link?.textContent).toContain('View original duplicate history');
    expect(link?.getAttribute('href')).toContain('66666666-6666-4666-8666-666666666666');
    expect(link?.getAttribute('href')).toContain('history=1');
  });
});
