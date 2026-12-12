import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { afterEach, vi } from 'vitest';

import { AccountApiService } from '../account/account-api.service';
import { AuthService } from '../core/auth.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueLogoService } from '../core/catalogue-logo.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueManagePage } from './catalogue-manage-page';

const MAKER = {
  id: 'maker-1',
  name: 'Original maker',
  display_name_ru: 'Производитель',
  editorial_state: 'draft' as const,
  lock_version: 3,
};
const SERIES = { ...MAKER, id: 'series-1', name: 'Original series', manufacturer_id: MAKER.id };

describe('CatalogueManagePage inline record editor', () => {
  let fixture: ComponentFixture<CatalogueManagePage>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let owner: ReturnType<typeof signal<{ is_owner_admin: boolean }>>;
  let api: {
    get: ReturnType<typeof vi.fn>;
    list: ReturnType<typeof vi.fn>;
    create: ReturnType<typeof vi.fn>;
    update: ReturnType<typeof vi.fn>;
    action: ReturnType<typeof vi.fn>;
    isConflict: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
    materialsExportPlan: ReturnType<typeof vi.fn>;
    materialsExportUrl: ReturnType<typeof vi.fn>;
  };
  let logo: { getTarget: ReturnType<typeof vi.fn>; searchTargets: ReturnType<typeof vi.fn> };
  let profile: ReturnType<typeof vi.fn>;
  let groups: ReturnType<typeof vi.fn>;
  let navigate: ReturnType<typeof vi.spyOn>;

  beforeEach(async () => {
    params = new BehaviorSubject(convertToParamMap({ kind: 'manufacturers', create: '1' }));
    owner = signal({ is_owner_admin: true });
    api = {
      get: vi.fn((kind) => of(kind === 'series' ? SERIES : MAKER)),
      list: vi.fn(() => of([MAKER])),
      create: vi.fn((kind, input) => of({ ...(kind === 'series' ? SERIES : MAKER), ...input })),
      update: vi.fn((_kind, record, input) =>
        of({ ...record, ...input, lock_version: record.lock_version + 1 }),
      ),
      action: vi.fn((_kind, record, action) =>
        of({
          ...record,
          editorial_state: action === 'publish' ? 'published' : 'archived',
          lock_version: record.lock_version + 1,
        }),
      ),
      isConflict: vi.fn(() => false),
      errorMessage: vi.fn(() => 'Could not save'),
      materialsExportPlan: vi.fn(() => of({ part_count: 1 })),
      materialsExportUrl: vi.fn(() => '/api/v1/catalogue/exports/materials'),
    };
    logo = {
      getTarget: vi.fn((kind, key, _cursor, locale) =>
        of({
          target: { kind, key, label: key, parent_label: null, editorial_state: 'draft' },
          locale_scope: locale,
          active: null,
          history: [],
          history_next_cursor: null,
          latest_operation: null,
        }),
      ),
      searchTargets: vi.fn(() => of({ items: [], next_cursor: null })),
    };
    profile = vi.fn(() =>
      of({ account_name: 'Mila', email: 'private@example.test', pending_email: null }),
    );
    groups = vi.fn(() =>
      of({ items: [{ key: 'deagostini', landing_manufacturer_id: MAKER.id }], total: 1 }),
    );
    await TestBed.configureTestingModule({
      imports: [CatalogueManagePage],
      providers: [
        provideRouter([]),
        { provide: ActivatedRoute, useValue: { queryParamMap: params } },
        { provide: AuthService, useValue: { user: owner } },
        { provide: AccountApiService, useValue: { profile } },
        { provide: CatalogueAuthoringService, useValue: api },
        { provide: CatalogueLogoService, useValue: logo },
        { provide: CatalogueService, useValue: { listManufacturerGroups: groups } },
      ],
    }).compileComponents();
    navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  });

  afterEach(() => {
    fixture?.destroy();
    vi.restoreAllMocks();
  });
  async function render(query?: Record<string, string>) {
    if (query) params.next(convertToParamMap(query));
    fixture = TestBed.createComponent(CatalogueManagePage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }
  async function type(root: HTMLElement, selector: string, value: string) {
    const input = root.querySelector<HTMLInputElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
  }
  async function submit(root: HTMLElement) {
    root
      .querySelector<HTMLFormElement>('.record-editor')!
      .dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  it('creates a stable draft before showing its fixed-target logo in the same editor', async () => {
    const root = await render();
    expect(root.querySelector('.record-list')).toBeNull();
    expect(root.querySelector('[role="tablist"]')).toBeNull();
    expect(root.querySelector('app-catalogue-logo-page')).toBeNull();
    expect(api.list).not.toHaveBeenCalled();
    expect(root.textContent).toContain('Save this record to add its logo here.');
    await type(root, '#record-name', 'New maker');
    await submit(root);
    expect(api.create).toHaveBeenCalledWith(
      'manufacturers',
      expect.objectContaining({ name: 'New maker' }),
    );
    expect(api.action).not.toHaveBeenCalled();
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(1);
    expect(logo.getTarget).toHaveBeenCalledWith('manufacturer', MAKER.id, undefined, 'en');
    expect(logo.searchTargets).not.toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        replaceUrl: true,
        queryParams: expect.objectContaining({ edit: MAKER.id, create: null }),
      }),
    );
    expect(root.querySelector<HTMLInputElement>('#record-name')!.readOnly).toBe(true);
  });

  it('edits the exact requested record through optimistic locking without implicit publication', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    expect(api.get).toHaveBeenCalledWith('manufacturers', MAKER.id);
    expect(api.list).not.toHaveBeenCalled();
    await type(root, '#record-name-en', 'Revised display');
    await submit(root);
    expect(api.update).toHaveBeenCalledWith(
      'manufacturers',
      expect.objectContaining({ id: MAKER.id, lock_version: 3 }),
      expect.objectContaining({ name: MAKER.name, display_name_en: 'Revised display' }),
    );
    expect(api.action).not.toHaveBeenCalled();
    expect(root.textContent).toContain('Version 4');
  });

  it('keeps publication and archive separate and uses the returned record version', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((b) => b.textContent?.trim() === 'Publish')!
      .click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.action).toHaveBeenLastCalledWith(
      'manufacturers',
      expect.objectContaining({ lock_version: 3 }),
      'publish',
    );
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    root.querySelector<HTMLButtonElement>('.danger-outline')!.click();
    await fixture.whenStable();
    expect(api.action).toHaveBeenLastCalledWith(
      'manufacturers',
      expect.objectContaining({ lock_version: 4, editorial_state: 'published' }),
      'archive',
    );
  });

  it('retains the editor on a conflict and reloads the same identity explicitly', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    api.update.mockReturnValue(throwError(() => new Error('conflict')));
    api.isConflict.mockReturnValue(true);
    api.errorMessage.mockReturnValue('This record changed in another session.');
    await submit(root);
    expect(root.querySelector('[role="alert"]')!.textContent).toContain('another session');
    expect(api.get).toHaveBeenCalledTimes(1);
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((b) => b.textContent?.includes('Reload latest version'))!
      .click();
    expect(api.get).toHaveBeenCalledTimes(2);
    expect(api.create).not.toHaveBeenCalled();
  });

  it('creates a series in its supplied manufacturer context and preserves advanced fields', async () => {
    const root = await render({ kind: 'series', create: '1', manufacturer: MAKER.id });
    expect(api.list).toHaveBeenCalledWith('manufacturers');
    expect(root.querySelector('details.advanced-fields')!.hasAttribute('open')).toBe(false);
    await type(root, '#record-name', 'New series');
    const instance = fixture.componentInstance as unknown as {
      compositionSourceNote: string;
      expectedItemCount: number;
    };
    instance.compositionSourceNote = 'Confirmed catalogue';
    instance.expectedItemCount = 50;
    await submit(root);
    expect(api.create).toHaveBeenCalledWith(
      'series',
      expect.objectContaining({
        manufacturer_id: MAKER.id,
        expected_item_count: 50,
        composition_source_note: 'Confirmed catalogue',
      }),
    );
    expect(logo.getTarget).toHaveBeenLastCalledWith('series', SERIES.id, undefined, 'en');
  });

  it('does not turn a failed edit load into an accidental create form', async () => {
    api.get.mockReturnValue(throwError(() => new Error('unavailable')));
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('app-catalogue-logo-page')).toBeNull();
    expect(root.textContent).toContain('Could not save');
    expect(api.create).not.toHaveBeenCalled();
  });

  it('redirects legacy item creation to the canonical model editor with context', async () => {
    await render({
      kind: 'items',
      create: '1',
      manufacturer: MAKER.id,
      series: SERIES.id,
      group: 'saratov-lineage',
      return: '/catalogue?maker=saratov&page=3',
    });
    expect(navigate).toHaveBeenCalledWith(
      ['/catalogue/manage/items', 'new'],
      expect.objectContaining({
        replaceUrl: true,
        queryParams: expect.objectContaining({
          manufacturer: MAKER.id,
          series: SERIES.id,
          group: 'saratov-lineage',
          return: '/catalogue?maker=saratov&page=3',
        }),
      }),
    );
    expect(api.get).not.toHaveBeenCalled();
    expect(api.list).not.toHaveBeenCalled();
    expect(profile).not.toHaveBeenCalled();
  });

  it('redirects an empty manage URL to the public Catalogue without loading an index', async () => {
    await render({});
    expect(navigate).toHaveBeenCalledWith(['/catalogue'], { replaceUrl: true });
    expect(api.list).not.toHaveBeenCalled();
    expect(api.get).not.toHaveBeenCalled();
    expect(profile).not.toHaveBeenCalled();
  });

  it('ignores a delayed record response after a reused editor moves to another identity', async () => {
    const old = new Subject<typeof MAKER>();
    api.get.mockReturnValueOnce(old);
    await render({ kind: 'manufacturers', edit: MAKER.id });
    const next = { ...MAKER, id: 'maker-2', name: 'Second maker' };
    api.get.mockReturnValue(of(next));
    params.next(convertToParamMap({ kind: 'manufacturers', edit: next.id }));
    fixture.detectChanges();
    await fixture.whenStable();
    old.next(MAKER);
    old.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#record-name').value).toBe('Second maker');
    expect(logo.getTarget).toHaveBeenLastCalledWith('manufacturer', next.id, undefined, 'en');
  });

  it('adds a separately scoped group logo only for its actual landing manufacturer', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id, logoGroup: 'deagostini' });
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(2);
    expect(logo.getTarget).toHaveBeenCalledWith('manufacturer', MAKER.id, undefined, 'en');
    expect(logo.getTarget).toHaveBeenCalledWith(
      'manufacturer_group',
      'deagostini',
      undefined,
      'en',
    );
    const ids = [...root.querySelectorAll<HTMLElement>('[id]')].map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
    groups.mockReturnValue(
      of({ items: [{ key: 'deagostini', landing_manufacturer_id: 'other-maker' }] }),
    );
    params.next(
      convertToParamMap({ kind: 'manufacturers', edit: MAKER.id, logoGroup: 'deagostini' }),
    );
    fixture.detectChanges();
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(1);
    expect(api.get).toHaveBeenCalledTimes(1);
  });

  it('shows no authoring controls or privileged requests to a Reviewer', async () => {
    owner.set({ is_owner_admin: false });
    const root = await render();
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('app-catalogue-logo-page')).toBeNull();
    expect(api.get).not.toHaveBeenCalled();
    expect(api.list).not.toHaveBeenCalled();
    expect(profile).not.toHaveBeenCalled();
  });
});
