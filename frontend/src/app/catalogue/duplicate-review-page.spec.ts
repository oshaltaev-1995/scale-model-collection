import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute } from '@angular/router';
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
    click(root, 'Find deterministic candidates');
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
    click(root, 'Find deterministic candidates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();
    setInput(root, 'reason', 'Reviewed evidence');
    root.querySelector<HTMLInputElement>('[name="confirmed"]')?.click();
    fixture.detectChanges();
    click(root, 'Confirm merge');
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
    click(root, 'Find deterministic candidates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();

    expect(root.textContent).toContain('Owner Admin must make the final canonical merge decision');
    expect(button(root, 'Confirm merge')).toBeUndefined();
    expect(api.execute).not.toHaveBeenCalled();
  });

  it('surfaces a stale preview response without applying a merge', () => {
    api.execute.mockReturnValue(throwError(() => new Error('stale')));
    const root = fixture.nativeElement as HTMLElement;
    click(root, 'Find deterministic candidates');
    fixture.detectChanges();
    select(root, 'candidate', duplicate.id);
    fixture.detectChanges();
    click(root, 'Preview merge');
    fixture.detectChanges();
    setInput(root, 'reason', 'Reviewed evidence');
    root.querySelector<HTMLInputElement>('[name="confirmed"]')?.click();
    fixture.detectChanges();
    click(root, 'Confirm merge');
    fixture.detectChanges();

    expect(root.querySelector('[role="alert"]')?.textContent).toContain('stale');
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
    preview_sha256: 'a'.repeat(64),
    executable: true,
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
