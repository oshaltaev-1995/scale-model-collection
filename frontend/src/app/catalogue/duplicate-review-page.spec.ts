import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { DuplicateReviewPage } from './duplicate-review-page';
import { AuthService, AuthUser } from '../core/auth.service';
import {
  CatalogueMergeItem,
  CatalogueMergePreview,
  CatalogueMergeService,
} from '../core/catalogue-merge.service';

const source = item('item-a', 'Canonical model');
const duplicate = item('item-b', 'Canonical model');

describe('DuplicateReviewPage', () => {
  let fixture: ComponentFixture<DuplicateReviewPage>;
  let api: {
    candidates: ReturnType<typeof vi.fn>;
    item: ReturnType<typeof vi.fn>;
    search: ReturnType<typeof vi.fn>;
    preview: ReturnType<typeof vi.fn>;
    execute: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  const user = signal<AuthUser | null>(null);

  beforeEach(async () => {
    user.set({
      id: 'owner-a',
      email: 'owner@example.com',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-owner',
      default_collection_name: 'Owner collection',
      is_catalogue_reviewer: false,
      is_owner_admin: true,
    });
    api = {
      candidates: vi.fn(() => of([{ item: duplicate, signals: ['same_normalized_name'] }])),
      item: vi.fn(() => of({ item: source, signals: [] })),
      search: vi.fn(() =>
        of([
          { item: source, signals: [] },
          { item: duplicate, signals: [] },
        ]),
      ),
      preview: vi.fn(() => of(plan())),
      execute: vi.fn(() =>
        of({
          ...plan(),
          merge_id: 'merge-a',
          reviewer_user_id: 'reviewer-a',
          merged_at: '2026-09-04T00:00:00Z',
          reason: 'Reviewed evidence',
          canonical_survivor_id: source.id,
          already_merged: false,
        }),
      ),
      errorMessage: vi.fn(() => 'The reviewed plan is stale.'),
    };
    await TestBed.configureTestingModule({
      imports: [DuplicateReviewPage],
      providers: [
        { provide: CatalogueMergeService, useValue: api },
        { provide: AuthService, useValue: { user } },
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: { get: () => source.id } } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(DuplicateReviewPage);
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('discovers candidates, explicitly selects the survivor, and previews affected records', () => {
    const root = fixture.nativeElement as HTMLElement;
    click(root, 'Find likely duplicates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();

    const survivorB = root.querySelector<HTMLInputElement>('input[value="candidate"]');
    survivorB?.click();
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();

    expect(api.preview).toHaveBeenCalledWith(duplicate.id, source.id);
    expect(root.textContent).toContain('Canonical survivor:');
    expect(root.textContent).toContain('Personal Collection links');
    expect(root.textContent).toContain('2');
    expect(root.textContent).toContain('Historical source and contribution references remain');
    expect(root.textContent).toContain(
      'The image currently visible for the keeper will remain visible after this merge.',
    );
    expect(root.querySelectorAll('.record-image img')).toHaveLength(2);
  });

  it('shows conflicts and does not offer confirmation for a blocked plan', () => {
    api.preview.mockReturnValue(
      of({
        ...plan(),
        executable: false,
        conflicts: [{ field: 'manufacturer', code: 'incompatible_manufacturer' }],
      }),
    );
    const root = fixture.nativeElement as HTMLElement;
    setInput(root, 'secondItemId', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();

    expect(root.textContent).toContain('Blocking identity conflicts');
    expect(root.textContent).toContain('Different manufacturers');
    expect(
      [...root.querySelectorAll('button')].some((button) =>
        button.textContent?.includes('Confirm merge'),
      ),
    ).toBe(false);
  });

  it('requires deliberate confirmation and reports success', () => {
    const root = fixture.nativeElement as HTMLElement;
    click(root, 'Find likely duplicates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();
    setInput(root, 'reason', 'Reviewed evidence');
    root.querySelector<HTMLInputElement>('[name="confirmed"]')?.click();
    fixture.detectChanges();
    click(root, 'Review and merge');
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    click(root, 'Merge records');
    fixture.detectChanges();

    expect(api.execute).toHaveBeenCalledWith(
      expect.objectContaining({ preview_sha256: 'a'.repeat(64) }),
      'Reviewed evidence',
    );
    expect(root.textContent).toContain('consolidated into the selected canonical');
  });

  it('keeps duplicate review read-only for a Catalogue Reviewer', () => {
    user.update((value) =>
      value ? { ...value, is_owner_admin: false, is_catalogue_reviewer: true } : value,
    );
    const root = fixture.nativeElement as HTMLElement;
    click(root, 'Find likely duplicates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();

    expect(root.textContent).toContain('Owner Admin must make the final canonical merge decision');
    expect(button(root, 'Review and merge')).toBeUndefined();
    expect(api.execute).not.toHaveBeenCalled();
  });

  it('surfaces a stale preview response without applying a merge', () => {
    api.execute.mockReturnValue(throwError(() => new Error('stale')));
    const root = fixture.nativeElement as HTMLElement;
    click(root, 'Find likely duplicates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();
    setInput(root, 'reason', 'Reviewed evidence');
    root.querySelector<HTMLInputElement>('[name="confirmed"]')?.click();
    fixture.detectChanges();
    click(root, 'Review and merge');
    fixture.detectChanges();
    click(root, 'Merge records');
    fixture.detectChanges();

    expect(root.querySelector('[role="alert"]')?.textContent).toContain('stale');
  });

  it('searches readable records and restores focus when confirmation closes with Escape', async () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).not.toContain('No deterministic candidates found.');
    setInput(root, 'sourceQuery', 'Canonical');
    click(root, 'Search');
    fixture.detectChanges();
    expect(api.search).toHaveBeenCalledWith('Canonical');
    select(root, 'sourceSearchResult', source.id);
    fixture.detectChanges();
    click(root, 'Find likely duplicates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();
    setInput(root, 'reason', 'Reviewed evidence');
    root.querySelector<HTMLInputElement>('[name="confirmed"]')?.click();
    fixture.detectChanges();
    const trigger = button(root, 'Review and merge');
    trigger?.focus();
    trigger?.click();
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    expect(root.querySelector('#merge-confirm-action')).toBe(document.activeElement);
    const dialogButtons = root.querySelectorAll<HTMLButtonElement>('[role="dialog"] button');
    dialogButtons[1].focus();
    dialogButtons[1].dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(dialogButtons[0]);
    dialogButtons[0].dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(dialogButtons[1]);
    root
      .querySelector<HTMLElement>('[role="dialog"]')
      ?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(trigger).toBe(document.activeElement);
  });
});

function item(id: string, name: string): CatalogueMergeItem {
  return {
    id,
    manufacturer: 'Merge Maker',
    brand: null,
    series: 'Documented series',
    scale: '1:43',
    name,
    article_number: 'SHARED',
    issue_number: '11',
    prototype_model: name,
    colour_name: null,
    release_date: null,
    aliases: ['Alternate name'],
    merged_into_id: null,
  };
}

function plan(): CatalogueMergePreview {
  return {
    survivor: source,
    duplicate,
    differences: [{ field: 'article_number', survivor: 'SHARED', duplicate: null }],
    conflicts: [],
    affected: {
      collection_items: 2,
      source_links: 3,
      aliases: 1,
      variants: 1,
      article_assignments: 2,
      price_evidence: 2,
      production_assignments: 1,
      pending_contributions: 1,
    },
    actions: { rewire_collection_items: 2 },
    media: {
      survivor: mediaSide('media-a', true),
      duplicate: mediaSide('media-b', true),
      survivor_public_image_outcome: 'preserved',
      duplicate_public_image_outcome: 'not_transferred',
      moved_duplicate_media_count: 1,
      moved_media_requires_new_selection: true,
      moved_media_requires_new_suitability: true,
      moved_media_requires_new_publication: true,
      history_policy: 'retained_on_original_item_ids',
      active_quick_publish_count: 0,
      active_batch_publication_count: 0,
    },
    preview_sha256: 'a'.repeat(64),
    executable: true,
  };
}

function mediaSide(mediaId: string, published: boolean) {
  return {
    catalogue_media_count: 1,
    selection_history_count: 1,
    decision_history_count: 1,
    item_publication_history_count: 1,
    cohort_publication_history_count: 0,
    quick_publish_history_count: 0,
    batch_publication_history_count: 0,
    active_selection_id: `selection-${mediaId}`,
    active_selection_media_id: mediaId,
    active_decision_id: `decision-${mediaId}`,
    latest_item_publication_id: `publication-${mediaId}`,
    latest_item_publication_event: 'published',
    current_public_media_id: published ? mediaId : null,
    preview_media_id: mediaId,
    preview_thumbnail_url: `/media/${mediaId}.jpg`,
    public_image_available: published,
    active_quick_publish_count: 0,
    active_batch_publication_count: 0,
  };
}

function click(root: HTMLElement, text: string): void {
  const value = button(root, text);
  if (!value) throw new Error(`Missing button ${text}`);
  value.click();
}

function button(root: HTMLElement, text: string): HTMLButtonElement | undefined {
  return [...root.querySelectorAll('button')].find((row) => row.textContent?.includes(text));
}

function select(root: HTMLElement, name: string, value: string): void {
  const input = root.querySelector<HTMLSelectElement>(`[name="${name}"]`);
  if (!input) throw new Error(`Missing select ${name}`);
  input.value = value;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

function setInput(root: HTMLElement, name: string, value: string): void {
  const input = root.querySelector<HTMLInputElement | HTMLTextAreaElement>(`[name="${name}"]`);
  if (!input) throw new Error(`Missing input ${name}`);
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
