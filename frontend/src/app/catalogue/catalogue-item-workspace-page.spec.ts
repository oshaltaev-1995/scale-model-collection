import { HttpErrorResponse } from '@angular/common/http';
import { Component, LOCALE_ID, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { AuthoringRecord, CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import {
  CatalogueIllustrationItemPublication,
  CatalogueIllustrationReviewDetail,
  CatalogueMediaService,
  CatalogueMediaSubmission,
  CatalogueQuickPublishIntent,
} from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';
import {
  CatalogueTimelinePage,
  CatalogueTimelineService,
} from '../core/catalogue-timeline.service';
import { CatalogueItemWorkspacePage } from './catalogue-item-workspace-page';
import { catalogueEditorPendingChangesGuard } from '../ui/editor-unsaved-changes';

@Component({ template: '<p>Original filtered list</p>' })
class OriginalCatalogueList {}

describe('CatalogueItemWorkspacePage', () => {
  let fixture: ComponentFixture<CatalogueItemWorkspacePage>;
  let authUser: ReturnType<typeof signal>;
  let authoring: ReturnType<typeof authoringApi>;
  let media: ReturnType<typeof mediaApi>;
  let catalogue: ReturnType<typeof catalogueApi>;
  let router: { navigate: ReturnType<typeof vi.fn>; navigateByUrl: ReturnType<typeof vi.fn> };
  let routeParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let routeQuery: BehaviorSubject<ReturnType<typeof convertToParamMap>>;

  async function render(
    options: {
      owner?: boolean;
      itemId?: string;
      mediaOverride?: ReturnType<typeof mediaApi>;
      history?: boolean;
      timelinePage?: CatalogueTimelinePage;
      query?: Record<string, string>;
      authoringRecord?: AuthoringRecord;
      locale?: string;
      taxonomy?: { manufacturer: AuthoringRecord; series: AuthoringRecord };
    } = {},
  ): Promise<void> {
    authUser = signal(user(options.owner ?? true));
    authoring = authoringApi();
    if (options.taxonomy) {
      const { manufacturer, series } = options.taxonomy;
      authoring.list.mockImplementation((kind) =>
        of(kind === 'manufacturers' ? [manufacturer] : [series]),
      );
    }
    if (options.authoringRecord) {
      authoring.get.mockReturnValue(of(options.authoringRecord));
    }
    if (options.query?.['group']) {
      authoring.presentationGroups.mockReturnValue(
        of([
          {
            key: options.query['group'],
            display_name_en: 'Saratov Line',
            display_name_ru: 'Саратовская линия',
            lock_version: 1,
            item_count: 52,
            member_position: null,
          },
        ]),
      );
    }
    media = options.mediaOverride ?? mediaApi();
    catalogue = catalogueApi();
    router = {
      navigate: vi.fn(() => Promise.resolve(true)),
      navigateByUrl: vi.fn(() => Promise.resolve(true)),
    };
    const itemId = options.itemId === undefined ? 'item-a' : options.itemId;
    routeParams = new BehaviorSubject(convertToParamMap(itemId ? { catalogueItemId: itemId } : {}));
    routeQuery = new BehaviorSubject(
      convertToParamMap({
        return: '/catalogue/manage?page=2',
        ...(options.history ? { history: '1' } : {}),
        ...options.query,
      }),
    );
    await TestBed.configureTestingModule({
      imports: [CatalogueItemWorkspacePage],
      providers: [
        { provide: LOCALE_ID, useValue: options.locale ?? 'en' },
        { provide: AuthService, useValue: { user: authUser } },
        { provide: CatalogueAuthoringService, useValue: authoring },
        { provide: CatalogueMediaService, useValue: media },
        { provide: CatalogueService, useValue: catalogue },
        {
          provide: CatalogueTimelineService,
          useValue: {
            get: vi.fn(() => of(options.timelinePage ?? timelinePage())),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: routeParams.asObservable(),
            queryParamMap: routeQuery.asObservable(),
            snapshot: {
              paramMap: routeParams.value,
              queryParamMap: routeQuery.value,
            },
          },
        },
        { provide: Router, useValue: router },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueItemWorkspacePage);
    fixture.detectChanges();
  }

  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  it.each([
    ['ru', 'РАФ-977ДМ «Латвия»'],
    ['en', 'RAF-977DM Latvia'],
  ])('shows the saved %s title and keeps original name separate', async (locale, title) => {
    const saved = {
      ...record(),
      name: 'RAF-977DM "Latvija"',
      display_name_ru: 'РАФ-977ДМ «Латвия»',
      display_name_en: 'RAF-977DM Latvia',
    };
    await render({ locale, authoringRecord: saved });
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent?.trim()).toBe(title);
    expect(root.querySelector('label[for=workspace-name]')?.textContent).toContain('Original name');
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.value).toBe(saved.name);
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.readOnly).toBe(true);
    for (const language of ['ru', 'en']) {
      const field = root.querySelector<HTMLInputElement>(`#workspace-name-${language}`)!;
      expect(field.closest('section')?.classList.contains('record-editor')).toBe(true);
      const translation = root.querySelector<HTMLDetailsElement>('details.translations')!;
      expect(translation.open).toBe(false);
      expect(translation.querySelector('[required], [aria-required="true"]')).toBeNull();
      expect(translation.contains(field)).toBe(language !== locale);
      expect(translation.contains(root.querySelector('#workspace-description-' + language))).toBe(
        language !== locale,
      );
      expect(field.value).toBe(language === 'ru' ? saved.display_name_ru : saved.display_name_en);
    }
  });

  it('keeps one photo beside primary fields beneath the original name', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const form = root.querySelector<HTMLFormElement>('#catalogue-workspace-record-form')!;
    const original = form.querySelector('#workspace-name')!;
    const photo = form.querySelector('.record-photo')!;
    const localized = form.querySelector('#workspace-name-en')!;
    const primaryFields = form.querySelector('.record-primary-fields')!;
    expect(primaryFields).not.toBeNull();
    expect(localized.closest('.record-primary-fields')).toBe(primaryFields);
    expect(photo.parentElement).toBe(primaryFields.parentElement);
    expect(original.compareDocumentPosition(photo) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      photo.compareDocumentPosition(localized) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(root.querySelectorAll('.visual-panel')).toHaveLength(1);
    expect(form.querySelector('form')).toBeNull();
    const pencil = photo.querySelector<HTMLButtonElement>('.photo-edit-action')!;
    expect(pencil.getAttribute('aria-label')).toBe('Replace image');
    expect(pencil.getAttribute('type')).toBe('button');
    pencil.click();
    fixture.detectChanges();
    expect(root.querySelector('input[type=file]')).not.toBeNull();
    expect(authoring.update).not.toHaveBeenCalled();
    expect(authoring.create).not.toHaveBeenCalled();
  });

  it('keeps guidance on fields and groupings, with no help icon next to Save', async () => {
    await render({ itemId: 'new', query: { group: 'saratov-historical-lineage-v1' } });
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const form = root.querySelector<HTMLFormElement>('#catalogue-workspace-record-form')!;
    expect(form.querySelectorAll('.required-trigger .required-mark')).toHaveLength(2);
    expect(form.querySelector<HTMLInputElement>('#workspace-name')!.required).toBe(true);
    expect(form.querySelector<HTMLButtonElement>('[type=submit]')!.disabled).toBe(true);
    expect(form.querySelector<HTMLElement>('#workspace-save-reason')!.hidden).toBe(true);
    for (const [area, text] of [
      ['.canonical-name-label', 'cannot be changed'],
      ['.record-photo', 'review the photo'],
      ['.localized-details summary', 'Saratov line'],
    ]) {
      const help = form.querySelector<HTMLButtonElement>(area + ' .info-trigger')!;
      expect(help.getAttribute('aria-expanded')).toBe('false');
      help.click();
      fixture.detectChanges();
      expect(form.querySelectorAll('[role=note]')).toHaveLength(1);
      expect(form.querySelector('[role=note]')!.textContent).toContain(text);
    }
    expect(form.querySelector('[role=note]')!.textContent).toContain('is optional');
    expect(form.querySelector('.catalogue-editor-actions app-info-disclosure')).toBeNull();
    expect(form.querySelector('details[open]')).toBeNull();
    expect(authoring.create).not.toHaveBeenCalled();
  });

  it('opens immutable-name help only from the adjacent information control', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const name = root.querySelector<HTMLInputElement>('#workspace-name')!;
    const help = root.querySelector<HTMLButtonElement>(
      '.canonical-name-label app-info-disclosure button',
    )!;
    expect(help.getAttribute('aria-label')).toBe('Original name. Required field. More information');
    expect(help.querySelector('.required-mark')?.textContent).toBe('*');
    expect(help.querySelector('.info-icon')).toBeNull();
    expect(help.getAttribute('aria-expanded')).toBe('false');
    expect(root.textContent).not.toContain('The original name is fixed.');
    expect(root.querySelector('.canonical-note')).toBeNull();
    expect(name.getAttribute('aria-describedby')).toBeNull();
    help.click();
    fixture.detectChanges();
    expect(help.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('[role=note]')?.textContent).toContain(
      'The original name is set when the record is created and cannot be changed afterwards. To change the name shown on the site, use the RU and EN fields below.',
    );
    expect(name.readOnly).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).toBeNull();
    expect(authoring.create).not.toHaveBeenCalled();
    expect(authoring.update).not.toHaveBeenCalled();
  });

  it('keeps a failed edit out of create mode and retries the same model', async () => {
    const unavailable = mediaApi();
    unavailable.getIllustrationReviewItem.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 503 })),
    );
    await render({ mediaOverride: unavailable, query: { image: 'upload' } });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent?.trim()).toBe('Edit model');
    expect(root.querySelector('#workspace-name, #workspace-file')).toBeNull();
    const component = fixture.componentInstance as unknown as {
      name: string;
      manufacturerId: string;
      saveRecord(): void;
    };
    component.name = 'Accidental duplicate';
    component.manufacturerId = 'maker-a';
    component.saveRecord();
    expect(authoring.create).not.toHaveBeenCalled();
    expect(authoring.update).not.toHaveBeenCalled();
    component.name = '';
    component.manufacturerId = '';
    root.querySelector<HTMLButtonElement>('[role=alert] button')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(unavailable.getIllustrationReviewItem).toHaveBeenLastCalledWith('item-a');
    expect(root.querySelector('[role=alert]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.value).toBe(record().name);
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.readOnly).toBe(true);
    expect(root.querySelector('#workspace-file')).not.toBeNull();
  });

  it('saves a real draft before opening photo upload for a new model', async () => {
    await render({ itemId: 'new' });
    const saved = { ...record(), id: 'item-created', editorial_state: 'draft' as const };
    const response = new Subject<typeof saved>();
    authoring.create.mockReturnValue(response);
    authoring.get.mockReturnValue(of(saved));
    const root = fixture.nativeElement as HTMLElement;
    const add = root.querySelector<HTMLButtonElement>('.photo-add-action')!;
    expect(add.disabled).toBe(false);
    expect(add.classList.contains('upload-tile')).toBe(true);
    expect(root.querySelector('.archive-record')).toBeNull();
    const file = root.querySelector<HTMLInputElement>('input[type=file]')!;
    const pick = vi.spyOn(file, 'click');
    add.click();
    expect(pick).toHaveBeenCalled();
    expect(authoring.create).not.toHaveBeenCalled();
    Object.defineProperty(file, 'files', {
      value: [new File(['test'], 'model.png', { type: 'image/png' })],
    });
    file.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(root.querySelector('.local-preview-stage')).not.toBeNull();
    const component = fixture.componentInstance as unknown as {
      name: string;
      manufacturerId: string;
      saveRecord(): void;
    };
    component.name = 'New photo model';
    component.manufacturerId = 'maker-a';
    component.saveRecord();
    expect(authoring.create).toHaveBeenCalledTimes(1);
    expect(media.createUploadIntent).not.toHaveBeenCalled();
    expect(media.createQuickPublishIntent).not.toHaveBeenCalled();
    response.next(saved);
    response.complete();
    fixture.detectChanges();
    expect(router.navigate).toHaveBeenCalledWith(['/catalogue/manage/items', 'item-created'], {
      queryParams: { return: '/catalogue/manage?page=2' },
      replaceUrl: true,
    });
    expect(root.querySelector('input[type=file]')).not.toBeNull();
    expect(media.createUploadIntent).not.toHaveBeenCalled();
    expect(media.createQuickPublishIntent).not.toHaveBeenCalled();
  });

  it('keeps translations, additional facts and grouping controls separate', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.record-primary-fields #workspace-description-en')).not.toBeNull();
    expect(root.querySelector('.translations #workspace-description-ru')).not.toBeNull();
    const grid = root.querySelector('.localized-details:not(.translations) .localized-grid')!;
    const labels = [...grid.querySelectorAll('label')].map((label) => label.getAttribute('for'));
    expect(labels).toEqual([
      'workspace-prototype-years',
      'workspace-release-date',
      'workspace-order',
      'workspace-aliases',
    ]);
    expect(
      root.querySelector('.grouping-details app-catalogue-item-group-memberships'),
    ).not.toBeNull();
    expect(root.querySelector('.grouping-details h3')).toBeNull();
  });

  it('uses the server-projected legacy fallback for the workspace title', async () => {
    await render({
      locale: 'ru',
      authoringRecord: { ...record(), name: 'RAF-2203', display_name: 'РАФ-2203' },
    });
    expect(fixture.nativeElement.querySelector('h1').textContent.trim()).toBe('РАФ-2203');
  });

  it('keeps the single photo and its two save options in the record preview', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector<HTMLInputElement>('.record-photo input[type=file]')!;
    expect(input.multiple).toBe(false);
    expect(root.querySelector('#workspace-upload-panel, .upload-panel, .photo-save')).toBeNull();
    Object.defineProperty(input, 'files', {
      value: [new File(['test'], 'model.png', { type: 'image/png' })],
    });
    input.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(root.querySelectorAll('.record-photo .image-stage')).toHaveLength(1);
    expect(root.querySelector('.photo-save')?.textContent).toContain('Save without publishing');
    expect(root.querySelector('.photo-save')?.textContent).toContain('Save and publish photo');
    expect(root.querySelector('.photo-save')?.textContent).toContain('your own photo');
    expect(media.createUploadIntent).not.toHaveBeenCalled();
  });

  it('prefills a compatible manufacturer, series and grouping and sends the exact group with the draft', async () => {
    await render({
      itemId: 'new',
      query: {
        manufacturer: 'maker-a',
        series: 'series-a',
        group: 'saratov-historical-lineage-v1',
      },
    });
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const field = root.querySelector<HTMLInputElement>('#workspace-name')!;
    const group = root.querySelector<HTMLSelectElement>('#workspace-presentation-group')!;
    expect(root.textContent).toContain('Test manufacturer · Test series');
    expect(group.value).toBe('saratov-historical-lineage-v1');
    expect(group.selectedOptions[0]?.textContent?.trim()).toBe('Saratov line');
    expect(group.closest<HTMLDetailsElement>('details')?.open).toBe(false);

    field.value = 'Contextual model';
    field.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    root
      .querySelector<HTMLButtonElement>('#catalogue-workspace-record-form [type=submit]')!
      .click();
    expect(authoring.create).toHaveBeenCalledWith(
      'items',
      expect.objectContaining({
        manufacturer_id: 'maker-a',
        series_id: 'series-a',
        presentation_group_key: 'saratov-historical-lineage-v1',
        name: 'Contextual model',
      }),
    );
  });

  it('keeps an independent grouping when the creation context changes manufacturer', async () => {
    await render({
      itemId: 'new',
      query: {
        manufacturer: 'maker-a',
        series: 'series-a',
        group: 'saratov-historical-lineage-v1',
      },
    });
    const component = fixture.componentInstance as unknown as {
      manufacturerChanged(value: string): void;
      seriesId: string;
      presentationGroupKey: string;
    };
    component.manufacturerChanged('different-maker');
    expect(component.seriesId).toBe('');
    expect(component.presentationGroupKey).toBe('saratov-historical-lineage-v1');
  });

  it.each([
    { locale: 'en-US', makerLabel: 'Technopark', seriesLabel: 'City models', translated: true },
    { locale: 'ru-RU', makerLabel: 'Технопарк', seriesLabel: 'Городские модели', translated: true },
    {
      locale: 'en-US',
      makerLabel: 'Canonical maker',
      seriesLabel: 'Canonical series',
      translated: false,
    },
  ])(
    'matches the selected context in $locale with translated=$translated',
    async ({ locale, makerLabel, seriesLabel, translated }) => {
      const saved = { ...record(), article_number: 'MODEL-17' };
      await render({
        itemId: 'new',
        locale,
        query: { manufacturer: 'maker-a', series: 'series-a' },
        authoringRecord: saved,
        taxonomy: {
          manufacturer: {
            id: 'maker-a',
            name: 'Canonical maker',
            display_name_en: translated ? 'Technopark' : null,
            display_name_ru: 'Технопарк',
            editorial_state: 'published',
            lock_version: 1,
          },
          series: {
            id: 'series-a',
            manufacturer_id: 'maker-a',
            name: 'Canonical series',
            display_name_en: translated ? 'City models' : null,
            display_name_ru: 'Городские модели',
            editorial_state: 'published',
            lock_version: 1,
          },
        },
      });
      const root = fixture.nativeElement as HTMLElement;
      const expectContext = (suffix = '') => {
        expect(root.querySelector('.context-line')?.textContent?.trim()).toBe(
          `${makerLabel} · ${seriesLabel}${suffix}`,
        );
        const pickers = root.querySelectorAll<HTMLInputElement>(
          '#catalogue-workspace-record-form input[role="combobox"]',
        );
        expect(pickers[0].placeholder).toBe(makerLabel);
        expect(pickers[1].placeholder).toBe(seriesLabel);
      };
      await fixture.whenStable();
      expectContext();

      routeParams.next(convertToParamMap({ catalogueItemId: saved.id }));
      fixture.detectChanges();
      await fixture.whenStable();
      expectContext(' · MODEL-17');
    },
  );

  it('offers one archive action alongside Save and allows cancellation with Escape', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const buttons = root.querySelectorAll<HTMLButtonElement>('[data-record-action="archive"]');
    expect(buttons).toHaveLength(1);
    expect(buttons[0].closest('.catalogue-editor-actions')).not.toBeNull();
    buttons[0].focus();
    buttons[0].click();
    fixture.detectChanges();
    await fixture.whenStable();
    const confirm = root.querySelector<HTMLElement>('app-confirm-action dialog')!;
    expect(confirm.querySelector('h2')?.textContent?.trim()).toBe('Archive this model?');
    expect(document.activeElement).toBe(confirm.querySelector('.cancel'));
    expect(root.querySelector('.lifecycle-actions')).not.toBeNull();
    confirm.dispatchEvent(new Event('cancel', { cancelable: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(authoring.action).not.toHaveBeenCalled();
    expect(root.querySelector('app-confirm-action')).toBeNull();
    expect(root.querySelector('.record-lifecycle')).toBeNull();
    expect(
      root.querySelector('.catalogue-editor-actions [data-record-action="delete"]'),
    ).not.toBeNull();
    expect(document.activeElement).toBe(root.querySelector('.archive-record'));
  });

  it('requires a separate deletion confirmation and makes the remaining workspace read-only', async () => {
    await render();
    authoring.action.mockReturnValueOnce(
      of({
        ...record(),
        editorial_state: 'deleted',
        lock_version: 5,
        deleted_at: '2026-11-11T10:30:00Z',
      }),
    );
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('[data-record-action="delete"]')!.click();
    fixture.detectChanges();
    expect(authoring.action).not.toHaveBeenCalled();
    expect(root.textContent).toContain('their photos and purchase details will be kept');
    const confirmation = root.querySelector('app-confirm-action dialog')!;
    expect(confirmation.querySelector('button')!.classList.contains('cancel')).toBe(true);
    confirmation.querySelector<HTMLButtonElement>('.confirm')!.click();
    fixture.detectChanges();

    expect(authoring.action).toHaveBeenCalledWith(
      'items',
      expect.objectContaining({
        id: 'item-a',
        lock_version: 4,
      }),
      'delete',
    );
    expect(root.textContent).toContain('Model deleted from the Catalogue.');
    expect(root.querySelector('#catalogue-workspace-record-form')).toBeNull();
    expect(root.querySelector('app-catalogue-timeline-panel')).not.toBeNull();
  });

  it('refreshes a model grouping when publication advances the record revision', async () => {
    const draft = { ...record(), editorial_state: 'draft' as const };
    await render({ authoringRecord: draft });
    expect(authoring.presentationGroups).toHaveBeenCalledExactlyOnceWith(draft.id);
    const published = { ...record(), lock_version: draft.lock_version + 1 };
    authoring.action.mockReturnValueOnce(of(published));
    authoring.get.mockReturnValue(of(published));
    const root = fixture.nativeElement as HTMLElement;
    const click = (label: string) =>
      [...root.querySelectorAll<HTMLButtonElement>('button')]
        .find((button) => button.textContent?.trim() === label)!
        .click();

    click('Publish Catalogue record');
    fixture.detectChanges();
    click('Publish record');
    fixture.detectChanges();

    expect(authoring.action).toHaveBeenCalledWith('items', draft, 'publish');
    expect(authoring.presentationGroups.mock.calls).toEqual([[draft.id], [draft.id]]);
  });

  it('opens the exact model upload form from a Catalogue image action and keeps its return', async () => {
    await render();
    routeQuery.next(convertToParamMap({ image: 'upload', return: '/catalogue/items/item-a' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('#workspace-file')).not.toBeNull();
    expect(root.textContent).toContain('Guided model');
    (fixture.componentInstance as unknown as { back(): void }).back();
    expect(router.navigateByUrl).toHaveBeenCalledWith('/catalogue/items/item-a');
    routeQuery.next(convertToParamMap({ return: '/catalogue/items/item-a' }));
    fixture.detectChanges();
    expect(root.querySelector('.record-photo #workspace-file[hidden]')).not.toBeNull();
    expect(root.querySelector('.record-photo .task-panel')?.textContent).toContain(
      'Publish this model image',
    );
    expect(root.querySelector('.workspace-flow')).toBeNull();
  });

  it('opens the current selected candidate ahead of a past completed Quick Publish', async () => {
    const workspaceMedia = mediaApi();
    const currentReview = review();
    currentReview.media_history.unshift({
      source: 'catalogue_media',
      id: 'previous-media',
      status: 'approved',
      content_sha256: 'b'.repeat(64),
      url: '/media/previous.jpg',
    });
    workspaceMedia.getIllustrationReviewItem.mockReturnValue(of(currentReview));
    workspaceMedia.getLatestQuickPublishIntent.mockReturnValue(
      of(quickIntent({ status: 'published', catalogue_media_id: 'previous-media' })),
    );
    await render({ mediaOverride: workspaceMedia });
    const root = fixture.nativeElement as HTMLElement;
    expect(workspaceMedia.getForReview).toHaveBeenCalledExactlyOnceWith('media-a');
    expect(root.querySelector('.record-photo .task-panel')?.textContent).toContain(
      'Publish this model image',
    );
    expect(root.querySelector('.workspace-flow')).toBeNull();
    expect(root.querySelector('.record-photo #workspace-file[hidden]')).not.toBeNull();
  });

  it('does not open an upload form for a Reviewer deep link', async () => {
    await render({ owner: false });
    routeQuery.next(convertToParamMap({ image: 'upload', return: '/catalogue/items/item-a' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('#workspace-file')).toBeNull();
  });

  it('shows a merged record history without loading mutation controls', async () => {
    const mergedPage = timelinePage({
      item: {
        id: 'item-a',
        name: 'Merged duplicate',
        editorial_state: 'archived',
        is_tombstone: true,
        survivor_item_id: 'item-survivor',
        survivor_name: 'Surviving model',
      },
    });
    await render({ history: true, timelinePage: mergedPage });
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Merged duplicate');
    expect(root.textContent).toContain('Merged into Surviving model');
    expect(root.textContent).toContain('Duplicate merge completed');
    expect(root.querySelector('.record-editor')).toBeNull();
    expect(authoring.get).not.toHaveBeenCalled();
    expect(media.getIllustrationReviewItem).not.toHaveBeenCalled();
  });

  it('switches workspace identity on a reused route and ignores the delayed old response', async () => {
    const oldReview = new Subject<CatalogueIllustrationReviewDetail>();
    const routedMedia = mediaApi();
    const secondReview: CatalogueIllustrationReviewDetail = {
      ...review(),
      id: 'item-b',
      name: 'Second routed model',
      candidate_media_id: 'media-b',
      selection: {
        ...review().selection!,
        media_id: 'media-b',
      },
      media_history: [
        {
          ...review().media_history[0]!,
          id: 'media-b',
        },
      ],
    };
    routedMedia.getIllustrationReviewItem
      .mockReturnValueOnce(oldReview.asObservable())
      .mockReturnValue(of(secondReview));
    routedMedia.getItemPublication.mockImplementation((itemId: string) =>
      of(
        publication({
          item_id: itemId,
          selected_media_id: itemId === 'item-b' ? 'media-b' : 'media-a',
        }),
      ),
    );
    routedMedia.getForReview.mockImplementation((mediaId: string) =>
      of({
        ...candidate(),
        id: mediaId,
        target: {
          ...candidate().target,
          id: mediaId === 'media-b' ? 'item-b' : 'item-a',
          name: mediaId === 'media-b' ? 'Second routed model' : 'Guided model',
        },
      }),
    );
    await render({ mediaOverride: routedMedia });

    authoring.get.mockImplementation((_kind: string, itemId: string) =>
      of({
        ...record(),
        id: itemId,
        name: itemId === 'item-b' ? 'Second routed model' : 'Guided model',
      }),
    );
    catalogue.getItem.mockImplementation((itemId: string) =>
      of({
        id: itemId,
        name: itemId === 'item-b' ? 'Second routed model' : 'Guided model',
        manufacturer: { id: 'maker-a', name: 'Test manufacturer' },
        series: null,
        primary_image: null,
      }),
    );

    routeParams.next(convertToParamMap({ catalogueItemId: 'item-b' }));
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect((fixture.nativeElement as HTMLElement).textContent).toContain('Second routed model');
    });
    expect(routedMedia.getIllustrationReviewItem).toHaveBeenCalledWith('item-b');
    expect(routedMedia.getForReview).toHaveBeenCalledWith('media-b');

    oldReview.next(review());
    oldReview.complete();
    await Promise.resolve();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Second routed model');
    expect(text).not.toContain('Guided model');
  });

  it('resets an existing record when the reused route moves to the create workspace', async () => {
    await render();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.value).toBe('Guided model');

    routeParams.next(convertToParamMap({ catalogueItemId: 'new' }));
    await fixture.whenStable();
    fixture.detectChanges();

    const nameInput = root.querySelector<HTMLInputElement>('#workspace-name');
    expect(nameInput?.value).toBe('');
    expect(nameInput?.readOnly).toBe(false);

    nameInput!.value = 'Fresh Catalogue model';
    nameInput!.dispatchEvent(new Event('input'));
    const component = fixture.componentInstance as unknown as {
      manufacturerId: string;
    };
    component.manufacturerId = 'maker-a';
    fixture.detectChanges();
    root
      .querySelector<HTMLFormElement>('#catalogue-workspace-record-form')!
      .dispatchEvent(new Event('submit'));

    expect(authoring.create).toHaveBeenCalledTimes(1);
    expect(authoring.update).not.toHaveBeenCalled();
  });

  it('preserves a newly saved draft across the real reused-route transition to its ID', async () => {
    const actualAuthUser = signal(user(true));
    const actualAuthoring = authoringApi();
    const actualMedia = mediaApi();
    const actualCatalogue = catalogueApi();
    const saved = {
      ...record(),
      id: 'item-created',
      name: 'Fresh Catalogue model',
      editorial_state: 'draft' as const,
    };
    actualAuthoring.create.mockReturnValue(of(saved));
    actualAuthoring.get.mockImplementation((_kind: string, itemId: string) =>
      of(itemId === saved.id ? saved : record()),
    );

    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'catalogue/manage/items/:catalogueItemId',
            component: CatalogueItemWorkspacePage,
            canDeactivate: [catalogueEditorPendingChangesGuard],
            runGuardsAndResolvers: 'paramsOrQueryParamsChange',
          },
          { path: 'catalogue/manufacturers/:id', component: OriginalCatalogueList },
        ]),
        { provide: AuthService, useValue: { user: actualAuthUser } },
        { provide: CatalogueAuthoringService, useValue: actualAuthoring },
        { provide: CatalogueMediaService, useValue: actualMedia },
        { provide: CatalogueService, useValue: actualCatalogue },
        {
          provide: CatalogueTimelineService,
          useValue: { get: vi.fn(() => of(timelinePage())) },
        },
      ],
    }).compileComponents();
    const returnUrl = '/catalogue/manufacturers/maker-a?page=2&brand=brand-a&sort=name_asc';
    const harness = await RouterTestingHarness.create(
      `/catalogue/manage/items/item-a?return=${encodeURIComponent(returnUrl)}`,
    );
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(harness.routeNativeElement?.textContent).toContain('Guided model');
    });

    await harness.navigateByUrl(
      `/catalogue/manage/items/new?return=${encodeURIComponent(returnUrl)}`,
      CatalogueItemWorkspacePage,
    );
    harness.detectChanges();
    const createRoot = harness.routeNativeElement!;
    expect(createRoot.querySelector<HTMLInputElement>('#workspace-name')?.value).toBe('');

    const component = harness.routeDebugElement!.componentInstance as {
      name: string;
      manufacturerId: string;
      saveRecord(): void;
    };
    component.name = saved.name;
    component.manufacturerId = 'maker-a';
    component.saveRecord();

    const actualRouter = TestBed.inject(Router);
    await vi.waitFor(() =>
      expect(actualRouter.url).toContain('/catalogue/manage/items/item-created'),
    );
    harness.detectChanges();

    expect(actualAuthoring.create).toHaveBeenCalledTimes(1);
    expect(actualAuthoring.update).not.toHaveBeenCalled();
    expect(harness.routeNativeElement?.textContent).toContain(
      'Draft saved. You can add its image without leaving this workspace.',
    );
    expect(
      harness.routeNativeElement?.querySelector<HTMLInputElement>('#workspace-name')?.value,
    ).toBe(saved.name);

    Object.assign(harness.routeDebugElement!.componentInstance, {
      colourName: 'Saved before next',
    });
    const actions = harness.routeNativeElement!.querySelector('.catalogue-editor-actions')!;
    actions.querySelector<HTMLButtonElement>('button[type=button]')!.click();
    await vi.waitFor(() => expect(actualRouter.url).toContain('/catalogue/manage/items/new'));
    harness.detectChanges();
    expect(actualRouter.url).toContain('manufacturer=maker-a');
    expect(
      harness.routeNativeElement?.querySelector<HTMLInputElement>('#workspace-name')?.value,
    ).toBe('');
    expect(actualAuthoring.update).toHaveBeenCalledTimes(1);
    expect(actualAuthoring.create).toHaveBeenCalledTimes(1);
    expect(harness.routeNativeElement?.querySelector('[role=alertdialog]')).toBeNull();
    harness.routeNativeElement!.querySelector<HTMLAnchorElement>('.editor-back-link')!.click();
    await vi.waitFor(() => expect(actualRouter.url).toBe(returnUrl));
    expect(harness.routeNativeElement?.textContent).toContain('Original filtered list');
  });

  it('clears a merged tombstone when the reused route moves to the create workspace', async () => {
    const mergedPage = timelinePage({
      item: {
        id: 'item-a',
        name: 'Merged duplicate',
        editorial_state: 'archived',
        is_tombstone: true,
        survivor_item_id: 'item-survivor',
        survivor_name: 'Surviving model',
      },
    });
    await render({ history: true, timelinePage: mergedPage });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Merged duplicate');

    routeParams.next(convertToParamMap({ catalogueItemId: 'new' }));
    routeQuery.next(convertToParamMap({ return: '/catalogue/manage?page=2' }));
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).not.toContain('Merged duplicate record');
    expect(root.querySelector('h1')?.textContent?.trim()).toBe('New Catalogue model');
    expect(root.querySelector('.record-editor')).not.toBeNull();
    expect(root.querySelector<HTMLInputElement>('#workspace-name')?.value).toBe('');
  });

  it('retains the selected photo if the replacement chooser is cancelled or the file is invalid', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector<HTMLInputElement>('#workspace-file')!;
    const choose = (files: File[]) => {
      Object.defineProperty(input, 'files', { configurable: true, value: files });
      input.dispatchEvent(new Event('change'));
      fixture.detectChanges();
    };
    choose([new File(['image'], 'first.jpeg', { type: 'image/jpeg' })]);
    expect(
      root.querySelector(
        '.image-source-details, #workspace-content-kind, #workspace-rights-basis, #workspace-evidence-note',
      ),
    ).toBeNull();
    const first = root.querySelector('.local-preview-stage img')!;
    expect(first).not.toBeNull();
    choose([]);
    expect(root.querySelector('.local-preview-stage img')).toBe(first);
    choose([new File(['text'], 'invalid.txt', { type: 'text/plain' })]);
    expect(root.textContent).toContain('Choose a JPEG, PNG or WebP image.');
    expect(root.querySelector('.local-preview-stage img')).toBe(first);
    expect(root.querySelector('.discard-local-photo')).not.toBeNull();
    expect(media.createUploadIntent).not.toHaveBeenCalled();
  });

  it('sends one exact Quick Publish authorization and never chains privileged browser calls', async () => {
    await render();
    const intent = quickIntent({ status: 'processing', current_step: 'processing' });
    media.createQuickPublishIntent.mockReturnValueOnce(
      of({
        submission: { ...candidate(), status: 'awaiting_upload' as const },
        upload: {
          url: 'https://storage.test/upload',
          fields: { key: 'quarantine/key' },
          expires_at: '2026-10-28T12:00:00Z',
          maximum_bytes: 20 * 1024 * 1024,
        },
        intent,
      }),
    );
    media.finalize.mockReturnValueOnce(of({ ...candidate(), status: 'quarantined' as const }));
    media.getLatestQuickPublishIntent.mockReturnValue(of(intent));
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve({ ok: true })),
    );
    const component = fixture.componentInstance as unknown as {
      selectedFile: File;
      hasPendingChanges(): boolean;
      uploadCandidate(mode: 'quick_publish'): Promise<void>;
    };
    component.selectedFile = new File(['synthetic'], 'owner-checked.png', {
      type: 'image/png',
    });

    await component.uploadCandidate('quick_publish');
    fixture.detectChanges();

    expect(component.hasPendingChanges()).toBe(false);
    expect(media.createQuickPublishIntent).toHaveBeenCalledWith(
      'item-a',
      'owner-checked.png',
      'image/png',
      expect.objectContaining({ rights_basis: 'own_work', rights_confirmed: true }),
      expect.objectContaining({
        contentKind: 'photograph',
        prototypeGranularity: null,
        expectedItemLockVersion: 4,
        authorizeRecordPublication: false,
      }),
    );
    expect(media.finalize).toHaveBeenCalledTimes(1);
    expect(media.approve).not.toHaveBeenCalled();
    expect(media.selectCandidate).not.toHaveBeenCalled();
    expect(media.decideIllustration).not.toHaveBeenCalled();
    expect(media.publishItem).not.toHaveBeenCalled();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Preparing image');
  });

  it('requires a separate exact-draft publication confirmation only for Quick Publish', async () => {
    await render();
    const draftRecord = { ...record(), editorial_state: 'draft' as const };
    const draftReview = { ...review(), editorial_state: 'draft' as const };
    const component = fixture.componentInstance as unknown as {
      record: { set(value: typeof draftRecord): void };
      review: { set(value: typeof draftReview): void };
      selectedFile: File;
      quickPublishDraftConfirmed: { set(value: boolean): void };
    };
    component.record.set(draftRecord);
    component.review.set(draftReview);
    component.selectedFile = new File(['synthetic'], 'draft.png', { type: 'image/png' });
    fixture.detectChanges();

    const buttons = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('button'),
    ];
    const candidateButton = buttons.find((button) =>
      button.textContent?.includes('Save without publishing'),
    );
    const quickButton = buttons.find((button) =>
      button.textContent?.includes('Publish the model and photo'),
    );
    expect(candidateButton?.disabled).toBe(false);
    expect(quickButton?.disabled).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Also publish this model’s card',
    );

    component.quickPublishDraftConfirmed.set(true);
    fixture.detectChanges();
    expect(quickButton?.disabled).toBe(false);
  });

  it('restores a durable publishing state after reload without repeating domain mutations', async () => {
    const durableMedia = mediaApi();
    durableMedia.getLatestQuickPublishIntent.mockReturnValue(
      of(quickIntent({ status: 'advancing', current_step: 'image_publication' })),
    );
    await render({ mediaOverride: durableMedia });

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Publishing image');
    expect(root.textContent).toContain('checking that it appears in the Catalogue');
    expect(root.textContent).not.toContain('publication checkpoint');
    expect(root.textContent).not.toContain('Check status');
    expect(media.approve).not.toHaveBeenCalled();
    expect(media.selectCandidate).not.toHaveBeenCalled();
    expect(media.decideIllustration).not.toHaveBeenCalled();
    expect(media.publishItem).not.toHaveBeenCalled();
  });

  it('shows an active file transfer as progress instead of an interrupted-upload error', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      quickIntent: { set(value: CatalogueQuickPublishIntent): void };
      uploadStage: { set(value: 'uploading'): void };
    };
    component.quickIntent.set(
      quickIntent({ status: 'awaiting_upload', current_step: 'awaiting_upload' }),
    );
    component.uploadStage.set('uploading');
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Uploading file');
    expect(root.textContent).toContain('Keep this page open until the file transfer finishes');
    expect(root.textContent).not.toContain('File transfer incomplete');
    expect(root.textContent).not.toContain('Refresh');
  });

  it.each([
    [
      'stale',
      'CATALOGUE_QUICK_PUBLISH_ITEM_CHANGED',
      'model details changed',
      'Model data changed',
    ],
    [
      'blocked',
      'CATALOGUE_ILLUSTRATION_ITEM_NOT_READY',
      'not ready for image publication',
      'Publication blocked',
    ],
    [
      'failed',
      'MEDIA_STORAGE_UNAVAILABLE',
      'storage is temporarily unavailable',
      'Image processing failed',
    ],
    [
      'verification_failed',
      'CATALOGUE_QUICK_PUBLISH_VERIFICATION_FAILED',
      'could not confirm that it loads',
      'Publication verification failed',
    ],
  ] as const)(
    'keeps the %s Quick Publish blocker visible and specific',
    async (status, code, copy, title) => {
      await render();
      media.errorMessage.mockReturnValueOnce(copy);
      const component = fixture.componentInstance as unknown as {
        quickIntent: { set(value: CatalogueQuickPublishIntent): void };
      };
      component.quickIntent.set(
        quickIntent({
          status,
          current_step: status,
          error_code: code,
          can_retry_verification: status === 'verification_failed',
        }),
      );
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      expect(root.textContent).toContain(title);
      expect(root.textContent).not.toContain('Review required');
      expect(root.textContent).toContain(copy);
      expect(root.textContent?.includes('Check published image')).toBe(
        status === 'verification_failed',
      );
    },
  );

  it('uses an existing candidate without diagnostics or forcing re-upload', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;

    expect(root.querySelector('.state-summary')).toBeNull();
    expect(root.querySelector('.technical-panel')).toBeNull();
    expect(root.querySelector('app-catalogue-timeline-panel')).toBeNull();
    expect(root.querySelector('.image-options')).toBeNull();
    expect(root.querySelector('.record-photo .task-panel')?.textContent).toContain(
      'Publish this model image',
    );
    expect(root.querySelector('.workspace-flow')).toBeNull();
    expect(media.getForReview).toHaveBeenCalledWith('media-a');
    expect(media.createUploadIntent).not.toHaveBeenCalled();
  });

  it('keeps candidate selection beside the photo options without publishing or submitting metadata', async () => {
    const api = mediaApi();
    const detail = review();
    detail.selection = null;
    detail.media_history.push({ ...detail.media_history[0], id: 'media-b' });
    api.getIllustrationReviewItem.mockReturnValue(of(detail));
    await render({ mediaOverride: api });
    const component = fixture.componentInstance as unknown as {
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.publicItem.set(publicItemWithImage());
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const options = root.querySelector<HTMLDetailsElement>('.record-photo .image-options')!;
    expect(options.open).toBe(false);
    expect(root.querySelectorAll('.task-panel')).toHaveLength(1);
    expect(root.querySelector('.candidate-stage')).toBeNull();
    expect(root.textContent).not.toContain('Current step');
    options.querySelector('summary')!.click();
    const choose = options.querySelector<HTMLButtonElement>('.task-panel button.primary')!;
    expect(choose.type).toBe('button');
    expect(choose.textContent?.trim()).toBe('Use this photo');
    choose.click();
    fixture.detectChanges();
    expect(api.selectCandidate).toHaveBeenCalledWith('media-a');
    expect(api.publishItem).not.toHaveBeenCalled();
    expect(authoring.update).not.toHaveBeenCalled();
  });

  it('promotes the prepared candidate instead of rendering an empty public placeholder', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;

    expect(root.querySelector('.public-stage')).toBeNull();
    expect(root.querySelector('.candidate-stage img')).not.toBeNull();
    expect(root.textContent).toContain('Prepared candidate');
    expect(root.textContent).not.toContain('No Catalogue image yet');
  });

  it('shows the public image and a staged replacement with unambiguous labels', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      publication: { set(value: CatalogueIllustrationItemPublication): void };
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.publication.set(
      publication({
        latest_event_number: 1,
        publication_state: 'replacement_staged',
        public_projection_available: true,
        published_media_id: 'media-old',
      }),
    );
    component.publicItem.set(publicItemWithImage('media-old'));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.image-stage')).toHaveLength(2);
    expect(root.textContent).toContain('Visible in Catalogue');
    expect(root.textContent).toContain('Prepared replacement');
    expect(root.querySelector('.replacement-note')?.classList.contains('alert')).toBe(false);
    expect(root.querySelector('.task-panel.replacement-ready')).not.toBeNull();
    const openConfirmation = [...root.querySelectorAll<HTMLButtonElement>('button')].find(
      (button) => button.textContent?.trim() === 'Replace published image',
    );
    expect(openConfirmation).toBeDefined();
    openConfirmation?.click();
    fixture.detectChanges();
    expect(root.textContent).toContain('Replace the published image?');
    expect(media.publishItem).not.toHaveBeenCalled();
  });

  it('keeps the workspace readable when public and candidate image delivery fails', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      publication: { set(value: CatalogueIllustrationItemPublication): void };
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.publication.set(
      publication({
        latest_event_number: 1,
        publication_state: 'replacement_staged',
        public_projection_available: true,
        published_media_id: 'media-old',
      }),
    );
    component.publicItem.set(publicItemWithImage('media-old'));
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLImageElement>('.public-stage img')?.dispatchEvent(new Event('error'));
    root.querySelector<HTMLImageElement>('.candidate-stage img')?.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(root.querySelector('.public-stage img')).toBeNull();
    expect(root.querySelector('.candidate-stage .image-open > img')).toBeNull();
    expect(root.querySelector('.candidate-stage app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.textContent).toContain('Public image load failed; do not treat it as verified.');
  });

  it('keeps the Reviewer workspace read-only without exposing administrative diagnostics', async () => {
    await render({ owner: false });
    const root = fixture.nativeElement as HTMLElement;

    expect(root.textContent).toContain('Review only');
    expect(root.querySelector('app-catalogue-timeline-panel')).toBeNull();
    expect(root.querySelector('.image-admin-actions')).toBeNull();
    expect(root.textContent).not.toContain('Rights and technical details');
    expect(root.querySelector('.record-editor')).toBeNull();
    expect(root.querySelector('.upload-panel')).toBeNull();
    expect(root.textContent).not.toContain('Review the current blockers');
    expect(root.textContent).not.toContain('Publish public image');
    expect(root.textContent?.match(/Review only/g)).toHaveLength(1);
    expect(root.querySelector('.task-panel.read-only')).not.toBeNull();
    expect(authoring.get).not.toHaveBeenCalled();
  });

  it('treats a factory-linked canonical selection as an existing candidate', async () => {
    await render();
    const factoryReview = review();
    factoryReview.selection = { ...factoryReview.selection!, attempt_id: 'attempt-a' };
    factoryReview.media_history.push({
      source: 'illustration_attempt',
      id: 'attempt-a',
      attempt_number: 2,
      illustration_job_id: 'job-a',
      qa_recommendation: 'approve',
      url: '/media/factory-attempt.jpg',
    });
    const component = fixture.componentInstance as unknown as {
      review: { set(value: CatalogueIllustrationReviewDetail): void };
      nextAction(): string;
    };
    component.review.set(factoryReview);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(component.nextAction()).toBe('publish_image');
    expect(root.textContent).not.toContain('Selected from the factory lineage');
    expect(root.querySelector('.technical-panel')).toBeNull();
    expect(root.textContent).not.toContain('Add image');
  });

  it('publishes only the exact item fingerprint and does not silently run earlier decisions', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const openConfirmation = [...root.querySelectorAll<HTMLButtonElement>('button')].find(
      (button) => button.textContent?.includes('Publish public image'),
    );
    openConfirmation?.click();
    fixture.detectChanges();
    const confirm = [...root.querySelectorAll<HTMLButtonElement>('button')].find(
      (button) => button.textContent?.trim() === 'Publish image',
    );
    confirm?.click();
    fixture.detectChanges();

    expect(media.publishItem).toHaveBeenCalledWith('item-a', 'f'.repeat(64));
    expect(media.approve).not.toHaveBeenCalled();
    expect(media.selectCandidate).not.toHaveBeenCalled();
    expect(media.decideIllustration).not.toHaveBeenCalled();
  });

  it('reloads a stale publication state without automatically retrying the mutation', async () => {
    await render();
    media.publishItem.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE' } },
          }),
      ),
    );
    const component = fixture.componentInstance as unknown as {
      publishImage(): void;
    };
    component.publishImage();
    fixture.detectChanges();

    expect(media.publishItem).toHaveBeenCalledTimes(1);
    expect(media.getItemPublication).toHaveBeenCalledTimes(2);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'This model changed after you reviewed it',
    );
  });

  it('creates a stable draft and keeps the Owner in the same guided workspace', async () => {
    await render({ itemId: '' });
    const component = fixture.componentInstance as unknown as {
      name: string;
      manufacturerId: string;
      saveRecord(): void;
    };
    component.name = 'New test model';
    component.manufacturerId = 'maker-a';
    component.saveRecord();
    fixture.detectChanges();

    expect(authoring.create).toHaveBeenCalledWith(
      'items',
      expect.objectContaining({ name: 'New test model', manufacturer_id: 'maker-a' }),
    );
    expect(router.navigate).toHaveBeenCalledWith(['/catalogue/manage/items', 'item-a'], {
      queryParams: { return: '/catalogue/manage?page=2' },
      replaceUrl: true,
    });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Draft saved. You can add its image without leaving this workspace.',
    );
  });

  it('rejects unsupported files and explains the explicit save attestation without an extra gate', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();
    const input = root.querySelector<HTMLInputElement>('#workspace-file');
    expect(input).not.toBeNull();

    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['not an image'], 'candidate.txt', { type: 'text/plain' })],
    });
    input?.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(root.textContent).toContain('Choose a JPEG, PNG or WebP image.');

    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['synthetic'], 'candidate.png', { type: 'image/png' })],
    });
    input?.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(root.querySelector('.visual-panel .local-preview-stage img')).not.toBeNull();
    expect(root.querySelector('.visual-panel .empty-image-state')).toBeNull();
    expect(root.querySelectorAll('.record-photo .image-stage')).toHaveLength(1);
    expect(root.textContent).toContain(
      'By saving, you confirm that this is your own photo and it may be published in the catalogue.',
    );
    expect(
      [...root.querySelectorAll<HTMLButtonElement>('button')].find((button) =>
        button.textContent?.includes('Save without publishing'),
      )?.disabled,
    ).toBe(false);
  });

  it('does not duplicate the prepared image once the same media is publicly active', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      publication: { set(value: CatalogueIllustrationItemPublication): void };
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.publication.set(
      publication({
        latest_event_number: 1,
        publication_state: 'active',
        public_projection_available: true,
        published_media_id: 'media-a',
      }),
    );
    component.publicItem.set(publicItemWithImage());
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).querySelectorAll('.image-stage')).toHaveLength(1);
  });

  it('keeps a published image with one replacement action and no technical section', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      publication: { set(value: CatalogueIllustrationItemPublication): void };
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.publication.set(
      publication({
        latest_event_number: 1,
        publication_state: 'active',
        public_projection_available: true,
        published_media_id: 'media-a',
      }),
    );
    component.publicItem.set(publicItemWithImage());
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.task-panel')).toBeNull();
    expect(root.querySelector('.visual-panel .replace-image-action')?.textContent).toContain(
      'Replace',
    );
    expect(root.querySelector('.workspace-header .eyebrow')).toBeNull();
    expect(root.querySelector('.record-state')).toBeNull();
    expect(root.querySelector('.back-link')).toBeNull();
    expect(root.textContent).not.toContain('Next step');
    expect(root.querySelectorAll('.replace-image-action')).toHaveLength(1);
    expect(root.querySelectorAll('.catalogue-editor-actions a')).toHaveLength(1);
    expect(root.querySelector('a.public-link.primary-action')).toBeNull();
    expect(root.textContent).not.toContain('Public image verified');
    expect(root.querySelector('.technical-panel')).toBeNull();
    expect(root.querySelector('.state-summary')).toBeNull();
    expect(root.querySelector('app-catalogue-timeline-panel')).toBeNull();
    expect(root.textContent).not.toContain('Candidate rights and provenance');
    expect(root.textContent).not.toContain('Publication blockers');
    expect(root.textContent).not.toContain('Technical identity');
    expect(root.querySelector<HTMLDetailsElement>('.image-admin-actions')?.open).toBe(false);
  });

  it('offers replacement for a visible published image even without a local candidate row', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      record: { set(value: AuthoringRecord): void };
      review: { set(value: CatalogueIllustrationReviewDetail): void };
      candidate: { set(value: null): void };
      publicItem: { set(value: ReturnType<typeof publicItemWithImage>): void };
    };
    component.record.set({ ...record(), editorial_state: 'published' });
    component.review.set({
      ...review(),
      selection: null,
      media_history: [],
      review_state: 'no_image',
    });
    component.candidate.set(null);
    component.publicItem.set(publicItemWithImage());
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelector('.visual-panel .replace-image-action')?.textContent,
    ).toContain('Replace');
    expect(fixture.nativeElement.querySelector('.task-panel')).toBeNull();
    expect(fixture.nativeElement.querySelector('.visual-panel')?.textContent).not.toContain(
      'Add an image',
    );
  });

  it('keeps image options discoverable and remembers an explicit candidate choice', async () => {
    await render();
    const second = {
      source: 'catalogue_media' as const,
      id: 'media-b',
      status: 'approved' as const,
      content_sha256: 'b'.repeat(64),
      url: '/media/second.jpg',
    };
    const updatedReview = review();
    updatedReview.media_history.push(second);
    const component = fixture.componentInstance as unknown as {
      review: { set(value: CatalogueIllustrationReviewDetail): void };
    };
    component.review.set(updatedReview);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector<HTMLDetailsElement>('.image-options')?.open).toBe(false);
    expect(root.querySelector('.visual-panel .image-options')).not.toBeNull();
    expect(root.textContent).toContain('Images: 2');
    expect(root.querySelector('.technical-panel')).toBeNull();
    expect(root.querySelector('.candidate-strip')?.getAttribute('role')).toBe('group');
    const options = root.querySelectorAll<HTMLButtonElement>('.candidate-card');
    options[1]?.click();
    fixture.detectChanges();

    expect(router.navigate).toHaveBeenCalledWith([], {
      relativeTo: expect.anything(),
      queryParams: { candidate: 'media-b' },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
    expect(root.querySelectorAll('.candidate-nav')).toHaveLength(2);
  });

  it('keeps replacement decisions beside the image and requires a review comment', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const actions = root.querySelector<HTMLDetailsElement>('.visual-panel .image-admin-actions')!;
    expect(actions).not.toBeNull();
    expect(actions.open).toBe(false);
    actions.open = true;
    const replace = actions.querySelector<HTMLButtonElement>('.image-review-action button.danger')!;
    expect(replace.disabled).toBe(true);
    replace.click();
    expect(media.decideIllustration).not.toHaveBeenCalled();
    const reason = actions.querySelector<HTMLTextAreaElement>('#workspace-decision-comment')!;
    reason.value = 'The execution does not match the model.';
    reason.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(replace.disabled).toBe(false);
    replace.click();
    fixture.detectChanges();
    expect(media.decideIllustration).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'item-a' }),
      'replacement_required',
      'The execution does not match the model.',
    );
    expect(root.querySelector('.technical-panel')).toBeNull();
  });

  it('keeps image revocation in image actions with a required reason and owner guards', async () => {
    await render();
    const component = fixture.componentInstance as unknown as {
      publication: { set(value: CatalogueIllustrationItemPublication): void };
    };
    component.publication.set(publication({ latest_event_number: 1, publication_state: 'active' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const actions = root.querySelector<HTMLDetailsElement>('.visual-panel .image-admin-actions')!;
    actions.open = true;
    actions.querySelector<HTMLButtonElement>('.image-revoke-action button')!.click();
    fixture.detectChanges();
    const confirm = actions.querySelector<HTMLButtonElement>('.image-revoke-action button.danger')!;
    expect(confirm.disabled).toBe(true);
    const reason = actions.querySelector<HTMLTextAreaElement>('#workspace-revoke-reason')!;
    reason.value = 'Replace the incorrect image.';
    reason.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(confirm.disabled).toBe(false);
    confirm.click();
    fixture.detectChanges();
    expect(media.revokeItem).toHaveBeenCalledWith('item-a', 'Replace the incorrect image.');
    expect(root.querySelector('.technical-panel')).toBeNull();
  });

  it('opens the existing accessible photo viewer for the candidate', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.candidate-stage .image-open')?.click();
    fixture.detectChanges();

    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    expect(root.querySelector('[role="dialog"]')?.getAttribute('aria-label')).toBe('Photo viewer');
  });

  it('uses a truthful empty state when no candidate exists', async () => {
    await render();
    const emptyReview = review();
    emptyReview.selection = null;
    emptyReview.decision = null;
    emptyReview.review_state = 'no_image';
    emptyReview.media_history = [];
    const component = fixture.componentInstance as unknown as {
      review: { set(value: CatalogueIllustrationReviewDetail): void };
      candidate: { set(value: null): void };
      activeCandidateId: { set(value: string): void };
    };
    component.review.set(emptyReview);
    component.candidate.set(null);
    component.activeCandidateId.set('');
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.photo-preview app-catalogue-media-placeholder')).toBeNull();
    expect(root.querySelector('.photo-add-action')?.textContent).toContain('Add photo');
    expect(root.querySelector('button.upload-tile svg[aria-hidden]')).not.toBeNull();
    expect(root.querySelector('.task-panel')).toBeNull();
  });

  it('offers a separate technical recheck of the exact stale candidate', async () => {
    const api = mediaApi();
    api.getForReview.mockReturnValueOnce(
      of({
        ...candidate(),
        status: 'approved',
        technical_recheck_required: true,
        technical_recheck_fingerprint: 'current-review-token',
      }),
    );
    await render({ mediaOverride: api });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.state-summary')).toBeNull();
    expect(root.querySelector('.technical-panel')).toBeNull();
    const recheck = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Repeat technical review',
    );
    expect(recheck).toBeDefined();
    recheck?.click();
    fixture.detectChanges();
    expect(media.recheckTechnicalReview).toHaveBeenCalledExactlyOnceWith(
      'media-a',
      'current-review-token',
    );
    expect(media.selectCandidate).not.toHaveBeenCalled();
    expect(media.decideIllustration).not.toHaveBeenCalled();
    expect(media.publishItem).not.toHaveBeenCalled();
    expect(root.textContent).toContain('Publication is a separate step.');
  });

  it.each([
    ['candidate', 'quick_publish', 'Retry saving candidate'],
    ['quick_publish', 'candidate', 'Retry saving and publishing'],
  ] as const)(
    'retries %s finalization with the same media ID and one file transfer',
    async (mode, otherMode, retryLabel) => {
      await render();
      const upload = {
        submission: { ...candidate(), status: 'awaiting_upload' as const },
        upload: {
          url: 'https://storage.test/upload',
          fields: {},
          expires_at: '2026-11-14T12:00:00Z',
          maximum_bytes: 20_000,
        },
      };
      media.createUploadIntent.mockReturnValueOnce(of(upload));
      media.createQuickPublishIntent.mockReturnValueOnce(of({ ...upload, intent: quickIntent() }));
      media.finalize.mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 0 })));
      media.finalize.mockReturnValueOnce(of({ ...candidate(), status: 'quarantined' as const }));
      const transfer = vi.fn(() => Promise.resolve({ ok: true }));
      vi.stubGlobal('fetch', transfer);
      const component = fixture.componentInstance as unknown as {
        selectedFile: File;
        uploadCandidate(mode: 'candidate' | 'quick_publish'): Promise<void>;
      };
      component.selectedFile = new File(['synthetic'], 'candidate.png', { type: 'image/png' });
      await component.uploadCandidate(mode);
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('.record-photo [role="alert"]')?.textContent).toContain(
        'The file was uploaded. Saving could not be completed.',
      );
      const actions = [
        ...root.querySelectorAll<HTMLButtonElement>('.photo-save .upload-actions button'),
      ];
      expect(actions.map((button) => button.textContent?.trim())).toEqual([retryLabel]);
      expect(actions[0].disabled).toBe(false);
      await component.uploadCandidate(otherMode);
      actions[0].click();
      await fixture.whenStable();
      expect(media.createUploadIntent).toHaveBeenCalledTimes(mode === 'candidate' ? 1 : 0);
      expect(media.createQuickPublishIntent).toHaveBeenCalledTimes(
        mode === 'quick_publish' ? 1 : 0,
      );
      expect(transfer).toHaveBeenCalledTimes(1);
      expect(media.finalize).toHaveBeenCalledTimes(2);
      expect(media.finalize.mock.calls[0]).toEqual(media.finalize.mock.calls[1]);
    },
  );

  it('reports object-storage failure without claiming that a candidate was created', async () => {
    await render();
    media.createUploadIntent.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 503,
            error: { detail: { code: 'CATALOGUE_MEDIA_STORAGE_UNAVAILABLE' } },
          }),
      ),
    );
    media.errorMessage.mockReturnValueOnce('Object storage is temporarily unavailable.');
    const component = fixture.componentInstance as unknown as {
      selectedFile: File;
      uploadCandidate(): Promise<void>;
    };
    component.selectedFile = new File(['synthetic'], 'candidate.png', { type: 'image/png' });
    await component.uploadCandidate();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Object storage is temporarily unavailable.',
    );
    expect(media.finalize).not.toHaveBeenCalled();
  });
  it('registers model and pending image drafts for a language change without a same-item bypass', async () => {
    await render();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const component = fixture.componentInstance as unknown as {
      colourName: string;
      selectedFile: File | null;
    };
    const file = new File(['unuploaded'], 'pending-language.png', { type: 'image/png' });
    component.colourName = 'Uncommitted blue';
    component.selectedFile = file;
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const guard = vi.spyOn(fixture.componentInstance, 'canDeactivate');
    const pending = navigation.request();
    fixture.detectChanges();
    expect(guard).toHaveBeenLastCalledWith();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await pending).toBe(false);
    expect(component.colourName).toBe('Uncommitted blue');
    expect(component.selectedFile).toBe(file);
    expect(authoring.update).not.toHaveBeenCalled();
    expect(media.finalize).not.toHaveBeenCalled();
    const leave = navigation.request();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    expect(await leave).toBe(true);
    expect(navigation.armUnload()).toBe(true);
    const approved = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(approved);
    expect(approved.defaultPrevented).toBe(false);
    const ordinary = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(ordinary);
    expect(ordinary.defaultPrevented).toBe(true);
    navigation.cancel();
  });
  it('protects model colour edits, accepts successful Save, and detects edits after that save', async () => {
    await render();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const component = fixture.componentInstance;
    expect(component.canDeactivate('/catalogue')).toBe(true);
    const colour = root.querySelector<HTMLInputElement>('#workspace-colour')!;
    colour.value = 'Blue';
    colour.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
    const dirtyUnload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(dirtyUnload);
    expect(dirtyUnload.defaultPrevented).toBe(true);
    const decision = component.canDeactivate('/catalogue');
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    expect(colour.value).toBe('Blue');
    root
      .querySelector<HTMLFormElement>('#catalogue-workspace-record-form')!
      .dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(component.canDeactivate('/catalogue')).toBe(true);
    const cleanUnload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(cleanUnload);
    expect(cleanUnload.defaultPrevented).toBe(false);
    colour.value = 'Red';
    colour.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.textContent).toContain('Unsaved changes');
    const leave = component.canDeactivate('/catalogue');
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    expect(await leave).toBe(true);
  });

  it('retains failed metadata and leaves image drafts dirty after the metadata is saved', async () => {
    await render();
    await fixture.whenStable();
    const component = fixture.componentInstance as unknown as {
      colourName: string;
      selectedFile: File | null;
      hasPendingChanges(): boolean;
      saveRecord(): void;
    };
    component.colourName = 'Uncommitted colour';
    authoring.update.mockReturnValueOnce(throwError(() => new Error('conflict')));
    authoring.isConflict.mockReturnValueOnce(true);
    component.saveRecord();
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const actions = root.querySelector('.catalogue-editor-actions')!;
    const issue = actions.previousElementSibling!;
    expect(issue.getAttribute('role')).toBe('alert');
    expect(issue.textContent).toContain('Catalogue authoring failed');
    expect(document.activeElement).toBe(issue);
    expect(root.querySelectorAll('.feedback')).toHaveLength(1);
    expect(component.hasPendingChanges()).toBe(true);
    expect(component.colourName).toBe('Uncommitted colour');
    component.selectedFile = new File(['image'], 'pending.png', { type: 'image/png' });
    component.saveRecord();
    expect(component.hasPendingChanges()).toBe(true);
    component.selectedFile = null;
    fixture.detectChanges();
    await fixture.whenStable();
    expect(actions.previousElementSibling?.textContent).toContain('Catalogue record saved');
    expect(root.querySelectorAll('.feedback')).toHaveLength(1);
    expect(component.hasPendingChanges()).toBe(false);
  });

  it('does not replace pending metadata when image workflow refreshes the record', async () => {
    await render();
    await fixture.whenStable();
    const component = fixture.componentInstance as unknown as {
      colourName: string;
      loadWorkspace(refresh: boolean): void;
      hasPendingChanges(): boolean;
    };
    component.colourName = 'Pending blue';
    authoring.get.mockReturnValue(of({ ...record(), colour_name: 'Server red', lock_version: 99 }));
    component.loadWorkspace(false);
    fixture.detectChanges();
    expect(component.colourName).toBe('Pending blue');
    expect(component.hasPendingChanges()).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Unsaved changes');
  });

  it.each([true, false])(
    'retains a pending file inline until discarded (existing image %s)',
    async (hasImage) => {
      await render();
      if (!hasImage) {
        const emptyReview = {
          ...review(),
          selection: null,
          decision: null,
          review_state: 'no_image',
          media_history: [],
        } as CatalogueIllustrationReviewDetail;
        const state = fixture.componentInstance as unknown as {
          review: { set(value: CatalogueIllustrationReviewDetail): void };
          candidate: { set(value: null): void };
          activeCandidateId: { set(value: string): void };
        };
        state.review.set(emptyReview);
        state.candidate.set(null);
        state.activeCandidateId.set('');
        fixture.detectChanges();
      }
      const root = fixture.nativeElement as HTMLElement;
      const opener = root.querySelector<HTMLButtonElement>(
        hasImage ? '.photo-edit-action' : '.photo-add-action',
      )!;
      opener.focus();
      opener.click();
      fixture.detectChanges();
      const component = fixture.componentInstance as unknown as {
        selectFile(event: Event): void;
        selectedFile: File | null;
        hasPendingChanges(): boolean;
      };
      const file = new File(['image'], 'pending.png', { type: 'image/png' });
      const input = root.querySelector<HTMLInputElement>('#workspace-file')!;
      Object.defineProperty(input, 'files', { value: [file] });
      input.dispatchEvent(new Event('change'));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.photo-save')).not.toBeNull();
      expect(root.querySelectorAll('.record-photo input[type=file]')).toHaveLength(1);
      expect(component.selectedFile).toBe(file);
      expect(component.hasPendingChanges()).toBe(true);

      root.querySelector<HTMLButtonElement>('.discard-local-photo')!.click();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(component.selectedFile).toBeNull();
      expect(component.hasPendingChanges()).toBe(false);
      expect(root.querySelector('.local-preview-stage')).toBeNull();
      expect(document.activeElement).toBe(
        root.querySelector(hasImage ? '.photo-edit-action' : '.photo-add-action'),
      );
      expect(media.createUploadIntent).not.toHaveBeenCalled();
    },
  );

  it('allows harmless candidate queries but guards a different item and new-record context', async () => {
    await render();
    Object.assign(fixture.componentInstance, { colourName: 'Pending' });
    expect(
      fixture.componentInstance.canDeactivate(
        '/catalogue/manage/items/item-a?candidate=media-b&history=1',
      ),
    ).toBe(true);
    const decision = fixture.componentInstance.canDeactivate('/catalogue/manage/items/item-b');
    expect(decision).toBeInstanceOf(Promise);
    fixture.destroy();
    expect(await decision).toBe(false);
  });
  it('guards a changed manufacturer context when reusing the new-model route', async () => {
    await render({ itemId: 'new', query: { manufacturer: 'maker-a' } });
    Object.assign(fixture.componentInstance, { name: 'Uncommitted model' });
    expect(
      fixture.componentInstance.canDeactivate(
        '/catalogue/manage/items/new?manufacturer=maker-a&return=%2Fcatalogue%3Fpage%3D2',
      ),
    ).toBe(true);
    const decision = fixture.componentInstance.canDeactivate(
      '/catalogue/manage/items/new?manufacturer=maker-b',
    );
    expect(decision).toBeInstanceOf(Promise);
    fixture.destroy();
    expect(await decision).toBe(false);
  });
  it('opens the single file chooser directly from Replace', async () => {
    await render();
    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector<HTMLInputElement>('#workspace-file')!;
    const choose = vi.spyOn(input, 'click');
    const opener = root.querySelector<HTMLButtonElement>('.photo-edit-action')!;
    opener.focus();
    opener.click();
    await fixture.whenStable();
    expect(choose).toHaveBeenCalledOnce();
    expect(opener.disabled).toBe(false);
    expect(root.querySelector('#workspace-upload-panel')).toBeNull();
    expect(document.activeElement).toBe(opener);
  });

  it('keeps focus on Add photo after cancelling file selection', async () => {
    await render();
    const state = fixture.componentInstance as unknown as {
      review: { set(value: CatalogueIllustrationReviewDetail): void };
      candidate: { set(value: null): void };
      activeCandidateId: { set(value: string): void };
    };
    state.review.set({
      ...review(),
      selection: null,
      decision: null,
      review_state: 'no_image',
      media_history: [],
    });
    state.candidate.set(null);
    state.activeCandidateId.set('');
    fixture.detectChanges();
    const add = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.photo-add-action',
    )!;
    add.focus();
    add.click();
    fixture.detectChanges();
    fixture.detectChanges();
    await Promise.resolve();
    expect(document.activeElement).toBe(add);
    expect(fixture.componentInstance.canDeactivate('/catalogue')).toBe(true);
  });
});

function user(owner: boolean) {
  return {
    id: 'user-a',
    email: owner ? 'owner@example.com' : 'reviewer@example.com',
    preferred_locale: 'en' as const,
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-a',
    default_collection_name: 'Collection',
    is_catalogue_reviewer: true,
    is_owner_admin: owner,
  };
}

function record(): AuthoringRecord {
  return {
    id: 'item-a',
    name: 'Guided model',
    manufacturer_id: 'maker-a',
    series_id: 'series-a',
    editorial_state: 'published' as const,
    lock_version: 4,
  };
}

function review(): CatalogueIllustrationReviewDetail {
  return {
    id: 'item-a',
    item_lock_version: 4,
    name: 'Guided model',
    display_name_ru: 'Модель',
    editorial_state: 'published',
    issue_number: null,
    article_number: 'TEST-1',
    manufacturer_id: 'maker-a',
    manufacturer_name: 'Test manufacturer',
    series_id: 'series-a',
    series_name: 'Test series',
    presentation_group: null,
    review_state: 'suitable',
    selection: {
      media_id: 'media-a',
      attempt_id: null,
      content_sha256: 'a'.repeat(64),
      selection_fingerprint: 's'.repeat(64),
      processing_status: 'approved',
      thumbnail_url: '/media/thumbnail.jpg',
      detail_url: '/media/detail.jpg',
    },
    decision: {
      id: 'decision-a',
      decision: 'suitable',
      comment: 'Exact model match',
      decision_source: 'owner',
      reviewer_user_id: 'user-a',
      source_ref: null,
      selection_fingerprint: 's'.repeat(64),
    },
    public_state: 'withheld',
    public_reason: 'item_checkpoint_missing',
    image_state: 'ready',
    owner_action_required: true,
    candidate_media_id: 'media-a',
    candidate_status: 'approved',
    candidate_thumbnail_url: '/media/thumbnail.jpg',
    candidate_source: 'manual_upload',
    candidate_count: 1,
    publication_ready: true,
    publication_blockers: [],
    publication_state: 'unpublished',
    media_history: [
      {
        source: 'catalogue_media',
        id: 'media-a',
        status: 'approved',
        content_sha256: 'a'.repeat(64),
        url: '/media/detail.jpg',
      },
    ],
    decision_history: [],
    related_releases: [],
  };
}

function publication(
  overrides: Partial<CatalogueIllustrationItemPublication> = {},
): CatalogueIllustrationItemPublication {
  return {
    item_id: 'item-a',
    ready: true,
    blockers: [],
    readiness_fingerprint: 'f'.repeat(64),
    selected_media_id: 'media-a',
    published_media_id: null,
    latest_event_number: null,
    publication_state: 'unpublished',
    public_projection_available: false,
    ...overrides,
  };
}

function candidate(): CatalogueMediaSubmission {
  return {
    id: 'media-a',
    target: {
      id: 'item-a',
      manufacturer: 'Test manufacturer',
      name: 'Guided model',
      merged_from_id: null,
    },
    original_target_catalogue_item_id: 'item-a',
    status: 'approved',
    error_code: null,
    view_type: null,
    content_kind: 'photograph',
    prototype_granularity: null,
    caption: null,
    detected_media_type: 'image/jpeg',
    byte_size: 100,
    width: 1200,
    height: 800,
    checksum_sha256: 'a'.repeat(64),
    rights_basis: 'own_work',
    rights_declaration_version: 'catalogue-media-rights-v1',
    rights_declared_at: '2026-10-27T00:00:00Z',
    source_url: null,
    licence_name: null,
    licence_url: null,
    permission_reference: null,
    evidence_note: 'Synthetic test image',
    attribution_required: false,
    public_attribution: null,
    review_fingerprint: 'r'.repeat(64),
    review_reason: 'Owner approved',
    reviewed_at: '2026-10-27T00:00:00Z',
    duplicate_of_id: null,
    is_primary: false,
    upload_expires_at: '2026-10-28T00:00:00Z',
    created_at: '2026-10-27T00:00:00Z',
    derivatives: [],
    submitter_email: null,
    illustration_evidence: null,
  };
}

function quickIntent(
  overrides: Partial<CatalogueQuickPublishIntent> = {},
): CatalogueQuickPublishIntent {
  return {
    id: 'quick-intent-a',
    catalogue_item_id: 'item-a',
    catalogue_media_id: 'media-a',
    status: 'processing',
    current_step: 'processing',
    error_code: null,
    initial_editorial_state: 'published',
    authorize_record_publication: false,
    publication_id: null,
    public_derivative_id: null,
    finalized_at: '2026-10-28T09:00:00Z',
    verified_at: null,
    completed_at: null,
    created_at: '2026-10-28T09:00:00Z',
    updated_at: '2026-10-28T09:00:00Z',
    can_retry_verification: false,
    steps: [],
    ...overrides,
  };
}

function timelinePage(overrides: Partial<CatalogueTimelinePage> = {}): CatalogueTimelinePage {
  return {
    item: {
      id: 'item-a',
      name: 'Guided model',
      editorial_state: 'published',
      is_tombstone: false,
      survivor_item_id: null,
      survivor_name: null,
    },
    items: [
      {
        event_id: 'merge:timeline-a',
        catalogue_item_id: 'item-a',
        event_type: 'merge.completed',
        family: 'merge',
        occurred_at: '2026-10-29T10:00:00Z',
        message_code: 'catalogue.timeline.merge.completed',
        parameters: {
          state: null,
          fact: null,
          origin: null,
          decision: null,
          source: null,
          action: null,
          step: null,
          result: null,
          scope_kind: null,
          scope_key: null,
          role: 'original_duplicate',
          outcome: null,
          review_basis: null,
        },
        actor_label: 'Owner Example',
        actor_relationship: 'performed_by',
        source: { kind: 'catalogue_item_merge', id: 'timeline-a' },
        related: {
          media_id: null,
          selection_id: null,
          decision_id: null,
          publication_id: null,
          intent_id: null,
          batch_id: null,
          merge_id: 'timeline-a',
          original_catalogue_item_id: 'item-a',
          survivor_catalogue_item_id: 'item-survivor',
          duplicate_catalogue_item_id: 'item-a',
        },
        technical_details: {
          state_code: null,
          action_code: null,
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
          viewed_merge_role: 'original_duplicate',
          current_status: null,
          lock_version: null,
          review_basis: null,
        },
        preview: null,
      },
    ],
    next_cursor: null,
    ...overrides,
  };
}

function authoringApi() {
  return {
    list: vi.fn<CatalogueAuthoringService['list']>((kind) =>
      of(
        kind === 'manufacturers'
          ? [
              {
                id: 'maker-a',
                name: 'Test manufacturer',
                editorial_state: 'published',
                lock_version: 1,
              },
            ]
          : [
              {
                id: 'series-a',
                name: 'Test series',
                manufacturer_id: 'maker-a',
                editorial_state: 'published',
                lock_version: 1,
              },
            ],
      ),
    ),
    get: vi.fn((kind: string, itemId: string) => {
      void kind;
      void itemId;
      return of(record());
    }),
    create: vi.fn(() => of({ ...record(), editorial_state: 'draft' as const })),
    update: vi.fn(() => of(record())),
    action: vi.fn(() => of(record())),
    presentationGroups: vi.fn<CatalogueAuthoringService['presentationGroups']>(() => of([])),
    isConflict: vi.fn(() => false),
    errorMessage: vi.fn(() => 'Catalogue authoring failed'),
  };
}

function mediaApi() {
  return {
    getIllustrationReviewItem: vi.fn((itemId: string) => {
      void itemId;
      return of(review());
    }),
    getItemPublication: vi.fn((itemId: string) => {
      void itemId;
      return of(publication());
    }),
    getForReview: vi.fn((mediaId: string) => {
      void mediaId;
      return of(candidate());
    }),
    getSubmission: vi.fn(() => of(candidate())),
    getLatestQuickPublishIntent: vi.fn(
      () =>
        throwError(
          () =>
            new HttpErrorResponse({
              status: 404,
              error: { detail: { code: 'CATALOGUE_QUICK_PUBLISH_NOT_FOUND' } },
            }),
        ) as Observable<CatalogueQuickPublishIntent>,
    ),
    getQuickPublishIntent: vi.fn(),
    retryQuickPublishVerification: vi.fn(),
    createQuickPublishIntent: vi.fn(),
    createUploadIntent: vi.fn(),
    finalize: vi.fn(),
    approve: vi.fn(() => of(candidate())),
    recheckTechnicalReview: vi.fn(() => of(candidate())),
    selectCandidate: vi.fn(() => of(candidate())),
    decideIllustration: vi.fn(() => of(review().decision!)),
    publishItem: vi.fn(() =>
      of(
        publication({
          latest_event_number: 1,
          publication_state: 'active',
          public_projection_available: true,
          published_media_id: 'media-a',
        }),
      ),
    ),
    revokeItem: vi.fn(() => of(publication({ publication_state: 'revoked' }))),
    errorMessage: vi.fn((reason: unknown): string =>
      reason instanceof HttpErrorResponse &&
      reason.error?.detail?.code === 'CATALOGUE_ILLUSTRATION_ITEM_PUBLICATION_STALE'
        ? 'This model changed after you reviewed it. The current state has been reloaded; inspect it before publishing.'
        : 'Media action failed',
    ),
  };
}

function catalogueApi() {
  return {
    listBrands: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
    listScales: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
    getItem: vi.fn((itemId: string) => {
      void itemId;
      return of({
        id: 'item-a',
        name: 'Guided model',
        manufacturer: { id: 'maker-a', name: 'Test manufacturer' },
        series: null,
        primary_image: null,
      });
    }),
  };
}

function publicItemWithImage(mediaId = 'media-a') {
  return {
    id: 'item-a',
    name: 'Guided model',
    manufacturer: { id: 'maker-a', name: 'Test manufacturer' },
    series: null,
    primary_image: {
      media_id: mediaId,
      url: '/media/public.jpg',
      url_expires_at: '2026-10-28T00:00:00Z',
      media_type: 'image/jpeg',
      width: 1200,
      height: 800,
      view_type: null,
      content_kind: 'photograph' as const,
      prototype_granularity: null,
      alt_text: 'Guided model',
      attribution_required: false,
      public_attribution: null,
    },
  };
}
