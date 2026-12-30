import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { afterEach, vi } from 'vitest';

import { AccountApiService } from '../account/account-api.service';
import { AuthService } from '../core/auth.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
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
    groups = vi.fn(() => of({ items: [], total: 0 }));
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
  async function render(query?: Record<string, string | undefined>) {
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

  it.each(['manufacturers', 'series'])(
    'shows required markers and contextual help for %s',
    async (kind) => {
      const root = await render({ kind, create: '1' });
      const form = root.querySelector<HTMLFormElement>('.record-editor')!;
      const marks = form.querySelectorAll('.required-trigger .required-mark');
      expect(marks).toHaveLength(kind === 'series' ? 2 : 1);
      expect(marks[0].closest('.canonical-name-label')?.querySelector('label')?.htmlFor).toBe(
        'record-name',
      );
      expect(form.querySelectorAll('.canonical-name-label button')).toHaveLength(1);
      expect(marks[0].textContent?.trim()).toBe('*');
      expect(form.querySelector<HTMLInputElement>('#record-name')!.required).toBe(true);
      expect(form.querySelector<HTMLElement>('#catalogue-save-requirement')!.hidden).toBe(true);
      const save = form.querySelector<HTMLButtonElement>('[type=submit]')!;
      expect(save.disabled).toBe(true);
      expect(save.getAttribute('aria-describedby')).toBe('catalogue-save-requirement');
      form.querySelector<HTMLButtonElement>('.canonical-name-label .info-trigger')!.click();
      fixture.detectChanges();
      expect(form.querySelector('[role=note]')!.textContent).toContain('cannot be changed');
      expect(form.querySelector('.editor-actions app-info-disclosure')).toBeNull();
      expect(form.querySelector('#catalogue-save-requirement')!.textContent).toContain(
        'Enter the original name',
      );
      await type(root, '#record-name', 'Test name');
      fixture.detectChanges();
      if (kind === 'series') {
        expect(form.querySelector('#catalogue-save-requirement')!.textContent).toContain(
          'Choose a manufacturer',
        );
        expect(save.disabled).toBe(true);
      } else {
        expect(form.querySelector('#catalogue-save-requirement')).toBeNull();
        expect(save.hasAttribute('aria-describedby')).toBe(false);
        expect(save.disabled).toBe(false);
      }
      expect(api.create).not.toHaveBeenCalled();
    },
  );

  it.each(['manufacturers', 'series'])(
    'keeps the secondary translation in a closed group for %s',
    async (kind) => {
      const root = await render({ kind, edit: kind === 'series' ? SERIES.id : MAKER.id });
      const translation = root.querySelector<HTMLDetailsElement>('details.translations')!;
      expect(translation.open).toBe(false);
      expect(translation.querySelector('[required], [aria-required="true"]')).toBeNull();
      expect(translation.querySelector('#record-name-ru')).not.toBeNull();
      expect(translation.querySelector('#record-description-ru')).not.toBeNull();
      expect(translation.querySelector('#record-name-en')).toBeNull();
      expect(root.querySelector('.mila-editor-back svg')).not.toBeNull();
      translation.open = true;
      await type(root, '#record-description-ru', 'Описание');
      translation.open = false;
      await submit(root);
      expect(api.update).toHaveBeenCalledWith(
        kind,
        expect.anything(),
        expect.objectContaining({
          description_ru: 'Описание',
          display_name_ru: MAKER.display_name_ru,
        }),
      );
    },
  );

  it('stages localized logos before creating a stable target', async () => {
    const root = await render();
    expect(root.querySelector('.record-list')).toBeNull();
    expect(root.querySelector('[role="tablist"]')).toBeNull();
    expect(root.querySelectorAll('app-catalogue-logo-page input[type=file]')).toHaveLength(2);
    expect(api.list).not.toHaveBeenCalled();
    expect(logo.getTarget).not.toHaveBeenCalled();
    await type(root, '#record-name', 'New maker');
    await submit(root);
    expect(api.create).toHaveBeenCalledWith(
      'manufacturers',
      expect.objectContaining({ name: 'New maker' }),
    );
    expect(api.action).not.toHaveBeenCalled();
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(2);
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
    expect(
      (
        fixture.componentInstance as unknown as { selected: () => { lock_version: number } }
      ).selected().lock_version,
    ).toBe(4);
    expect(root.querySelector('.editor-sources')).toBeNull();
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
    const archive = root.querySelector<HTMLButtonElement>('.editor-actions .archive-record')!;
    archive.click();
    fixture.detectChanges();
    expect(root.querySelector('app-confirm-action h2')?.textContent).toContain(
      'Archive this record?',
    );
    root.querySelector<HTMLButtonElement>('app-confirm-action .cancel')!.click();
    fixture.detectChanges();
    expect(api.action).toHaveBeenCalledTimes(1);
    archive.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('app-confirm-action .confirm')!.click();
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
    const issue = root.querySelector('[role="alert"]')!;
    expect(issue.textContent).toContain('another session');
    expect(issue.nextElementSibling).toBe(root.querySelector('.editor-actions'));
    expect(document.activeElement).toBe(issue);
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

  it('edits one visible logo target for the actual group landing manufacturer without requiring query hints', async () => {
    groups.mockReturnValue(
      of({ items: [{ key: 'deagostini', landing_manufacturer_id: MAKER.id }] }),
    );
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(2);
    expect(logo.getTarget).not.toHaveBeenCalledWith('manufacturer', MAKER.id, undefined, 'en');
    expect(logo.getTarget).toHaveBeenLastCalledWith(
      'manufacturer_group',
      'deagostini',
      undefined,
      'en',
    );
    expect(root.querySelector('.group-logo')).toBeNull();
  });

  it('ignores a group query hint that does not belong to this manufacturer', async () => {
    groups.mockReturnValue(
      of({ items: [{ key: 'deagostini', landing_manufacturer_id: 'other-maker' }] }),
    );
    const root = await render({ kind: 'manufacturers', edit: MAKER.id, logoGroup: 'deagostini' });
    expect(root.querySelectorAll('app-catalogue-logo-page')).toHaveLength(2);
    expect(logo.getTarget).toHaveBeenLastCalledWith('manufacturer', MAKER.id, undefined, 'en');
  });

  it('keeps hidden display settings when saving a simplified manufacturer form and places archive after the logo', async () => {
    api.get.mockReturnValue(of({ ...MAKER, display_order: 12, is_catalogue_placeholder: true }));
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    expect(
      root.querySelector<HTMLAnchorElement>('.editor-hero .editor-back-link')?.getAttribute('href'),
    ).toBe('/catalogue');
    expect(root.querySelector('.editor-hero p')).toBeNull();
    expect(root.querySelector('details.advanced-fields')).toBeNull();
    expect(root.querySelector('#record-website')).not.toBeNull();
    expect(root.querySelector('.lifecycle-options')).toBeNull();
    expect(root.querySelector('.inline-logo')).not.toBeNull();
    expect(root.querySelector('.archive-panel')).toBeNull();
    const archive = root.querySelectorAll('.editor-actions [data-record-action="archive"]');
    expect(archive).toHaveLength(1);
    expect(archive[0].textContent?.trim()).toBe('Archive record');
    await submit(root);
    expect(api.update).toHaveBeenCalledWith(
      'manufacturers',
      expect.anything(),
      expect.objectContaining({ display_order: 12, is_catalogue_placeholder: true }),
    );
    expect(api.materialsExportPlan).not.toHaveBeenCalled();
  });

  it('withholds the logo editor on unresolved grouping and retries without losing form edits', async () => {
    groups.mockReturnValueOnce(throwError(() => new Error('offline')));
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    expect(root.querySelector('app-catalogue-logo-page')).toBeNull();
    await type(root, '#record-name-ru', 'Unsaved name');
    groups.mockReturnValue(
      of({ items: [{ key: 'deagostini', landing_manufacturer_id: MAKER.id }] }),
    );
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((b) => b.textContent?.trim() === 'Retry')!
      .click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(logo.getTarget).toHaveBeenLastCalledWith(
      'manufacturer_group',
      'deagostini',
      undefined,
      'en',
    );
    expect(root.querySelector<HTMLInputElement>('#record-name-ru')!.value).toBe('Unsaved name');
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
  it.each([
    { kind: 'manufacturers', create: '1' },
    { kind: 'manufacturers', edit: MAKER.id },
    { kind: 'series', create: '1', manufacturer: MAKER.id },
    { kind: 'series', edit: SERIES.id },
  ])('protects edited descriptions and becomes clean again after reverting: %j', async (query) => {
    const root = await render(query);
    const component = fixture.componentInstance;
    expect(component.canDeactivate('/catalogue')).toBe(true);
    await type(root, '#record-description-ru', 'Description draft');
    const decision = component.canDeactivate('/catalogue');
    fixture.detectChanges();
    expect(root.querySelector('[role=alertdialog]')?.textContent).toContain('Leave without saving');
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    expect(root.querySelector<HTMLTextAreaElement>('#record-description-ru')!.value).toBe(
      'Description draft',
    );
    await type(root, '#record-description-ru', '');
    expect(component.canDeactivate('/catalogue')).toBe(true);
  });

  it.each([
    { kind: 'manufacturers', edit: MAKER.id },
    { kind: 'series', edit: SERIES.id },
  ])('checks a document language change even for the same record identity: %j', async (query) => {
    const root = await render(query);
    await type(root, '#record-description-ru', 'Pending locale description');
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const guard = vi.spyOn(fixture.componentInstance, 'canDeactivate');
    const pending = navigation.request();
    fixture.detectChanges();
    expect(guard).toHaveBeenLastCalledWith();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await pending).toBe(false);
    expect(root.querySelector<HTMLTextAreaElement>('#record-description-ru')!.value).toBe(
      'Pending locale description',
    );
    expect(api.update).not.toHaveBeenCalled();
    const leave = navigation.request();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    expect(await leave).toBe(true);
    fixture.detectChanges();
    expect(root.querySelector('.manage-page')?.hasAttribute('inert')).toBe(true);
    expect(navigation.armUnload()).toBe(true);
    const approved = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(approved);
    expect(approved.defaultPrevented).toBe(false);
    const nextReload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(nextReload);
    expect(nextReload.defaultPrevented).toBe(true);
    navigation.cancel();
  });
  it('warns on reload only while modified, and accepts a successful save as the baseline', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    const clean = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(clean);
    expect(clean.defaultPrevented).toBe(false);
    await type(root, '#record-name-ru', 'New display');
    const dirty = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(dirty);
    expect(dirty.defaultPrevented).toBe(true);
    await submit(root);
    expect(fixture.componentInstance.canDeactivate('/catalogue')).toBe(true);
    expect(root.textContent).not.toContain('Unsaved changes');
    await type(root, '#record-name-ru', 'Another display');
    const decision = fixture.componentInstance.canDeactivate('/catalogue');
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    expect(await decision).toBe(true);
  });

  it('retains failed/conflicting edits and pending logo edits after a metadata save', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    await type(root, '#record-description-en', 'Unsaved description');
    api.update.mockReturnValueOnce(throwError(() => new Error('conflict')));
    api.isConflict.mockReturnValueOnce(true);
    await submit(root);
    const component = fixture.componentInstance as unknown as {
      hasPendingChanges(): boolean;
      logoDirty: { set(value: boolean): void };
    };
    expect(component.hasPendingChanges()).toBe(true);
    expect(root.querySelector<HTMLTextAreaElement>('#record-description-en')!.value).toBe(
      'Unsaved description',
    );
    component.logoDirty.set(true);
    await submit(root);
    expect(component.hasPendingChanges()).toBe(true);
    component.logoDirty.set(false);
    expect(component.hasPendingChanges()).toBe(false);
  });

  it('allows harmless query changes but guards a different record or creation context', async () => {
    await render({ kind: 'series', create: '1', manufacturer: MAKER.id });
    const component = fixture.componentInstance;
    Object.assign(component, { name: 'Pending series' });
    expect(
      component.canDeactivate(
        `/catalogue/manage?kind=series&create=1&manufacturer=${MAKER.id}&return=%2Fcatalogue%3Fpage%3D2`,
      ),
    ).toBe(true);
    const decision = component.canDeactivate(
      '/catalogue/manage?kind=series&create=1&manufacturer=other',
    );
    expect(decision).toBeInstanceOf(Promise);
    fixture.destroy();
    expect(await decision).toBe(false);
  });

  it('preserves description edits when publishing and withholds logo editing for archived records', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    await type(root, '#record-description-en', 'Pending description');
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === 'Publish')!
      .click();
    fixture.detectChanges();
    expect(root.querySelector<HTMLTextAreaElement>('#record-description-en')!.value).toBe(
      'Pending description',
    );
    expect(root.textContent).toContain('Unsaved changes');
    root.querySelector<HTMLButtonElement>('.editor-actions .archive-record')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('app-confirm-action .confirm')!.click();
    fixture.detectChanges();
    expect(root.querySelector('app-catalogue-localized-logos')).toBeNull();
    expect(root.textContent).toContain('Restore this record to edit its logo.');
    expect(root.querySelector<HTMLTextAreaElement>('#record-description-en')!.value).toBe(
      'Pending description',
    );
  });
  it('keeps a pending logo until an explicit discard decision before archive removes its editor', async () => {
    const root = await render({ kind: 'manufacturers', edit: MAKER.id });
    const component = fixture.componentInstance as unknown as {
      logoDirty: { set(value: boolean): void };
    };
    component.logoDirty.set(true);
    root.querySelector<HTMLButtonElement>('.editor-actions .archive-record')!.click();
    fixture.detectChanges();
    expect(api.action).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(root.querySelector('app-catalogue-localized-logos')).not.toBeNull();
    expect(api.action).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('.editor-actions .archive-record')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.action).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('app-confirm-action .confirm')!.click();
    fixture.detectChanges();
    expect(api.action).toHaveBeenCalledWith(
      'manufacturers',
      expect.objectContaining({ id: MAKER.id }),
      'archive',
    );
    expect(root.querySelector('app-catalogue-localized-logos')).toBeNull();
  });
});
