import { signal, WritableSignal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  CatalogueItemReference,
  CatalogueExecution,
  CatalogueExecutionPage,
  CataloguePrimaryImage,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueReportContext } from '../core/catalogue-report';
import { AuthService } from '../core/auth.service';
import { ReleaseFeatures } from '../core/release-features';
import { CollectionService } from '../core/collection.service';
import { ExchangeService, PublicExchangeOfferPage } from '../core/exchange.service';
import { MessagingService } from '../core/messaging.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { saratovPackagingIds } from './catalogue-packaging-ids';
import { CatalogueDetailPage } from './catalogue-detail-page';

const record: CatalogueItemReference = {
  id: 'catalogue-a',
  manufacturer: { id: 'maker-a', name: 'Тантал', created_at: '', updated_at: '' },
  brand: { id: 'brand-a', name: 'Москвич' },
  series: null,
  scale: { id: 'scale-a', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: null,
  prototype_model: '426',
  colour_name: null,
  release_date: '1970-01-01',
  created_at: '',
  updated_at: '',
  aliases: ['Moskvich 426'],
  merged_into_id: null,
  merged_at: null,
  primary_image: null,
};

const detailImage: CataloguePrimaryImage = {
  media_id: 'media-detail',
  url: '/catalogue-detail.webp',
  url_expires_at: '2099-10-16T04:00:00Z',
  media_type: 'image/webp',
  width: 1536,
  height: 1024,
  view_type: 'front',
  content_kind: 'prototype_illustration',
  prototype_granularity: 'exact_modification',
  alt_text: 'Тантал Москвич-426',
  attribution_required: false,
  public_attribution: null,
};

describe('CatalogueDetailPage', () => {
  let fixture: ComponentFixture<CatalogueDetailPage>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let queryParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let getItem: ReturnType<typeof vi.fn>;
  let getExecutions: ReturnType<typeof vi.fn>;
  let isNotFound: ReturnType<typeof vi.fn>;
  let listCatalogueOffers: ReturnType<typeof vi.fn>;
  let originalOverflow: string;

  beforeEach(() => {
    originalOverflow = document.body.style.overflow;
  });

  async function configure(
    item: CatalogueItemReference = record,
    exchangeResult = of<PublicExchangeOfferPage>({ items: [], total: 0, next_cursor: null }),
    executionResult: Observable<CatalogueExecutionPage> = of(
      executionPage([], { catalogue_item_id: item.id }),
    ),
    initialQuery: Record<string, string | string[] | undefined> = {},
  ): Promise<void> {
    params = new BehaviorSubject(convertToParamMap({ catalogueItemId: item.id }));
    queryParams = new BehaviorSubject(convertToParamMap(initialQuery));
    getItem = vi.fn(() => of(item));
    getExecutions = vi.fn(() => executionResult);
    isNotFound = vi.fn(() => false);
    listCatalogueOffers = vi.fn(() => exchangeResult);
    await TestBed.configureTestingModule({
      imports: [CatalogueDetailPage],
      providers: [
        provideRouter([]),
        {
          provide: ReleaseFeatures,
          useValue: {
            personalCollectionsEnabled: true,
            exchangeEnabled: true,
            socialEnabled: true,
            legacyWorkspaceEnabled: true,
          },
        },
        {
          provide: AuthService,
          useValue: {
            user: signal({ id: 'viewer' }),
            ensureInitialized: () => of({ id: 'viewer' }),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: params,
            queryParamMap: queryParams,
            snapshot: {
              get paramMap() {
                return params.value;
              },
              get queryParamMap() {
                return queryParams.value;
              },
              set queryParamMap(value: ReturnType<typeof convertToParamMap>) {
                queryParams.next(value);
              },
            },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem,
            getExecutions,
            getProvenance: vi.fn(),
            isNotFound,
            errorMessage: () => 'Catalogue unavailable',
          },
        },
        {
          provide: CollectionService,
          useValue: {
            addCatalogueWishlist: vi.fn(() => of({ state: 'active', id: 'wish-a' })),
            dismissWishlist: vi.fn(() => of({ state: 'dismissed', id: 'wish-a' })),
            listCollections: vi.fn(() => of([])),
            createItem: vi.fn(),
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            listCatalogueOffers,
            publicErrorMessage: () => 'Exchange unavailable',
          },
        },
        {
          provide: MessagingService,
          useValue: { findConversationWith: () => of({ conversation: null }) },
        },
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () =>
              of({ status: 'active', handle: 'viewer', display_name: 'Viewer', updated_at: '' }),
          },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: { messagingExchangeEnabled: signal(true), load: () => of(true) },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueDetailPage);
    vi.spyOn(TestBed.inject(Router), 'navigate').mockImplementation((commands, extras) => {
      if (!commands.length && extras?.queryParams) {
        const merged: Record<string, string | string[]> = {};
        for (const key of queryParams.value.keys) merged[key] = queryParams.value.getAll(key);
        for (const [key, value] of Object.entries(extras.queryParams)) {
          if (value === null || value === undefined) delete merged[key];
          else merged[key] = value;
        }
        queryParams.next(convertToParamMap(merged));
      }
      return Promise.resolve(true);
    });
  }

  afterEach(() => {
    TestBed.resetTestingModule();
    document.body.style.overflow = originalOverflow;
  });

  async function render(): Promise<HTMLElement> {
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  function chooseExecution(id: string): void {
    const select = (fixture.nativeElement as HTMLElement).querySelector<HTMLSelectElement>(
      '#catalogue-execution',
    )!;
    select.value = id;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
  }

  function chooseColour(id: string): void {
    const radio = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>(
      `input[type=radio][value="${id}"]`,
    )!;
    radio.checked = true;
    radio.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
  }

  it('links to both chapters of a Saratov guide with packaging', async () => {
    const item = saratovRecord();
    item.id = saratovPackagingIds.a22;
    item.guide = {
      number: 'A22',
      civilian_execution_id: 'standard',
      description: 'Guide',
      generations: [],
    };
    await configure(item);
    const root = await render();
    const links = Array.from(root.querySelectorAll('.guide-links a'));
    expect(links.map((a) => a.textContent?.trim())).toEqual([
      'Model information',
      'Packaging variants',
    ]);
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      '/catalogue/items/' + item.id + '/guide',
      '/catalogue/items/' + item.id + '/guide#packaging',
    ]);
  });

  it('keeps only the guide link for an older offline catalogue without packaging', async () => {
    const item = saratovRecord();
    item.id = saratovPackagingIds.a22;
    item.guide = {
      number: 'A22',
      civilian_execution_id: 'standard',
      description: 'Guide',
      generations: [],
    };
    await configure(item);
    TestBed.inject(ActivatedRoute).snapshot.data = { offlineGuide: true };
    const root = await render();
    expect(root.querySelectorAll('.guide-links a')).toHaveLength(1);
    expect(root.querySelector('.guide-link')?.textContent?.trim()).toBe('Model information');
  });

  it('shows the dated example of a service vehicle without choosing its paint', async () => {
    const item = saratovRecord();
    const [standard, taxi] = executionFixtures();
    item.guide = {
      number: 'A25',
      civilian_execution_id: null,
      description: 'Guide',
      generations: [
        {
          key: 'early',
          period: '1981–1983',
          label: 'Early',
          clue: 'Bumper',
          text: 'Story',
          example_colour_id: taxi.colours[0].id,
        },
      ],
      options: [standard, taxi].map((row) => ({
        id: row.id,
        name: row.name,
        generations: ['early'],
        shades: [],
      })),
    };
    await configure(item, undefined, of(executionPage([standard, taxi])), { generation: 'early' });
    const root = await render();
    expect(root.querySelector('.detail-image-frame img')?.getAttribute('src')).toBe(
      '/white-taxi.webp',
    );
    expect(queryParams.value.get('execution')).toBeNull();
    expect(queryParams.value.get('colour')).toBeNull();
    chooseExecution(standard.id);
    expect(root.querySelector('.detail-image-frame img')?.getAttribute('src')).not.toBe(
      '/white-taxi.webp',
    );
  });

  it('keeps the civilian option without dated artwork and can reopen its whole palette', async () => {
    const item = saratovRecord();
    const [standard] = executionFixtures();
    item.guide = {
      number: 'A9',
      civilian_execution_id: standard.id,
      description: 'Guide',
      generations: [
        { key: 'post', period: '1986–1987', label: 'Post', clue: 'Screw', text: 'Story' },
      ],
      options: [
        { id: standard.id, name: null, generations: ['post'], shades: [] },
        { id: 'retired', name: null, generations: ['post'], shades: [] },
        { id: 'guide-rack', name: 'Roof rack', generations: [], shades: [] },
      ],
    };
    await configure(item, undefined, of(executionPage([standard])), { generation: 'post' });
    const root = await render();
    expect(root.querySelector('#catalogue-generation')).not.toBeNull();
    expect(root.textContent).not.toContain('Screw');
    const select = root.querySelector<HTMLSelectElement>('#catalogue-execution')!;
    expect(Array.from(select.options, (o) => o.value)).toEqual(['', standard.id]);
    chooseExecution(standard.id);
    expect(root.querySelector('.tone')).toBeNull();
    root.querySelector<HTMLButtonElement>('.all-shades')!.click();
    await render();
    expect(queryParams.value.get('generation')).toBeNull();
    expect(queryParams.value.get('execution')).toBe(standard.id);
    expect(root.querySelector('.tone')).not.toBeNull();
    expect(Array.from(select.options, (o) => o.value)).toEqual(['', standard.id, 'guide-rack']);
    chooseExecution('guide-rack');
    expect(root.textContent).not.toContain('generation of this version is still uncertain');
    expect(root.querySelector('.comparison')).toBeNull();
  });

  it('shows a reported shade without assigning the base illustration to it', async () => {
    const item = saratovRecord();
    const [standard] = executionFixtures();
    item.guide = {
      number: 'A9',
      civilian_execution_id: standard.id,
      description: 'Guide',
      generations: [
        { key: 'post', period: '1986–1987', label: 'Post', clue: 'Screw', text: 'Story' },
      ],
      options: [
        {
          id: standard.id,
          name: null,
          generations: ['post'],
          shades: [
            { key: 'light-blue', name: 'Light blue', hex: '#acddee', generations: ['post'] },
          ],
        },
      ],
    };
    await configure(item, undefined, of(executionPage([standard])), {
      generation: 'post',
      execution: standard.id,
      colour: 'guide-light-blue',
    });
    const root = await render();
    expect(root.querySelector('.colour-current')?.textContent).toContain('Light blue');
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(root.textContent).not.toContain('approximation');
    expect(root.querySelector('.comparison')).toBeNull();
    expect(root.querySelectorAll('app-catalogue-shade-picker')).toHaveLength(1);
    expect(root.querySelector('app-catalogue-execution-selector .tone')).not.toBeNull();
    expect(queryParams.value.get('colour')).toBe('guide-light-blue');
    expect(root.querySelector('.colour-current')?.textContent).toContain('Light blue');
  });

  it('opens the newly illustrated colour from a guide execution link saved before publication', async () => {
    const item = saratovRecord();
    const [standard] = executionFixtures();
    item.guide = {
      number: 'A9',
      civilian_execution_id: standard.id,
      description: 'Guide',
      generations: [
        { key: 'post', period: '1986–1987', label: 'Post', clue: 'Screw', text: 'Story' },
      ],
      options: [
        {
          id: standard.id,
          previous_id: 'guide-standard',
          name: null,
          generations: ['post'],
          shades: [{ key: 'red', name: 'Red', hex: '#b34040', generations: ['post'] }],
        },
      ],
    };
    standard.colours[0].generations = ['post'];
    await configure(item, undefined, of(executionPage([standard])), {
      generation: 'post',
      execution: 'guide-standard',
      colour: 'guide-red',
    });
    const root = await render();
    expect(queryParams.value.get('execution')).toBe(standard.id);
    expect(queryParams.value.get('colour')).toBe('red');
    expect(root.querySelector('.detail-image-frame img')?.getAttribute('src')).toBe(
      '/standard-red.webp',
    );
  });

  it('reports the live public selection without copying arbitrary query parameters or stale models', async () => {
    const item = saratovRecord();
    item.name = 'A & B #12 + 4%';
    item.manufacturer = { ...item.manufacturer, display_name: 'Maker & Co.' };
    await configure(item, undefined, of(executionPage(executionFixtures())), {
      execution: 'taxi',
      colour: 'white-taxi',
    });
    await render();
    const context = TestBed.inject(CatalogueReportContext);
    const path = '/catalogue/items/' + item.id;
    const route = path + '?return=private&execution=forged&colour=unknown#sensitive';
    const draft = () => new URL(context.draft(route, 'ru').href);
    expect(draft().searchParams.get('subject')).toBe(
      'Catalogue error — A & B #12 + 4%, Saratov line',
    );
    expect(draft().searchParams.get('body')).toContain('execution=taxi&colour=white-taxi');
    chooseExecution('standard');
    chooseColour('red');
    const message = draft().searchParams.get('body')!;
    expect(message).toContain('Standard · Red');
    expect(message).toContain(
      'https://omaverstas.com/ru' + path + '?execution=standard&colour=red',
    );
    expect(message).not.toMatch(/sensitive|private|forged|unknown|taxi/u);
    expect(getItem).toHaveBeenCalledTimes(1);
    expect(context.draft('/catalogue/items/different', 'en').model).toBe('');
    fixture.destroy();
    expect(context.draft(route, 'en').model).toBe('');
  });

  it('only offers attested executions and colours for the selected generation', async () => {
    const item = saratovRecord();
    item.guide = {
      number: 'A1',
      civilian_execution_id: 'standard',
      description: 'Guide',
      generations: ['early', 'late', 'reissue'].map((key) => ({
        key,
        factory: key === 'late' ? 'Radon, Marks' : null,
        production_note: key === 'reissue' ? 'Check the Agat or Incotex box' : null,
        period: '1980',
        label: key,
        clue: key,
        text: key,
      })),
    };
    const [standard, taxi] = executionFixtures();
    standard.colours[0].generations = ['early'];
    taxi.colours[0].generations = ['late'];
    await configure(item, undefined, of(executionPage([taxi, standard])), {
      generation: 'early',
      execution: 'taxi',
      colour: 'white-taxi',
      return: 'kept',
    });
    const root = await render();
    const generation = root.querySelector<HTMLSelectElement>('#catalogue-generation')!;
    const select = root.querySelector<HTMLSelectElement>('#catalogue-execution')!;
    expect(root.querySelector('.guide-link')?.getAttribute('href')).toContain(
      '/catalogue/items/catalogue-a/guide',
    );
    expect(generation.value).toBe('early');
    expect(queryParams.value.get('execution')).toBeNull();
    expect(queryParams.value.get('colour')).toBeNull();
    expect(Array.from(select.options, (o) => o.value)).toEqual(['', 'standard']);
    chooseExecution('standard');
    expect(queryParams.value.get('colour')).toBe('red');
    expect(root.querySelectorAll('.tone')).toHaveLength(1);
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/standard-red.webp',
    );
    generation.value = 'late';
    generation.dispatchEvent(new Event('change'));
    await render();
    expect(queryParams.value.get('generation')).toBe('late');
    expect(root.querySelector('[data-catalogue-fact=factory] td')?.textContent).toContain(
      'Radon, Marks',
    );
    expect(queryParams.value.get('execution')).toBeNull();
    expect(queryParams.value.get('colour')).toBeNull();
    expect(Array.from(select.options, (o) => o.value)).toEqual(['', 'taxi']);
    queryParams.next(convertToParamMap({ generation: 'reissue' }));
    await render();
    expect(root.querySelector('#catalogue-execution')).toBeNull();
    expect(root.querySelector('[data-catalogue-fact=factory]')).toBeNull();
    expect(root.querySelector('[data-catalogue-fact=production-note]')).toBeNull();
    expect(root.querySelector('.unconfirmed')).not.toBeNull();
    queryParams.next(convertToParamMap({ execution: 'standard', colour: 'beige', return: 'kept' }));
    await render();
    expect(generation.value).toBe('');
    expect(root.querySelector('[data-catalogue-fact=production-note]')).toBeNull();
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(root.textContent).not.toContain('still uncertain');
    root.querySelector<HTMLButtonElement>('.clear-choice')!.click();
    await render();
    expect(queryParams.value.keys).toEqual(['return']);
    expect(getExecutions).toHaveBeenCalledTimes(1);
  });

  it.each(['ru', 'en'] as const)(
    'restores a direct %s execution/colour link and changes only its query without reloading the Item',
    async (locale) => {
      await configure(saratovRecord(), undefined, of(executionPage(executionFixtures(locale))), {
        execution: 'taxi',
        colour: 'white-taxi',
        return: 'kept',
      });
      const root = await render();
      expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('taxi');
      expect(root.querySelector<HTMLInputElement>('input[value=white-taxi]')?.checked).toBe(true);
      expect(root.querySelector('.colour-current')?.textContent).toContain(
        locale === 'ru' ? 'Белый' : 'White',
      );
      expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
        '/white-taxi.webp',
      );
      chooseExecution('standard');
      chooseColour('red');
      expect(queryParams.value.get('execution')).toBe('standard');
      expect(queryParams.value.get('colour')).toBe('red');
      expect(queryParams.value.get('return')).toBe('kept');
      queryParams.next(convertToParamMap({ execution: 'standard', colour: 'beige' }));
      await render();
      expect(root.querySelector<HTMLInputElement>('input[value=beige]')?.checked).toBe(true);
      expect(root.querySelector('.detail-image-frame > img')).toBeNull();
      expect(getItem).toHaveBeenCalledTimes(1);
      expect(getExecutions).toHaveBeenCalledTimes(1);
      expect(TestBed.inject(Router).navigate).toHaveBeenCalledWith(
        [],
        expect.objectContaining({ queryParamsHandling: 'merge', preserveFragment: true }),
      );
    },
  );

  it.each([
    { execution: 'another-item', colour: 'red' },
    { colour: 'red' },
    { execution: ['standard', 'taxi'], colour: 'red' },
  ])(
    'clears foreign, orphan or ambiguous direct-link IDs without choosing an invented combination: %j',
    async (query) => {
      await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), query);
      const root = await render();
      expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('');
      expect(root.querySelector('[role=radiogroup]')).toBeNull();
      expect(queryParams.value.has('execution')).toBe(false);
      expect(queryParams.value.has('colour')).toBe(false);
      expect(root.textContent).not.toContain('Example image');
      expect(root.querySelector('.image-info')).toBeNull();
      expect(root.querySelector('.catalogue-return')).not.toBeNull();
    },
  );

  it('rejects a colour belonging to another execution and keeps the valid execution uncoloured', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), {
      execution: 'standard',
      colour: 'white-taxi',
    });
    const root = await render();
    expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('standard');
    expect(root.querySelector('input:checked')).toBeNull();
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(queryParams.value.get('execution')).toBe('standard');
    expect(queryParams.value.has('colour')).toBe(false);
  });

  it('automatically selects sole documented execution/colour with visible names and still permits an explicit base example', async () => {
    const taxi = executionFixtures()[1];
    await configure(saratovRecord(), undefined, of(executionPage([taxi])));
    const root = await render();
    expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('taxi');
    expect(root.querySelector('.colour-current')?.textContent).toContain('White');
    expect(root.querySelector<HTMLInputElement>('input[value=white-taxi]')?.checked).toBe(true);
    expect(queryParams.value.get('execution')).toBe('taxi');
    expect(queryParams.value.get('colour')).toBe('white-taxi');
    root.querySelector<HTMLButtonElement>('.clear-choice')!.click();
    await render();
    expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('');
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      detailImage.url,
    );
    expect(root.textContent).not.toContain('Example image');
    expect(root.querySelector('.image-info')).toBeNull();
    expect(root.querySelector('.catalogue-return')).not.toBeNull();
  });

  it('refreshes an expired exact colour grant before display without losing its URL selection', async () => {
    const original = executionFixtures();
    original[0].colours[0].image!.url_expires_at = '2000-01-01T00:00:00Z';
    await configure(saratovRecord(), undefined, of(executionPage(original)));
    const root = await render();
    const refreshed = executionFixtures();
    refreshed[0].colours[0].image!.url = '/fresh-red.webp';
    getExecutions.mockReturnValueOnce(of(executionPage(refreshed)));
    chooseExecution('standard');
    chooseColour('red');
    expect(getExecutions).toHaveBeenCalledTimes(2);
    expect(getItem).toHaveBeenCalledTimes(1);
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/fresh-red.webp',
    );
    expect(queryParams.value.get('execution')).toBe('standard');
    expect(queryParams.value.get('colour')).toBe('red');
  });

  it('refreshes an expired base grant on zoom while preserving browsing metadata', async () => {
    await configure({
      ...record,
      primary_image: { ...detailImage, url_expires_at: '2000-01-01T00:00:00Z' },
    });
    const root = await render();
    getItem.mockReturnValueOnce(
      of({ ...record, primary_image: { ...detailImage, url: '/fresh-base.webp' } }),
    );
    root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
    await render();
    expect(getItem).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.photo-viewer img')?.getAttribute('src')).toBe('/fresh-base.webp');
    expect(getExecutions).not.toHaveBeenCalled();
  });

  it('bounds unexpected image-error refresh to one exact retry, disables zoom and permits manual retry', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), {
      execution: 'standard',
      colour: 'red',
    });
    const root = await render();
    const refreshed = executionFixtures();
    refreshed[0].colours[0].image!.url = '/retry-red.webp';
    getExecutions.mockReturnValueOnce(of(executionPage(refreshed)));
    root.querySelector('.detail-image-frame > img')!.dispatchEvent(new Event('error'));
    await render();
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/retry-red.webp',
    );
    root.querySelector('.detail-image-frame > img')!.dispatchEvent(new Event('error'));
    await render();
    expect(getExecutions).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    expect(root.querySelector('app-catalogue-media-placeholder')?.textContent).toContain(
      "We couldn't load this image.",
    );
    expect(queryParams.value.get('colour')).toBe('red');
    const manual = executionFixtures();
    manual[0].colours[0].image!.url = '/manual-red.webp';
    getExecutions.mockReturnValueOnce(of(executionPage(manual)));
    root.querySelector<HTMLButtonElement>('.image-retry button')!.click();
    await render();
    expect(getExecutions).toHaveBeenCalledTimes(3);
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/manual-red.webp',
    );
  });

  it('cancels a pending exact-image refresh on colour change and ignores its stale response', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), {
      execution: 'standard',
      colour: 'red',
    });
    const root = await render();
    const pending = new Subject<CatalogueExecutionPage>();
    getExecutions.mockReturnValueOnce(pending);
    root.querySelector('.detail-image-frame > img')!.dispatchEvent(new Event('error'));
    await render();
    expect(pending.observed).toBe(true);
    chooseColour('beige');
    expect(pending.observed).toBe(false);
    pending.next(executionPage(executionFixtures()));
    await render();
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(queryParams.value.get('colour')).toBe('beige');
    expect(root.querySelector('.image-retry')).toBeNull();
  });

  it('cancels an image refresh on Item navigation and cannot apply old media to the new card', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), {
      execution: 'standard',
      colour: 'red',
    });
    const root = await render();
    const pending = new Subject<CatalogueExecutionPage>();
    getExecutions.mockReturnValueOnce(pending);
    root.querySelector('.detail-image-frame > img')!.dispatchEvent(new Event('error'));
    await render();
    getItem.mockReturnValueOnce(
      of({
        ...record,
        id: 'catalogue-b',
        primary_image: { ...detailImage, url: '/new-base.webp' },
      }),
    );
    params.next(convertToParamMap({ catalogueItemId: 'catalogue-b' }));
    await render();
    expect(pending.observed).toBe(false);
    pending.next(executionPage(executionFixtures()));
    await render();
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/new-base.webp',
    );
    expect(root.querySelector('.image-retry')).toBeNull();
  });

  it('does not replace a withdrawn selected-image binding with the base cover during refresh', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())), {
      execution: 'standard',
      colour: 'red',
    });
    const root = await render();
    const changed = executionFixtures();
    changed[0].colours[0].image = null;
    getExecutions.mockReturnValueOnce(of(executionPage(changed)));
    root.querySelector('.detail-image-frame > img')!.dispatchEvent(new Event('error'));
    await render();
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    expect(root.querySelector('.image-retry')).not.toBeNull();
    expect(queryParams.value.get('execution')).toBe('standard');
    expect(queryParams.value.get('colour')).toBe('red');
  });

  it('keeps a requested exact deep link on a placeholder while execution evidence is loading', async () => {
    const pending = new Subject<CatalogueExecutionPage>();
    await configure(saratovRecord(), undefined, pending, {
      execution: 'taxi',
      colour: 'white-taxi',
    });
    const root = await render();
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    pending.next(executionPage(executionFixtures()));
    pending.complete();
    await render();
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/white-taxi.webp',
    );
  });

  it('does not silently repair a foreign colour into the sole available colour', async () => {
    await configure(saratovRecord(), undefined, of(executionPage([executionFixtures()[1]])), {
      execution: 'taxi',
      colour: 'red',
    });
    const root = await render();
    expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')?.value).toBe('taxi');
    expect(root.querySelector('input:checked')).toBeNull();
    expect(queryParams.value.has('colour')).toBe(false);
    expect(root.querySelector('.detail-image-frame > img')).toBeNull();
  });

  it('refreshes an exact selected grant that expires later before opening zoom', async () => {
    const original = executionFixtures();
    await configure(saratovRecord(), undefined, of(executionPage(original)), {
      execution: 'standard',
      colour: 'red',
    });
    const root = await render();
    original[0].colours[0].image!.url_expires_at = '2000-01-01T00:00:00Z';
    const fresh = executionFixtures();
    fresh[0].colours[0].image!.url = '/fresh-zoom-red.webp';
    getExecutions.mockReturnValueOnce(of(executionPage(fresh)));
    root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
    await render();
    expect(root.querySelector('.photo-viewer img')?.getAttribute('src')).toBe(
      '/fresh-zoom-red.webp',
    );
    expect(queryParams.value.get('execution')).toBe('standard');
    expect(queryParams.value.get('colour')).toBe('red');
  });

  it.each(['ru', 'en'] as const)(
    'shows only evidenced selected %s model numbers, trade articles, periods and facts',
    async (locale) => {
      const execution = executionFixtures(locale)[0];
      execution.model_numbers = [{ code: 'А1', scope: 'model_family' }];
      execution.trade_articles = [
        {
          code: 'С-СО-51Д',
          scope: 'execution',
          period: { start: '1970-01-01', end: '1975-12-31', precision: 'year', display_text: null },
        },
      ];
      execution.periods = [
        { start: '1971-01-01', end: '1974-12-31', precision: 'year', display_text: null },
      ];
      execution.livery = locale === 'ru' ? 'Такси' : 'Taxi';
      execution.modification = locale === 'ru' ? 'Седан' : 'Saloon';
      execution.equipment = locale === 'ru' ? 'Фонарь такси' : 'Taxi sign';
      await configure(saratovRecord(), undefined, of(executionPage([execution])), {
        execution: 'standard',
        colour: 'red',
      });
      const root = await render();
      expect(root.querySelector('[data-catalogue-fact=model-number] th')?.textContent).toContain(
        'Model number (family)',
      );
      expect(root.querySelector('[data-catalogue-fact=model-number] td')?.textContent).toContain(
        'А1',
      );
      expect(root.querySelector('[data-catalogue-fact=trade-article] td')?.textContent).toContain(
        'С-СО-51Д',
      );
      expect(root.querySelector('.fact-period')?.textContent).toBe('1970–1975');
      expect(root.querySelector('[data-catalogue-fact=execution-period] td')?.textContent).toBe(
        '1971–1974',
      );
      expect(root.querySelector('[data-catalogue-fact=livery] td')?.textContent).toBe(
        execution.livery,
      );
      expect(root.querySelector('[data-catalogue-fact=modification] td')?.textContent).toBe(
        execution.modification,
      );
      expect(root.querySelector('[data-catalogue-fact=equipment] td')?.textContent).toBe(
        execution.equipment,
      );
      expect(root.querySelector('.record-maker')?.getAttribute('href')).toBe(
        '/catalogue/sections/saratov-lineage',
      );
      expect(root.querySelector('[data-catalogue-fact=manufacturer] a')?.getAttribute('href')).toBe(
        '/catalogue/sections/saratov-lineage',
      );
      expect(root.querySelector('.detail-section-header.has-record h2')?.textContent).toBe(
        'Saratov line',
      );
      expect(root.textContent).not.toContain('stamped');
    },
  );

  it('does not request executions or change the ordinary card for a similarly named non-Saratov maker', async () => {
    await configure({
      ...record,
      primary_image: detailImage,
      manufacturer: { ...record.manufacturer, name: 'Saratov line workshop' },
    });
    const root = await render();
    expect(getExecutions).not.toHaveBeenCalled();
    expect(root.querySelector('app-catalogue-execution-selector')).toBeNull();
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
    expect(root.querySelector('.model-edit')).toBeNull();
    expect(root.querySelector('.detail-section-header.has-record h2')?.textContent).toBe(
      'Saratov line workshop',
    );
  });

  it('keeps waiting-for-colour, exact missing image and the real selected image as distinct states', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())));
    const root = await render();
    chooseExecution('standard');
    expect(root.querySelector('.placeholder-copy')?.textContent).toBe('Choose a model colour');
    expect(root.querySelector('.colour-dot')).toBeNull();
    expect(root.querySelector('.colour-current')?.textContent).not.toContain(
      'Choose a colour to see its image.',
    );
    expect(root.querySelector('.execution-select select')?.getAttribute('id')).toBe(
      'catalogue-execution',
    );
    expect(root.querySelector('.execution-select svg')?.getAttribute('aria-hidden')).toBe('true');
    chooseColour('beige');
    expect(root.querySelector('.placeholder-copy')?.textContent).toBe('No Catalogue image yet');
    expect(root.querySelector('.colour-current')?.textContent).toContain('Beige');
    expect(root.querySelector('.colour-dot')?.getAttribute('aria-hidden')).toBe('true');
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    chooseColour('red');
    expect(root.querySelector('.placeholder-copy')).toBeNull();
    expect(root.querySelector('.detail-image-frame > img')?.getAttribute('src')).toBe(
      '/standard-red.webp',
    );
    expect(root.querySelector('.colour-current')?.textContent).toContain('Red');
    expect(queryParams.value.get('execution')).toBe('standard');
    expect(queryParams.value.get('colour')).toBe('red');
  });

  it.each(['ordinary', 'Saratov'] as const)(
    'keeps one keyboard-accessible pencil by the title for administrators of %s cards',
    async (scope) => {
      const current = scope === 'Saratov' ? saratovRecord() : record;
      await configure(current, undefined, of(executionPage(executionFixtures())));
      const user = TestBed.inject(AuthService).user as WritableSignal<{
        id: string;
        is_owner_admin?: boolean;
        is_site_admin?: boolean;
      }>;
      user.set({ id: 'viewer', is_owner_admin: true });
      const root = await render();
      expect(root.querySelector('.detail-section-header.has-record h2')).not.toBeNull();
      expect(root.querySelector('.detail-heading h1')?.textContent).toBe(current.name);
      const editor = root.querySelector<HTMLAnchorElement>('.detail-title .model-edit')!;
      expect(editor.nextElementSibling).toBe(root.querySelector('h1'));
      expect(editor.getAttribute('href')).toContain('/catalogue/manage/items/catalogue-a');
      expect(editor.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true');
      expect(editor.title).toBe('Edit model');
      expect(editor.getAttribute('aria-label')).toBe('Edit model');
      expect(editor.textContent?.trim()).toBe('');
      expect(editor.tabIndex).toBe(0);
      editor.focus();
      expect(document.activeElement).toBe(editor);
      user.set({ id: 'viewer', is_site_admin: true });
      await render();
      expect(root.querySelectorAll('.detail-title .model-edit')).toHaveLength(1);
      user.set({ id: 'viewer', is_owner_admin: false });
      await render();
      expect(root.querySelector('.model-edit')).toBeNull();
    },
  );

  it.each(['saratov-lineage', 'saratov-historical-lineage-v1'])(
    'places the choices below the name only for canonical %s without preselecting a colour',
    async (key) => {
      await configure(
        {
          ...record,
          primary_image: detailImage,
          catalogue_section: { key, display_name: 'Saratov line' },
        },
        undefined,
        of(executionPage(executionFixtures())),
      );
      const root = await render();
      expect(getExecutions).toHaveBeenCalledExactlyOnceWith(record.id);
      expect(
        root.querySelector('.detail-heading .detail-title + app-catalogue-execution-selector'),
      ).not.toBeNull();
      const select = root.querySelector<HTMLSelectElement>('#catalogue-execution')!;
      expect(root.querySelector('label[for=catalogue-execution]')?.textContent?.trim()).toBe(
        'Execution',
      );
      expect(select.value).toBe('');
      expect([...select.options].map((option) => option.textContent?.trim())).toEqual([
        'Choose an execution',
        'Standard',
        'Taxi',
      ]);
      expect(root.querySelector('[role=radiogroup]')).toBeNull();
      expect(root.querySelector('.clear-choice')).toBeNull();
      expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
    },
  );

  it.each(['ru', 'en'] as const)(
    'shows localized %s execution/colour names and uses only the exact selected image and credit',
    async (locale) => {
      const choices = executionFixtures(locale);
      choices[0].colours[0].image!.zoom_url = '/standard-red-zoom.webp';
      await configure(saratovRecord(), undefined, of(executionPage(choices)));
      Object.assign(TestBed.inject(ReleaseFeatures), {
        personalCollectionsEnabled: false,
        exchangeEnabled: false,
      });
      const root = await render();
      chooseExecution('standard');
      expect(root.querySelector('.detail-image img')?.getAttribute('src')).not.toBe(
        detailImage.url,
      );
      expect(root.querySelector('.detail-image-zoom')).toBeNull();
      expect(root.textContent).not.toContain('Choose a colour to see its image.');
      const radios = [
        ...root.querySelectorAll<HTMLInputElement>('[role=radiogroup] input[type=radio]'),
      ];
      expect(radios.map((radio) => radio.getAttribute('aria-label'))).toEqual(
        choices[0].colours.map((colour) => colour.name),
      );
      expect(radios.every((radio) => radio.name === 'catalogue-colour' && !radio.checked)).toBe(
        true,
      );
      expect(root.querySelector('[role=radiogroup]')?.getAttribute('aria-labelledby')).toBe(
        'catalogue-colour-label',
      );
      chooseColour('red');
      const image = root.querySelector<HTMLImageElement>('.detail-image-frame img')!;
      expect(image.getAttribute('src')).toBe('/standard-red.webp');
      expect(image.getAttribute('alt')).toBe(
        `${record.name} · ${choices[0].name} · ${choices[0].colours[0].name}`,
      );
      expect(root.querySelector<HTMLInputElement>('input[value=red]')?.checked).toBe(true);
      expect(root.querySelector('.colour-current')?.textContent).toContain(
        choices[0].colours[0].name,
      );
      expect(root.querySelector('.catalogue-image-credit')?.textContent).toBe(
        'Permitted red credit',
      );
      root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
      await render();
      expect(root.querySelector('.photo-viewer img')?.getAttribute('src')).toBe(
        '/standard-red-zoom.webp',
      );
      expect(root.querySelector('.photo-viewer img')?.getAttribute('alt')).toBe(
        image.getAttribute('alt'),
      );
      expect(root.querySelector('.photo-viewer figcaption')?.textContent).toContain(
        'Permitted red credit',
      );
      (
        fixture.componentInstance as unknown as { selectExecution(id: string): void }
      ).selectExecution('taxi');
      fixture.detectChanges();
      expect(root.querySelector('.photo-viewer')).toBeNull();
      expect(root.querySelector('.catalogue-image-credit')).toBeNull();
      expect(root.querySelector('.detail-actions app-catalogue-collect-actions')).toBeNull();
      expect(TestBed.inject(CollectionService).createItem).not.toHaveBeenCalled();
    },
  );

  it('resets incompatible colours, keeps missing images as placeholders and restores the base cover only on clear', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())));
    const root = await render();
    chooseExecution('standard');
    chooseColour('red');
    chooseExecution('taxi');
    expect(root.querySelector('input[value=red]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('input[value=white-taxi]')?.checked).toBe(true);
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).not.toBe(
      '/standard-red.webp',
    );
    chooseColour('white-taxi');
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe('/white-taxi.webp');
    chooseExecution('standard');
    chooseColour('beige');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).not.toBe(detailImage.url);
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).not.toBe(
      '/standard-red.webp',
    );
    root.querySelector<HTMLButtonElement>('.clear-choice')!.click();
    fixture.detectChanges();
    expect(root.querySelector<HTMLSelectElement>('#catalogue-execution')!.value).toBe('');
    expect(document.activeElement).toBe(root.querySelector('#catalogue-execution'));
    expect(root.querySelector('[role=radiogroup]')).toBeNull();
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
  });

  it.each(['ru', 'en'] as const)(
    'shows an evidenced %s execution without asking for an unavailable colour',
    async (locale) => {
      const execution = {
        ...executionFixtures(locale)[0],
        equipment: locale === 'ru' ? 'Подсветка фар' : 'Illuminated headlights',
        colours: [],
      };
      await configure(saratovRecord(), undefined, of(executionPage([execution])));
      const root = await render();
      chooseExecution(execution.id);
      expect(root.querySelector('#catalogue-execution')?.textContent).toContain(execution.name);
      expect(root.querySelector('.execution-details')).toBeNull();
      expect(root.querySelector('.colour-empty')?.textContent).toContain(
        'Colours for this execution have not been added yet.',
      );
      expect(root.querySelector('[role=radiogroup]')).toBeNull();
      expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
      expect(root.querySelector('.detail-image-frame > img')).toBeNull();
      expect(root.querySelector('.detail-image-zoom')).toBeNull();
      expect(root.querySelector('.detail-image-caption')).toBeNull();
      expect(root.textContent).not.toContain('Choose a colour to see its image.');
      root.querySelector<HTMLButtonElement>('.clear-choice')!.click();
      fixture.detectChanges();
      expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
    },
  );

  it('keeps the existing Favourites link on the base Item after selecting a colour', async () => {
    await configure(saratovRecord(), undefined, of(executionPage(executionFixtures())));
    Object.assign(TestBed.inject(ReleaseFeatures), {
      personalCollectionsEnabled: false,
      exchangeEnabled: false,
    });
    const root = await render();
    chooseExecution('taxi');
    chooseColour('white-taxi');
    root.querySelector<HTMLButtonElement>('.wishlist-action')!.click();
    await render();
    expect(TestBed.inject(CollectionService).addCatalogueWishlist).toHaveBeenCalledExactlyOnceWith(
      record.id,
    );
    expect(root.querySelectorAll('.wishlist-action')).toHaveLength(1);
    expect(root.querySelector('.detail-actions app-catalogue-collect-actions')).toBeNull();
    expect(TestBed.inject(CollectionService).createItem).not.toHaveBeenCalled();
  });

  it('waits for all execution pages before showing choices and never invents cross-execution colours', async () => {
    const nextPage = new Subject<CatalogueExecutionPage>();
    const [standard, taxi] = executionFixtures();
    await configure(saratovRecord());
    getExecutions
      .mockReturnValueOnce(of(executionPage([standard], { has_more: true })))
      .mockReturnValueOnce(nextPage);
    const root = await render();
    expect(getExecutions).toHaveBeenNthCalledWith(2, record.id, 2);
    expect(root.textContent).toContain('Loading executions');
    expect(root.querySelector('#catalogue-execution')).toBeNull();
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
    nextPage.next(executionPage([taxi], { page: 2 }));
    nextPage.complete();
    await render();
    expect(root.querySelectorAll('#catalogue-execution option')).toHaveLength(3);
    chooseExecution('taxi');
    expect(
      [...root.querySelectorAll<HTMLInputElement>('input[type=radio]')].map((radio) => radio.value),
    ).toEqual(['white-taxi']);
  });

  it('does not expose a partial page on failure and retries without losing the model card', async () => {
    const [standard] = executionFixtures();
    await configure(saratovRecord());
    getExecutions
      .mockReturnValueOnce(of(executionPage([standard], { has_more: true })))
      .mockReturnValueOnce(throwError(() => new Error('private read detail')));
    const root = await render();
    expect(root.querySelector('#catalogue-execution')).toBeNull();
    expect(root.textContent).toContain("We couldn't load the available executions.");
    expect(root.textContent).not.toContain('private read detail');
    expect(root.querySelector('h1')?.textContent).toBe(record.name);
    getExecutions.mockReturnValueOnce(of(executionPage(executionFixtures())));
    root.querySelector<HTMLButtonElement>('app-catalogue-execution-selector button')!.click();
    await render();
    expect(root.querySelectorAll('#catalogue-execution option')).toHaveLength(3);
    expect(root.textContent).not.toContain("We couldn't load");
  });

  it('stops a repeated or foreign page rather than silently dropping options or reading forever', async () => {
    await configure(saratovRecord());
    getExecutions.mockReturnValue(of(executionPage(executionFixtures(), { has_more: true })));
    const root = await render();
    expect(getExecutions).toHaveBeenCalledTimes(2);
    expect(root.querySelector('#catalogue-execution')).toBeNull();
    expect(root.textContent).toContain("We couldn't load");
    const foreign = executionFixtures();
    foreign[0].colours[0].execution_id = 'foreign-execution';
    getExecutions.mockReturnValueOnce(of(executionPage(foreign)));
    root.querySelector<HTMLButtonElement>('app-catalogue-execution-selector button')!.click();
    await render();
    expect(root.querySelector('#catalogue-execution')).toBeNull();
    expect(root.textContent).toContain("We couldn't load");
  });

  it('ignores a cancelled execution response and clears the choice when navigating to another Item', async () => {
    const pending = new Subject<CatalogueExecutionPage>();
    await configure(saratovRecord(), undefined, pending);
    const root = await render();
    expect(pending.observed).toBe(true);
    getItem.mockReturnValueOnce(
      of({
        ...record,
        id: 'catalogue-b',
        primary_image: { ...detailImage, url: '/another-base.webp' },
      }),
    );
    params.next(convertToParamMap({ catalogueItemId: 'catalogue-b' }));
    await render();
    expect(pending.observed).toBe(false);
    pending.next(executionPage(executionFixtures()));
    await render();
    expect(root.querySelector('app-catalogue-execution-selector')).toBeNull();
    expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe('/another-base.webp');
  });

  it.each(['empty', 'not-found'] as const)(
    'keeps a clean card when executions are %s',
    async (state) => {
      await configure(
        saratovRecord(),
        undefined,
        state === 'empty'
          ? of(executionPage([]))
          : throwError(() => new Error('optional endpoint not found')),
      );
      isNotFound.mockReturnValue(true);
      const root = await render();
      expect(root.querySelector('#catalogue-execution')).toBeNull();
      expect(root.querySelector('app-catalogue-execution-selector')?.textContent?.trim()).toBe('');
      expect(root.querySelector('.detail-image img')?.getAttribute('src')).toBe(detailImage.url);
    },
  );

  it('cancels the optional execution read when the page is destroyed', async () => {
    const pending = new Subject<CatalogueExecutionPage>();
    await configure(saratovRecord(), undefined, pending);
    await render();
    expect(pending.observed).toBe(true);
    fixture.destroy();
    expect(pending.observed).toBe(false);
  });

  it.each(['guest', 'user', 'owner'])(
    'keeps personal collection and exchange closed for current-web %s despite legacy query/capability',
    async (role) => {
      await configure({ ...record, owned: true });
      Object.assign(TestBed.inject(ReleaseFeatures), {
        personalCollectionsEnabled: false,
        exchangeEnabled: false,
        socialEnabled: false,
        legacyWorkspaceEnabled: false,
      });
      const user = TestBed.inject(AuthService).user as WritableSignal<unknown>;
      user.set(role === 'guest' ? null : { id: 'viewer', is_owner_admin: role === 'owner' });
      Object.assign(TestBed.inject(ActivatedRoute).snapshot, {
        queryParamMap: convertToParamMap({ addToCollection: 'legacy-collection' }),
      });
      const ownProfile = vi.spyOn(TestBed.inject(PublicProfileService), 'getOwn');
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelectorAll('.detail-title .model-edit')).toHaveLength(
        role === 'owner' ? 1 : 0,
      );
      expect(root.querySelector('.detail-actions app-catalogue-collect-actions')).toBeNull();
      expect(root.querySelector('app-catalogue-collect-actions button.primary')).toBeNull();
      expect(root.querySelector('.exchange-section')).toBeNull();
      expect(root.querySelector('.detail-image .wishlist-action')).not.toBeNull();
      expect(
        root.querySelector('a[href^="/collections"], a[href^="/items"], a[href^="/u/"]'),
      ).toBeNull();
      expect(ownProfile).not.toHaveBeenCalled();
      expect(listCatalogueOffers).not.toHaveBeenCalled();
      expect(TestBed.inject(CollectionService).listCollections).not.toHaveBeenCalled();
      expect(TestBed.inject(CollectionService).createItem).not.toHaveBeenCalled();
      const actions = fixture.componentInstance as unknown as {
        retryOffers(): void;
        loadMoreOffers(): void;
      };
      actions.retryOffers();
      actions.loadMoreOffers();
      expect(listCatalogueOffers).not.toHaveBeenCalled();
    },
  );

  it('renders public model facts without technical provenance or a contribution entry point', async () => {
    await configure({ ...record, brand: { id: 'brand-a', name: 'Москвич' } });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent).toContain('Москвич-426');
    expect(root.textContent).toContain('1:43');
    expect(root.textContent).toContain('Scale-model maker / publisher');
    expect(root.textContent).toContain('Prototype marque');
    expect(root.textContent).toContain('No Catalogue image yet');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.querySelector('.provenance')).toBeNull();
    expect(root.textContent).not.toContain('Sources and provenance');
    expect(root.textContent).not.toContain('Original name');
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    expect(root.querySelector('a[href*="catalogue/contributions"]')).toBeNull();
    expect(root.textContent).not.toContain('Suggest a correction');
    expect(root.textContent).toContain('No collectors have marked this model for exchange yet.');
    expect(listCatalogueOffers).toHaveBeenCalledWith('catalogue-a', undefined);
  });

  it('renders the available model facts as an accessible two-column table', async () => {
    await configure({ ...record, prototype_production_years: '1967–1976' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const table = root.querySelector<HTMLTableElement>('.facts table')!;
    expect(table).not.toBeNull();
    expect(table.getAttribute('aria-labelledby')).toBe('catalogue-facts-title');
    expect(root.querySelector('#catalogue-facts-title')?.textContent?.trim()).toBe(
      'Model information',
    );
    expect(
      [...table.querySelectorAll('thead th[scope="col"]')].map((cell) => cell.textContent?.trim()),
    ).toEqual(['Specification', 'Details']);
    const rows = [...table.querySelectorAll('tbody tr')];
    expect(rows.length).toBeGreaterThan(1);
    for (const row of rows) {
      expect(row.querySelector('th[scope="row"]')?.textContent?.trim()).toBeTruthy();
      expect(row.querySelector('td')?.textContent?.trim()).toBeTruthy();
    }
    expect(table.textContent).toContain('Тантал');
    expect(table.textContent).toContain('Москвич');
    expect(table.textContent).toContain('1:43');
    expect(table.textContent).toContain('A1');
    expect(table.textContent).toContain('1967–1976');
    expect(table.textContent).toContain('Moskvich 426');
    expect(root.querySelector('h1')?.textContent).toBe(record.name);
    expect(root.querySelector('.detail-section-header h2')?.textContent).toContain(
      record.manufacturer.name,
    );
  });

  it('omits unavailable optional facts without inventing values or series links', async () => {
    await configure({
      ...record,
      brand: null,
      scale: null,
      article_number: null,
      issue_number: null,
      prototype_model: null,
      prototype_production_years: null,
      colour_name: null,
      release_date: null,
      aliases: [],
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const table = root.querySelector<HTMLTableElement>('.facts table')!;
    expect(table.querySelectorAll('tbody tr')).toHaveLength(1);
    expect(table.querySelector('[data-catalogue-fact="manufacturer"] td')?.textContent).toContain(
      'Тантал',
    );
    expect(table.querySelector('[data-catalogue-fact="series"]')).toBeNull();
    expect(table.textContent).not.toMatch(/undefined|null|1:43/u);
    expect(
      [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) => link.getAttribute('href')),
    ).toEqual(['/catalogue', '/catalogue/manufacturers/maker-a']);
  });

  it('renders the detail derivative at its intrinsic dimensions without eager fallback requests', async () => {
    await configure({ ...record, primary_image: detailImage });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const image = (fixture.nativeElement as HTMLElement).querySelector(
      '.detail-image img',
    ) as HTMLImageElement;
    expect(image.getAttribute('src')).toBe('/catalogue-detail.webp');
    expect(image.getAttribute('width')).toBe('1536');
    expect(image.getAttribute('height')).toBe('1024');
    expect(image.getAttribute('decoding')).toBe('async');
    expect(image.getAttribute('fetchpriority')).toBe('high');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Catalogue illustration',
    );
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Prototype illustration',
    );
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.detail-image-caption'),
    ).toBeNull();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.catalogue-image-credit'),
    ).toBeNull();
    expect((fixture.nativeElement as HTMLElement).querySelector('app-info-disclosure')).toBeNull();
  });

  it.each(['prototype_illustration', 'photograph'] as const)(
    'limits preview actions and uses the zoom rendition only for catalogue illustrations (%s)',
    async (kind) => {
      const image = { ...detailImage, content_kind: kind, zoom_url: '/catalogue-zoom.webp' };
      await configure({ ...record, primary_image: image });
      const root = await render();
      const illustration = kind === 'prototype_illustration';
      const preview = root.querySelector<HTMLImageElement>('.detail-image-frame img')!;
      const trigger = root.querySelector<HTMLButtonElement>('.detail-image-zoom')!;
      expect(preview.getAttribute('src')).toBe(image.url);
      const actions = trigger.closest('app-catalogue-image-actions')!;
      expect(actions.classList.contains('catalogue-illustration')).toBe(illustration);
      for (const element of [preview, trigger]) {
        for (const type of ['contextmenu', 'dragstart']) {
          const event = new Event(type, { bubbles: true, cancelable: true });
          element.dispatchEvent(event);
          expect(event.defaultPrevented).toBe(illustration);
        }
      }
      trigger.click();
      await render();
      const enlarged = root.querySelector<HTMLImageElement>('.photo-viewer img')!;
      expect(enlarged.getAttribute('src')).toBe(illustration ? image.zoom_url : image.url);
      expect(
        enlarged.dispatchEvent(new Event('contextmenu', { cancelable: true, bubbles: true })),
      ).toBe(true);
      expect(preview.getAttribute('src')).toBe(image.url);
    },
  );

  it('crops the inset Progress illustration only in the card frame', async () => {
    await configure({
      ...record,
      primary_image: { ...detailImage, media_id: 'd7f64ea4-ec1f-5d5c-a1e0-1891015ca645' },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.detail-image-frame img.inset-illustration')).not.toBeNull();
    root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
    fixture.detectChanges();
    const viewerImage = root.querySelector('.photo-viewer img');
    expect(viewerImage?.getAttribute('src')).toBe(detailImage.url);
    expect(viewerImage?.classList.contains('inset-illustration')).toBe(false);
  });

  it.each(['Escape', 'close', 'backdrop'] as const)(
    'opens the existing detail image for guests and closes via %s with focus and scroll restored',
    async (method) => {
      await configure({ ...record, primary_image: detailImage });
      TestBed.inject(AuthService).user.set(null);
      document.body.style.overflow = 'clip';
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      const trigger = root.querySelector<HTMLButtonElement>('.detail-image-zoom')!;
      expect(trigger.getAttribute('aria-label')).toBe('Enlarge image');
      expect(trigger.getAttribute('aria-haspopup')).toBe('dialog');
      expect(trigger.querySelector('.wishlist-action')).toBeNull();
      expect(root.querySelector('.detail-image-favourite')).not.toBeNull();
      trigger.click();
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const dialog = root.querySelector<HTMLElement>(
        'dialog.photo-viewer-backdrop[role="dialog"]',
      )!;
      const close = dialog.querySelector<HTMLButtonElement>('.viewer-close')!;
      expect(dialog.getAttribute('aria-modal')).toBe('true');
      expect(dialog.querySelector('img')?.getAttribute('src')).toBe(detailImage.url);
      expect(dialog.querySelector('img')?.getAttribute('alt')).toBe(detailImage.alt_text);
      expect(getItem).toHaveBeenCalledTimes(1);
      expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
      expect(document.body.style.overflow).toBe('hidden');
      expect(document.activeElement).toBe(close);
      for (const shiftKey of [false, true]) {
        const tab = new KeyboardEvent('keydown', {
          key: 'Tab',
          shiftKey,
          bubbles: true,
          cancelable: true,
        });
        close.dispatchEvent(tab);
        expect(tab.defaultPrevented).toBe(true);
        expect(document.activeElement).toBe(close);
      }
      dialog.querySelector('img')!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
      fixture.detectChanges();
      expect(root.querySelector('.photo-viewer')).not.toBeNull();
      if (method === 'Escape')
        document.dispatchEvent(
          new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }),
        );
      else if (method === 'close') close.click();
      else
        root
          .querySelector('.photo-viewer-backdrop')!
          .dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.photo-viewer')).toBeNull();
      expect(document.body.style.overflow).toBe('clip');
      expect(document.activeElement).toBe(trigger);
    },
  );

  it('keeps the favourite action outside the image surface without opening the viewer', async () => {
    await configure({ ...record, primary_image: detailImage });
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.detail-image-favourite button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.photo-viewer')).toBeNull();
    expect(root.querySelector('.detail-image-zoom .wishlist-action')).toBeNull();
  });

  it('keeps required image credit in the enlarged view and closes it on catalogue navigation', async () => {
    await configure({
      ...record,
      primary_image: {
        ...detailImage,
        attribution_required: true,
        public_attribution: 'Permitted archive credit',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('.photo-viewer figcaption')?.textContent).toContain(record.name);
    expect(root.querySelector('.photo-viewer figcaption')?.textContent).toContain(
      'Permitted archive credit',
    );
    getItem.mockReturnValueOnce(
      of({ ...record, id: 'catalogue-b', name: 'Another model', primary_image: detailImage }),
    );
    params.next(convertToParamMap({ catalogueItemId: 'catalogue-b' }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('.photo-viewer')).toBeNull();
    expect(document.body.style.overflow).toBe(originalOverflow);
    expect(root.querySelector('h1')?.textContent).toBe('Another model');
    expect(getItem).toHaveBeenCalledTimes(2);
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
  });

  it.each([{ image: null }, { image: detailImage }])(
    'keeps one Owner model editor entry point without a separate image action',
    async ({ image }) => {
      await configure({ ...record, primary_image: image });
      fixture.detectChanges();
      await fixture.whenStable();
      const auth = TestBed.inject(AuthService);
      auth.user.update((user) => (user ? { ...user, is_owner_admin: true } : user));
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelectorAll('.detail-image a')).toHaveLength(0);
      const actions = root.querySelectorAll<HTMLAnchorElement>('.model-edit');
      expect(actions).toHaveLength(1);
      expect(root.querySelector('.detail-actions .model-edit')).toBeNull();
      expect(actions[0]?.getAttribute('href')).toBe(
        '/catalogue/manage/items/catalogue-a?edit=1&return=%2Fcatalogue%2Fitems%2Fcatalogue-a',
      );
      expect(root.textContent).not.toContain('Change image');
      expect(root.textContent).not.toContain('Add image');
      auth.user.update((user) => (user ? { ...user, is_owner_admin: false } : user));
      fixture.detectChanges();
      expect(root.querySelector('.image-edit-action')).toBeNull();
      expect(root.querySelector('.model-edit')).toBeNull();
    },
  );

  it('keeps explicit image credit in the caption flow instead of covering the artwork', async () => {
    await configure({
      ...record,
      primary_image: {
        ...detailImage,
        content_kind: 'photograph',
        prototype_granularity: null,
        attribution_required: true,
        public_attribution: 'Archive image · permitted credit',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const credit = root.querySelector('.detail-image-caption .catalogue-image-credit');
    expect(credit?.textContent).toContain('Archive image · permitted credit');
    expect(root.querySelector('.detail-image-frame .catalogue-image-credit')).toBeNull();
    expect(root.querySelector('.image-kind-label')).toBeNull();
  });

  it('keeps the Favourites heart separate from its label in neutral and active states', async () => {
    await configure(record);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const button = root.querySelector<HTMLButtonElement>(
      '.detail-image app-catalogue-collect-actions .wishlist-action',
    )!;
    expect(root.querySelectorAll('.wishlist-action')).toHaveLength(1);
    expect(root.querySelector('.detail-actions .wishlist-action')).toBeNull();
    expect(button).toBeTruthy();
    expect(button.querySelectorAll(':scope > span')).toHaveLength(1);
    expect(button.querySelector('svg.wishlist-heart')?.getAttribute('aria-hidden')).toBe('true');
    expect(button.querySelector('svg.wishlist-heart')?.getAttribute('fill')).toBe('none');
    expect(button.classList.contains('active')).toBe(false);
    expect(button.getAttribute('aria-pressed')).toBe('false');

    button.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(button.querySelector('svg.wishlist-heart')?.getAttribute('fill')).toBe('currentColor');
    expect(button.textContent).toContain('Remove from Favourites');
    expect(button.classList.contains('active')).toBe(true);
    expect(button.getAttribute('aria-pressed')).toBe('true');
  });

  it('links the visible maker and series facts to their canonical Catalogue destinations', async () => {
    await configure({
      ...record,
      manufacturer: { ...record.manufacturer, public_slug: 'tantal' },
      series: {
        id: 'series-a',
        manufacturer_id: 'maker-a',
        name: 'Numbered',
        public_slug: 'numbered',
        created_at: '',
        updated_at: '',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(
      root.querySelector('.record-maker[href="/catalogue/manufacturers/tantal"]'),
    ).not.toBeNull();
    expect(root.querySelector('.detail-section-header h2')?.textContent).toContain('Numbered');
    expect(
      root.querySelector(
        '[data-catalogue-fact="manufacturer"] a[href="/catalogue/manufacturers/tantal"]',
      ),
    ).not.toBeNull();
    expect(
      root.querySelector('[data-catalogue-fact="series"] a[href="/catalogue/series/numbered"]'),
    ).not.toBeNull();
    expect(
      [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) => link.getAttribute('href')),
    ).toEqual(['/catalogue', '/catalogue/manufacturers/tantal', '/catalogue/series/numbered']);
  });

  it('loads a guest detail without private profile calls and offers sign-in actions', async () => {
    await configure(record);
    const auth = TestBed.inject(AuthService) as unknown as {
      user: WritableSignal<Record<string, string> | null>;
    };
    auth.user.set(null);
    const profiles = TestBed.inject(PublicProfileService);
    const getOwn = vi.spyOn(profiles, 'getOwn');

    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(getOwn).not.toHaveBeenCalled();
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
    expect(listCatalogueOffers).not.toHaveBeenCalled();
    const root = fixture.nativeElement as HTMLElement;
    expect(
      root.querySelector('app-catalogue-collect-actions button.primary')?.textContent,
    ).toContain('Add to collection');
    expect(root.textContent).toContain('Sign in to view exchange offers from collectors.');
    expect(root.textContent).not.toContain(
      'No collectors have marked this model for exchange yet.',
    );
    expect(root.querySelector('a[href^="/login"]')).not.toBeNull();
  });

  it.each([
    { action: '.detail-actions button.primary', title: 'Sign in to add to your collection' },
    { action: '.detail-image .wishlist-action', title: 'Sign in to use Favourites' },
  ])(
    'opens the guest sign-in dialog for $title without private collection requests',
    async ({ action, title }) => {
      await configure(record);
      TestBed.inject(AuthService).user.set(null);
      const router = TestBed.inject(Router);
      vi.spyOn(router, 'url', 'get').mockReturnValue(
        '/catalogue/items/catalogue-a?addToCollection=collection-a',
      );
      const collections = TestBed.inject(CollectionService);
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      root.querySelector<HTMLButtonElement>(action)!.click();
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const dialog = root.querySelector<HTMLElement>('.collect-dialog[role="dialog"]')!;
      expect(dialog).not.toBeNull();
      expect(dialog.querySelector('h2')?.textContent?.trim()).toBe(title);
      expect(dialog.querySelector('a[href^="/login"]')?.getAttribute('href')).toBe(
        '/login?returnUrl=%2Fcatalogue%2Fitems%2Fcatalogue-a%3FaddToCollection%3Dcollection-a',
      );
      expect(collections.listCollections).not.toHaveBeenCalled();
      expect(collections.createItem).not.toHaveBeenCalled();
      expect(collections.addCatalogueWishlist).not.toHaveBeenCalled();
      expect(collections.dismissWishlist).not.toHaveBeenCalled();
    },
  );

  it.each([
    [null, '/catalogue/manufacturers/maker-a'],
    [{ key: 'nash-avtoprom', display_name: 'Nash Avtoprom' }, '/catalogue/sections/nash-avtoprom'],
  ] as const)(
    'links a Nash Avtoprom model to its catalogue and %s maker context',
    async (section, href) => {
      await configure({
        ...record,
        name: 'KIM-10-50',
        manufacturer: { ...record.manufacturer, name: 'Nash Avtoprom' },
        catalogue_section: section,
      });
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      const links = [...root.querySelectorAll('.detail-breadcrumbs li a')];
      expect(links.map((link) => [link.textContent?.trim(), link.getAttribute('href')])).toEqual([
        ['Catalogue', '/catalogue'],
        ['Nash Avtoprom', href],
      ]);
      expect(root.querySelector('.catalogue-breadcrumb')).toBeNull();
    },
  );

  it.each(['saratov-lineage', 'saratov-historical-lineage-v1'])(
    'uses the short Saratov section label for the canonical %s grouping',
    async (sectionKey) => {
      await configure({
        ...record,
        series: {
          id: 'radon-series',
          manufacturer_id: 'maker-a',
          name: 'Radon',
          created_at: '',
          updated_at: '',
        },
        catalogue_section: { key: sectionKey, display_name: 'Saratov historical lineage' },
      });
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      expect(
        root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')?.textContent,
      ).toContain('Saratov line');
      expect(root.querySelector('a[href="/catalogue/series/radon-series"]')).toBeNull();
      expect(root.querySelector('.detail-section-title h2')?.textContent?.trim()).toBe(
        'Saratov line',
      );
      expect(root.querySelector('.record-maker-heading')?.textContent?.trim()).toBe('Saratov line');
      expect(root.querySelector('[data-catalogue-fact=manufacturer] td')?.textContent?.trim()).toBe(
        'Saratov line',
      );
      expect(root.querySelector('.record-maker')?.getAttribute('href')).toBe(
        '/catalogue/sections/saratov-lineage',
      );
      expect(root.querySelector('[data-catalogue-fact=manufacturer] a')?.getAttribute('href')).toBe(
        '/catalogue/sections/saratov-lineage',
      );
      expect(root.querySelector('[data-catalogue-fact=series] td')?.textContent?.trim()).toBe(
        'Radon',
      );
      expect(root.textContent).not.toContain('Saratov historical lineage');
      expect(
        [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) =>
          link.getAttribute('href'),
        ),
      ).toEqual(['/catalogue', '/catalogue/sections/saratov-lineage']);
    },
  );

  it('does not rename user-entered maker or series labels outside the canonical Saratov section', async () => {
    await configure({
      ...record,
      manufacturer: { ...record.manufacturer, display_name: 'Saratov historical lineage workshop' },
      series: {
        id: 'authored-series',
        manufacturer_id: 'maker-a',
        name: 'Saratov historical lineage',
        created_at: '',
        updated_at: '',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.detail-section-title h2')?.textContent?.trim()).toBe(
      'Saratov historical lineage',
    );
    expect(root.querySelector('.record-maker-heading')?.textContent?.trim()).toBe(
      'Saratov historical lineage workshop',
    );
    expect(root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')).toBeNull();
  });

  it('renders safe collector rows and appends cursor pages without marketplace wording', async () => {
    const list = vi
      .fn()
      .mockReturnValueOnce(
        of({ items: [offer('offer-a', 'item-a')], total: 2, next_cursor: 'next' }),
      )
      .mockReturnValueOnce(
        of({ items: [offer('offer-b', 'item-b')], total: 2, next_cursor: null }),
      );
    await configure(record);
    listCatalogueOffers.mockImplementation(list);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Collector One');
    expect(root.textContent).toContain('@collector-one');
    expect(root.textContent).toContain('2available for exchange');
    expect(root.querySelector('a[href="/u/collector-one"]')).not.toBeNull();
    expect(root.querySelector('a[href="/u/collector-one/items/item-a"]')).not.toBeNull();
    expect(root.textContent).toContain('Propose exchange');
    const exchangeSection = root.querySelector('.exchange-section') as HTMLElement;
    expect(exchangeSection.textContent?.toLowerCase()).not.toContain('seller');
    expect(exchangeSection.textContent?.toLowerCase()).not.toContain('listing');

    const loadMore = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Load more'),
    ) as HTMLButtonElement;
    loadMore.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listCatalogueOffers).toHaveBeenLastCalledWith('catalogue-a', 'next');
    expect(root.textContent).toContain('Physical item-b');
  });

  it('closes the exchange dialog when the route switches to another catalogue item', async () => {
    await configure(
      record,
      of({ items: [offer('offer-a', 'item-a')], total: 1, next_cursor: null }),
    );
    const root = await render();
    root.querySelector<HTMLButtonElement>('.offer-actions button')!.click();
    await render();
    expect(root.querySelector('app-exchange-message-dialog')?.textContent).toContain(
      'Physical item-a',
    );

    getItem.mockReturnValueOnce(of({ ...record, id: 'catalogue-b' }));
    listCatalogueOffers.mockReturnValueOnce(of({ items: [], total: 0, next_cursor: null }));
    params.next(convertToParamMap({ catalogueItemId: 'catalogue-b' }));
    await render();
    expect(listCatalogueOffers).toHaveBeenLastCalledWith('catalogue-b', undefined);
    expect(root.querySelector('app-exchange-message-dialog')).toBeNull();
  });

  it('keeps a blocked-pair offer visible while disabling its messaging action', async () => {
    await configure(
      record,
      of({
        items: [
          { ...offer('offer-blocked', 'item-blocked'), proposal_state: 'messaging_unavailable' },
        ],
        total: 1,
        next_cursor: null,
      }),
    );
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Physical item-blocked');
    expect(root.textContent).not.toContain('Propose exchange');
    expect(root.textContent).toContain(
      'Exchange messaging is unavailable between these collectors.',
    );
  });

  it('adopts the backend-provided canonical identity for a merged record', async () => {
    await configure({ ...record, id: 'retired-a', merged_into_id: 'canonical-b' });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(navigate).toHaveBeenCalledWith(['/catalogue/items', 'canonical-b'], {
      replaceUrl: true,
    });
    expect(listCatalogueOffers).not.toHaveBeenCalled();
  });

  it('renders a safe not-found state without leaking a record', async () => {
    await configure();
    getItem.mockReturnValueOnce(throwError(() => new Error('synthetic not found')));
    isNotFound.mockReturnValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Catalogue record not found');
    expect(root.textContent).not.toContain('Москвич-426');
  });
});

function saratovRecord(): CatalogueItemReference {
  return {
    ...record,
    primary_image: detailImage,
    catalogue_section: { key: 'saratov-lineage', display_name: 'Saratov line' },
  };
}

function executionPage(
  items: CatalogueExecution[],
  overrides: Partial<CatalogueExecutionPage> = {},
): CatalogueExecutionPage {
  return {
    catalogue_item_id: record.id,
    page: 1,
    page_size: 100,
    has_more: false,
    items,
    ...overrides,
  };
}

function executionFixtures(locale: 'ru' | 'en' = 'en'): CatalogueExecution[] {
  const standard: CatalogueExecution = {
    id: 'standard',
    catalogue_item_id: record.id,
    designation: 'A1',
    execution_type: 'factory_execution',
    name: locale === 'ru' ? 'Обычное' : 'Standard',
    name_ru: 'Обычное',
    name_en: 'Standard',
    livery: null,
    modification: null,
    equipment: null,
    colours: [
      {
        id: 'red',
        execution_id: 'standard',
        colour_key: 'red',
        name: locale === 'ru' ? 'Красный' : 'Red',
        name_ru: 'Красный',
        name_en: 'Red',
        colour_hex: '#b34040',
        image: {
          ...detailImage,
          media_id: 'standard-red',
          url: '/standard-red.webp',
          attribution_required: true,
          public_attribution: 'Permitted red credit',
        },
      },
      {
        id: 'beige',
        execution_id: 'standard',
        colour_key: 'beige',
        name: locale === 'ru' ? 'Бежевый' : 'Beige',
        name_ru: 'Бежевый',
        name_en: 'Beige',
        colour_hex: null,
        image: null,
      },
    ],
  };
  const taxi: CatalogueExecution = {
    ...standard,
    id: 'taxi',
    name: locale === 'ru' ? 'Такси' : 'Taxi',
    name_ru: 'Такси',
    name_en: 'Taxi',
    colours: [
      {
        id: 'white-taxi',
        execution_id: 'taxi',
        colour_key: 'white',
        name: locale === 'ru' ? 'Белый' : 'White',
        name_ru: 'Белый',
        name_en: 'White',
        colour_hex: '#fffaf1',
        image: { ...detailImage, media_id: 'taxi-white', url: '/white-taxi.webp' },
      },
    ],
  };
  return [standard, taxi];
}

function offer(offerId: string, itemId: string) {
  return {
    offer_id: offerId,
    offered_at: '2026-10-05T10:00:00Z',
    proposal_state: 'available' as const,
    collector: { handle: 'collector-one', display_name: 'Collector One' },
    item: {
      public_id: itemId,
      name: `Physical ${itemId}`,
      condition: 'excellent',
      catalogue: {
        id: 'catalogue-a',
        name: 'Москвич-426',
        manufacturer: 'Тантал',
        brand: 'Москвич',
        series: 'Numbered',
        scale: '1:43',
        primary_image: null,
      },
    },
  };
}
