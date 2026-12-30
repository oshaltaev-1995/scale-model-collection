import { TransferService } from '../core/transfer.service';
import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { API_BASE_URL } from '../core/api-base-url';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { AuthService } from '../core/auth.service';
import {
  CatalogueService,
  CatalogueItemReference,
  CatalogueGeneration,
  CatalogueExecution,
  CatalogueExecutionColour,
} from '../core/catalogue.service';
import { CollectionItem, CollectionService, ShelfCard } from '../core/collection.service';
import { ExchangeService } from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { GarageAction, modelSnapshot } from './garage-action';
import { ListingControls } from './listing-controls';
import { draft, modelFields, ShelfModelPage, vehicleName } from './shelf-model-page';
import { sectionOf, shelfSection } from './shelf-sections';
import { ShelfPdf } from './shelf-pdf';
import { groupShelf, ShelfPage } from './shelf-page';
import { photoType, uploadPersonalPhoto } from './shelf-photo';

describe('Vehicle make and model', () => {
  const car = {
    name: 'Car',
    prototype_brand: 'Land Rover',
    prototype_model: 'Defender',
  } as CollectionItem;

  it('joins legacy fields once and keeps them separate on unrelated edits', () => {
    const values = draft(car);
    expect(values.prototype_model).toBe('Land Rover Defender');
    expect(vehicleName({ ...car, prototype_model: 'Land Rover Defender' })).toBe(
      'Land Rover Defender',
    );
    expect(modelFields({ ...values, name: 'New' }, car)).toEqual({ name: 'New' });
    expect(modelFields({ ...values, prototype_model: 'Land Rover Discovery' }, car)).toEqual({
      name: 'Car',
      prototype_model: 'Discovery',
    });
  });

  it('preserves new multiword names and clears a previous make on replacement or removal', () => {
    const values = { ...draft(null), name: 'Auto', prototype_model: 'Alfa Romeo 33' };
    expect(modelFields(values, null)).toEqual({ name: 'Auto', prototype_model: 'Alfa Romeo 33' });
    expect(modelFields(values, car)).toEqual({
      name: 'Auto',
      prototype_brand: null,
      prototype_model: 'Alfa Romeo 33',
    });
    expect(modelFields({ ...values, prototype_model: '' }, car)).toEqual({
      name: 'Auto',
      prototype_brand: null,
      prototype_model: null,
    });
  });
});

describe('My collection', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });
  it('keeps duplicates separate and treats old sales as departures even without an archive date', () => {
    const row = { holding_role: 'duplicate', lifecycle_status: 'owned' } as CollectionItem;
    expect(sectionOf(row)).toBe('duplicates');
    expect(sectionOf({ ...row, lifecycle_status: 'sold' })).toBe('archive');
    expect(sectionOf({ ...row, holding_role: 'collection' })).toBe('collection');
    expect(shelfSection('invalid')).toBe('collection');
  });
  it('keeps filters on model links and restores from trash using the exact deletion snapshot', () => {
    const params = new BehaviorSubject(
      convertToParamMap({ q: '434', manufacturer: 'Agat', sort: 'article', view: 'list' }),
    );
    const recovery = {
      deleted_at: '2026-12-01T10:00:00Z',
      purge_after: '2026-12-31T10:00:00Z',
      deletion_generation_id: 'revision',
    };
    const row = { id: 'one', name: 'Moskvich-434', manufacturer: 'Agat' };
    const api = {
      shelf: vi
        .fn()
        .mockReturnValueOnce(of({ items: [row], total: 1, manufacturers: ['Agat'] }))
        .mockReturnValueOnce(of({ items: [{ ...row, recovery }], total: 1 }))
        .mockReturnValue(of({ items: [], total: 0 })),
      restoreItem: vi.fn(() => of({ ...row, holding_role: 'duplicate' })),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
        { provide: TransferService, useValue: {} },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(ShelfPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('details')?.open).toBe(true);
    expect(root.querySelector('.model')?.getAttribute('href')).toContain(
      'q=434&manufacturer=Agat&sort=article',
    );
    expect(root.querySelector('a[href*="collections/new"]')?.getAttribute('href')).toContain(
      'view=list&q=434&manufacturer=Agat&sort=article',
    );
    expect(api.shelf).toHaveBeenCalledWith(
      1,
      48,
      'collection',
      { q: '434', manufacturer: 'Agat', sort: 'article' },
      true,
    );
    params.next(convertToParamMap({ section: 'trash', view: 'list' }));
    fixture.detectChanges();
    expect(root.querySelector('app-shelf-pdf, .shelf-hero a, .model')).toBeNull();
    expect(root.querySelector('time')?.dateTime).toBe(recovery.purge_after);
    root.querySelector<HTMLButtonElement>('app-shelf-trash button')!.click();
    fixture.detectChanges();
    expect(api.restoreItem).toHaveBeenCalledWith({ id: 'one', ...recovery });
    expect(root.querySelector('.restored a')?.getAttribute('href')).toContain(
      'section=duplicates&view=list',
    );
    expect(root.querySelector('.empty')?.textContent).toContain('Trash is empty');
  });
  it('replaces an invalid last page without hiding an active manufacturer with no copies', () => {
    const params = new BehaviorSubject(
      convertToParamMap({ page: '2', view: 'list', manufacturer: 'Old brand' }),
    );
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
        { provide: TransferService, useValue: {} },
        {
          provide: CollectionService,
          useValue: { shelf: () => of({ items: [], total: 0, manufacturers: ['New brand'] }) },
        },
      ],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(ShelfPage);
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { page: null }, replaceUrl: true }),
    );
    params.next(convertToParamMap({ view: 'list', manufacturer: 'Old brand' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-shelf-manufacturer .caption')?.textContent?.trim()).toBe(
      'Old brand',
    );
    expect(root.querySelector('.empty button')).not.toBeNull();
  });
  it.each([0, 1])(
    'keeps all tools together and names each shelf even when empty (%i models)',
    (total) => {
      const params = new BehaviorSubject(convertToParamMap({}));
      const items = total ? [{ id: 'one', name: 'Model', manufacturer: 'Maker' }] : [];
      TestBed.configureTestingModule({
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
          },
          { provide: TransferService, useValue: {} },
          { provide: CollectionService, useValue: { shelf: () => of({ items, total }) } },
        ],
      });
      const fixture = TestBed.createComponent(ShelfPage);
      const root: HTMLElement = fixture.nativeElement;
      for (const [section, title] of [
        ['collection', 'My models'],
        ['duplicates', 'My duplicates'],
        ['archive', 'Archived models'],
        ['collection', 'My models'],
      ]) {
        params.next(convertToParamMap(section === 'collection' ? {} : { section }));
        fixture.detectChanges();
        expect(root.querySelectorAll('#model-title')).toHaveLength(1);
        expect(root.querySelector('.summary h2')?.textContent?.trim()).toBe(
          title + ' (' + total + ')',
        );
        expect(root.querySelectorAll('.tools app-shelf-reports button.tool')).toHaveLength(2);
        expect(root.querySelectorAll('.tools app-shelf-pdf .pdf')).toHaveLength(1);
        expect(root.querySelectorAll('.tools .switch button')).toHaveLength(2);
      }
    },
  );
  it('exports all sections by default and offers the current filtered result separately', () => {
    const shelf = vi.fn((_page: number, _size: number, section: string) =>
      of({ total: section === 'collection' ? 6 : section === 'duplicates' ? 2 : 0 }),
    );
    TestBed.configureTestingModule({
      providers: [{ provide: CollectionService, useValue: { shelf } }],
    });
    const fixture = TestBed.createComponent(ShelfPdf);
    fixture.componentRef.setInput('section', 'duplicates');
    fixture.componentRef.setInput('filters', { q: 'RAF', manufacturer: '', sort: 'catalogue' });
    fixture.componentRef.setInput('total', 1);
    fixture.componentRef.setInput('list', false);
    fixture.detectChanges();
    const root: HTMLElement = fixture.nativeElement;
    const dialog = root.querySelector('dialog')!;
    dialog.showModal = () => (dialog.open = true);
    expect(shelf).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('.pdf')!.click();
    fixture.detectChanges();
    const picker = dialog.querySelector('select')!;
    expect(picker.value).toBe('all');
    expect([...picker.options].map((option) => option.text)).toEqual([
      'All sections (8)',
      'Collection (6)',
      'Duplicates (2)',
      'Archive (0)',
      'Current results (1)',
    ]);
    expect(picker.options[3].disabled).toBe(true);
    picker.value = 'filtered';
    picker.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(dialog.querySelector('.hint')?.textContent).toContain('Duplicates');
    expect(shelf.mock.calls.map((call) => call[2])).toEqual([
      'collection',
      'duplicates',
      'archive',
    ]);
    dialog.dispatchEvent(new Event('cancel'));
    root.querySelector<HTMLButtonElement>('.pdf')!.click();
    fixture.detectChanges();
    expect(dialog.querySelector('select')?.value).toBe('all');
  });
  it('changes shelves on the same route, resets pagination and keeps the selected layout and destination', () => {
    const params = new BehaviorSubject(convertToParamMap({ view: 'list', page: 2 }));
    const api = {
      shelf: vi.fn(() =>
        of({
          items: [
            {
              id: 'one',
              name: 'Model',
              manufacturer: 'Saratov line',
              catalogue_section_key: 'saratov-lineage',
            },
          ],
          total: 49,
        }),
      ),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
        { provide: TransferService, useValue: {} },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(ShelfPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(api.shelf).toHaveBeenLastCalledWith(
      2,
      48,
      'collection',
      { q: '', manufacturer: '', sort: 'catalogue' },
      true,
    );
    for (const section of ['duplicates', 'archive']) {
      params.next(convertToParamMap({ section, view: 'list' }));
      fixture.detectChanges();
      expect(api.shelf).toHaveBeenLastCalledWith(1, 48, section, expect.any(Object), true);
      const href = (selector: string) => root.querySelector(selector)?.getAttribute('href');
      expect(href('.tabs [aria-current]')).toBe('/collections?section=' + section + '&view=list');
      expect(root.querySelector('.shelf-hero button.light')).not.toBeNull();
      expect(href('.maker h3 a')).toBe('/catalogue/sections/saratov-lineage?shelf=' + section);
      expect(href('.shelf-hero .accent')).toContain('section=' + section);
      expect(href('ul.list .model')).toBe(
        '/collections/models/one?section=' + section + '&view=list',
      );
    }
    const panel = root.querySelector('dialog')!;
    panel.showModal = () => {
      panel.open = true;
    };
    root.querySelector<HTMLButtonElement>('.pdf')!.click();
    fixture.detectChanges();
    expect(panel.querySelector('[aria-pressed=true]')?.textContent).toContain('List');
    panel.querySelector<HTMLButtonElement>('.formats button')!.click();
    fixture.detectChanges();
    expect(panel.querySelector('[aria-pressed=true]')?.textContent).toContain('Grid');
    expect(root.querySelector('ul.list')).toBeTruthy();
  });
  it('groups known makers with typed names, retains multiple copies and puts missing makers last', () => {
    const rows = [
      { id: '1', manufacturer: '  Наш  Автопром ', manufacturer_id: null },
      { id: '2', manufacturer: null, manufacturer_id: null },
      { id: '3', manufacturer: 'Наш автопром', manufacturer_id: 'maker' },
    ] as ShelfCard[];
    const groups = groupShelf(rows);
    expect(groups.map((g) => g.id)).toEqual(['maker', null]);
    expect(groups[0].items.map((m) => m.id)).toEqual(['1', '3']);
  });
  it('keeps the catalogue link and snapshots only the selected variation and colour', () => {
    const base = {
      id: 'a',
      name: '408',
      manufacturer: { name: 'Maker' },
      series: { name: 'Series' },
      scale: { display_name: '1:43' },
      brand: { name: 'Moskvich' },
      prototype_model: '408',
      model_numbers: [{ code: 'A1' }],
      trade_articles: [{ scope: 'model_family', code: 'art-1' }],
      colour_name: 'Red',
    } as CatalogueItemReference;
    const execution = {
      id: 'taxi',
      name: 'Taxi',
      model_numbers: [{ code: 'A2' }],
    } as CatalogueExecution;
    const colour = {
      id: 'yellow',
      name: 'Yellow',
      colour_hex: '#FFDD00',
      image: { media_id: 'photo', url: 'temporary' },
    } as CatalogueExecutionColour;
    const generation = { key: 'early', label: 'Early' } as CatalogueGeneration;
    const copy = modelSnapshot(base, execution, colour, generation);
    const numbered = {
      ...base,
      name: 'Москвич-427',
      brand: { ...base.brand!, name: 'Москвич' },
      prototype_model: null,
      manufacturer: { ...base.manufacturer, display_name: 'Радон' },
      catalogue_section: { key: 'saratov-lineage', display_name: 'Historical lineage' },
    };
    expect(modelSnapshot(numbered)).toMatchObject({
      model_manufacturer: 'Радон',
      prototype_brand: 'Москвич',
      prototype_model: 'Москвич-427',
    });
    expect(
      modelSnapshot({ ...numbered, name: 'Москвич-427 Полиция' }).prototype_model,
    ).toBeUndefined();
    expect(modelSnapshot({ ...numbered, prototype_model: '427' }).prototype_model).toBe('427');
    expect(
      modelSnapshot({ ...numbered, brand: { ...base.brand!, name: 'ГАЗ' }, name: 'ГАЗ-03-30' })
        .prototype_model,
    ).toBe('ГАЗ-03-30');
    expect(copy).toMatchObject({
      catalogue_item_id: 'a',
      name: '408',
      model_manufacturer: 'Maker',
      series: 'Series',
      scale: '1:43',
      prototype_brand: 'Moskvich',
      prototype_model: '408',
      model_number: 'A2',
      article_number: 'art-1',
      colour: 'Yellow',
      colour_hex: '#FFDD00',
      catalogue_selection: {
        generation_key: 'early',
        execution_id: 'taxi',
        colour_id: 'yellow',
        media_id: 'photo',
      },
    });
    expect(copy).not.toHaveProperty('description');
    expect(JSON.stringify(copy)).not.toContain('temporary');
    const example = modelSnapshot(base, null, null, generation, 'sample');
    expect(example.colour).toBeUndefined();
    expect(example.catalogue_selection?.media_id).toBe('sample');
    expect(example.catalogue_selection?.colour_id).toBeUndefined();
    expect(modelSnapshot(base)).toMatchObject({
      model_number: 'A1',
      colour: 'Red',
      catalogue_selection: undefined,
    });
  });
  it('rechecks ownership after a failed submit without losing the draft or sending it twice', async () => {
    const catalogue = {
      listOwnedCopies: vi
        .fn()
        .mockReturnValueOnce(of({ items: [] }))
        .mockReturnValue(of({ items: [{ id: 'already-saved' }] })),
    };
    const api = {
      createPersonalModel: vi.fn<CollectionService['createPersonalModel']>(() =>
        throwError(() => ({ status: 503 })),
      ),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: AuthService,
          useValue: { user: () => ({ id: 'user', default_collection_id: 'main' }) },
        },
        { provide: CatalogueService, useValue: catalogue },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(GarageAction);
    fixture.componentRef.setInput('item', {
      id: 'cat',
      name: '408',
      manufacturer: { name: 'Maker' },
    });
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const dialog = root.querySelector('dialog')!;
    dialog.showModal = () => {
      dialog.open = true;
    };
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(dialog.querySelector('app-shelf-picker')).toBeNull();
    expect(dialog.textContent).toContain('Acquisition and packaging');
    await fixture.whenStable();
    const price = dialog.querySelector<HTMLInputElement>('.money input')!;
    price.value = '1450,25';
    price.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    dialog.querySelector<HTMLButtonElement>('button.accent')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(catalogue.listOwnedCopies).toHaveBeenCalledTimes(2);
    expect(api.createPersonalModel).toHaveBeenCalledTimes(1);
    expect(dialog.querySelector('a')?.getAttribute('href')).toBe(
      '/collections/models/already-saved',
    );
    expect(dialog.querySelector('details')?.open).toBe(true);
    expect(dialog.querySelector<HTMLInputElement>('.money input')!.value).toBe('1450,25');
    expect(dialog.textContent).not.toContain('Add another copy');
    expect(dialog.querySelector('button.accent')?.textContent).toContain('Retry');
    const requestId = api.createPersonalModel.mock.calls[0][2];
    expect(requestId).toBeTruthy();
    dialog.querySelector<HTMLButtonElement>('button.accent')!.click();
    expect(api.createPersonalModel.mock.calls[1][2]).toBe(requestId);
    fixture.destroy();
  });
  it('keeps the garage dialog outside moving cards and checks ownership before adding a copy', () => {
    const catalogue = { listOwnedCopies: vi.fn(() => of({ items: [{ id: 'copy' }] })) };
    const api = {
      createPersonalModel: vi.fn<CollectionService['createPersonalModel']>(() =>
        of({ id: 'second' } as CollectionItem),
      ),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: AuthService,
          useValue: { user: () => ({ id: 'user', default_collection_id: 'main' }) },
        },
        { provide: CatalogueService, useValue: catalogue },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(GarageAction);
    const refresh = vi.fn();
    fixture.componentInstance.collectionChanged.subscribe(refresh);
    fixture.componentRef.setInput('item', {
      id: 'cat',
      name: '408',
      manufacturer: { name: 'Maker' },
    });
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const dialog = root.querySelector('dialog')!;
    expect(dialog.querySelector('app-shelf-picker')).toBeNull();
    dialog.showModal = () => {
      dialog.open = true;
    };
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(dialog.parentElement).toBe(document.body);
    expect(catalogue.listOwnedCopies).toHaveBeenCalledWith('cat', 1, true);
    expect(api.createPersonalModel).not.toHaveBeenCalled();
    expect(dialog.querySelector('a')?.getAttribute('href')).toBe('/collections/models/copy');
    expect(dialog.querySelector('app-shelf-picker')).toBeNull();
    expect(root.querySelector('.garage-toggle')?.getAttribute('aria-label')).toBe(
      'Manage model in my collection',
    );
    dialog.close = () => {
      dialog.open = false;
    };
    for (let index = 0; index < 3; index++) {
      if (index > 0) {
        root.querySelector('button')!.click();
        fixture.detectChanges();
      }
      const add = dialog.querySelector<HTMLButtonElement>('.shelf-actions button.outline')!;
      expect(add.textContent).toContain('Add another copy');
      add.click();
      fixture.detectChanges();
      expect(api.createPersonalModel).toHaveBeenLastCalledWith(
        'main',
        expect.objectContaining({ catalogue_item_id: 'cat', shelf_section: 'collection' }),
        expect.any(String),
      );
      expect(dialog.querySelector('a')?.getAttribute('href')).toBe('/collections/models/second');
      expect(refresh).toHaveBeenCalledTimes(index);
      dialog.querySelector<HTMLButtonElement>('.close-dialog')!.click();
      expect(refresh).toHaveBeenCalledTimes(index + 1);
    }
    const calls = api.createPersonalModel.mock.calls;
    expect(new Set(calls.map(([, , requestId]) => requestId)).size).toBe(3);
    fixture.destroy();
    expect(dialog.isConnected).toBe(false);
  });
  it('only accepts photo formats and handles blank camera MIME types', () => {
    expect(photoType(new File(['x'], 'IMG.HEIC'))).toBe('image/heic');
    expect(photoType(new File(['x'], 'bad.jpg', { type: 'text/plain' }))).toBeUndefined();
  });
  it('reuses an unacknowledged photo reservation and starts a fresh one only after expiry', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    const api = TestBed.inject(CollectionService);
    const http = TestBed.inject(HttpTestingController);
    const file = new File(['x'], 'image.jpg');
    const pending = { id: 'a', file, preview: '' };
    const signal = new AbortController().signal;
    const attempt = async (expired = false) => {
      const request = uploadPersonalPhoto(api, 'item', pending, signal);
      const req = http.expectOne({ method: 'POST', url: '/api/v1/items/item/media/upload-intent' });
      if (expired) req.flush({}, { status: 410, statusText: 'Gone' });
      else req.error(new ProgressEvent('error'));
      await expect(request).rejects.toBeInstanceOf(HttpErrorResponse);
      return req.request.body.client_request_id;
    };
    const first = await attempt();
    expect(first).toMatch(/^[a-f0-9-]{36}$/u);
    expect(await attempt(true)).toBe(first);
    expect(await attempt()).not.toBe(first);
    http.verify();
  });
  it('keeps the existing cover when another photo is added', async () => {
    const media = { id: 'photo', processing_status: 'ready', is_primary: false };
    const api = {
      createUploadIntent: vi.fn(() =>
        of({ media, upload: { url: '/storage', fields: { key: 'key' } } }),
      ),
      finalizeUpload: vi.fn(() => of(media)),
      setPrimaryMedia: vi.fn(() => of(media)),
      deleteMedia: vi.fn(() => of(null)),
    };
    const send = vi.fn().mockResolvedValueOnce({ ok: false }).mockResolvedValueOnce({ ok: true });
    vi.stubGlobal('fetch', send);
    const upload = () =>
      uploadPersonalPhoto(
        api as unknown as CollectionService,
        'item',
        { id: 'draft', file: new File(['x'], 'image.jpg'), preview: '' },
        new AbortController().signal,
      );
    await expect(upload()).rejects.toThrow();
    expect(api.setPrimaryMedia).not.toHaveBeenCalled();
    expect(api.finalizeUpload).not.toHaveBeenCalled();
    expect(api.deleteMedia).toHaveBeenCalledWith('photo');
    await expect(upload()).resolves.toEqual(media);
    expect(send).toHaveBeenCalledWith(
      '/storage',
      expect.objectContaining({ credentials: 'omit', method: 'POST' }),
    );
    expect(api.setPrimaryMedia).not.toHaveBeenCalled();
  });
  it('shows the saved generation, execution and paint independently and links back to the exact choice', async () => {
    const params = convertToParamMap({ itemId: 'physical' });
    const row = {
      id: 'physical',
      name: '408',
      lifecycle_status: 'owned',
      catalogue_item_id: 'base',
      colour: 'Синий',
      description: 'My own notes',
      catalogue_section_key: 'saratov-lineage',
      model_manufacturer: 'Радон',
      catalogue_factory: 'Radon, Marks',
      model_number: 'A1',
      catalogue_selection: {
        family_number: 'A1',
        generation_key: 'early',
        generation: { en: 'Early numbered', ru: 'Ранние номерные' },
        period: '1976–1982',
        execution_id: 'civil',
        execution: { en: 'Civilian', ru: 'Гражданское' },
        colour_id: 'paint',
        colour: { en: 'Blue', ru: 'Синий' },
      },
      display_image: {
        source: 'catalogue',
        url: '/model.jpg',
        attribution_required: true,
        public_attribution: 'Author',
      },
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(params), snapshot: { paramMap: params, queryParamMap: params } },
        },
        { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
        { provide: CollectionService, useValue: { getItem: () => of(row) } },
      ],
    });
    const fixture = TestBed.createComponent(ShelfModelPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const values = Array.from(root.querySelectorAll('dl > div'), (d) => [
      d.querySelector('dt')?.textContent?.trim(),
      d.querySelector('dd')?.textContent?.trim(),
    ]);
    expect(values).toContainEqual(['Generation', expect.stringContaining('Early numbered')]);
    expect(values).toContainEqual(['Model line', 'Saratov line']);
    expect(values).toContainEqual(['Model manufacturer', 'Радон']);
    expect(values).toContainEqual(['Factory', 'Radon, Marks']);
    expect(values).toContainEqual(['Execution', 'Civilian']);
    expect(values).toContainEqual(['Colour', 'Blue']);
    expect(values).toContainEqual(['Model number (family)', 'A1']);
    expect(values).toContainEqual(['Description', 'My own notes']);
    expect(root.querySelector('.info a')?.getAttribute('href')).toBe(
      '/catalogue/items/base?generation=early&execution=civil&colour=paint',
    );
    expect(root.querySelector('.photo small')?.textContent).toContain('Author');
    expect(root.querySelector('.photo p:not(dialog p)')).toBeNull();
    const trash = root.querySelector<HTMLButtonElement>('.info-top .pencil + .remove-model')!;
    expect(trash.getAttribute('aria-label')).toBe('Move to trash');
    expect(trash.title).toBe('Delete');
    expect(trash.textContent?.trim()).toBe('');
    expect(root.querySelector('.model-actions a.outline')).toBeTruthy();
    expect(root.querySelector('.model-actions .move-model.outline')).toBeTruthy();
    const move = root.querySelector<HTMLDialogElement>('dialog[aria-labelledby="move-title"]')!;
    expect(move.dispatchEvent(new Event('cancel', { cancelable: true }))).toBe(true);
    trash.click();
    fixture.detectChanges();
    const confirmation = root.querySelector('app-confirm-action')!;
    expect(confirmation.querySelector('strong')?.textContent).toBe('408');
    expect(confirmation.querySelector('.confirm')?.textContent).toContain('Move to trash');
    expect(document.activeElement).toBe(confirmation.querySelector('.cancel'));
    confirmation.querySelector('dialog')!.dispatchEvent(new Event('cancel', { cancelable: true }));
    fixture.detectChanges();
    expect(root.querySelector('app-confirm-action')).toBeNull();
  });
  it('edits the personal title and description from the shelf and keeps the selected edition', async () => {
    const params = convertToParamMap({ itemId: 'physical' });
    let row = {
      id: 'physical',
      name: '408',
      updated_at: '2026-12-01T10:00:00Z',
      lifecycle_status: 'owned',
      catalogue_item_id: 'base',
      catalogue_selection: { generation_key: 'early', execution_id: 'civil', colour_id: 'paint' },
      catalogue_section_key: 'saratov-lineage',
      model_manufacturer: 'Maker',
      series: 'Series',
      scale: '1:43',
      model_number: 'A1',
      colour: 'Blue',
      prototype_brand: 'Moskvich',
      prototype_model: '408',
      display_image: { source: 'catalogue', url: '/catalogue.jpg' },
      description: '',
    };
    const updateItem = vi.fn((_id: string, changes: Partial<typeof row>) => {
      row = { ...row, ...changes };
      return of(row);
    });
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(params), snapshot: { paramMap: params, queryParamMap: params } },
        },
        { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
        { provide: CollectionService, useValue: { getItem: () => of(row), updateItem } },
      ],
    });
    const fixture = TestBed.createComponent(ShelfModelPage);
    const root = fixture.nativeElement as HTMLElement;
    const settle = async () => {
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    await settle();
    root.querySelector<HTMLButtonElement>('.pencil')!.click();
    await settle();
    for (const [field, value] of Object.entries({
      name: '408',
      model_manufacturer: 'Maker',
      series: 'Series',
      scale: '1:43',
      model_number: 'A1',
      colour: 'Blue',
      prototype_model: 'Moskvich 408',
    })) {
      expect(root.querySelector<HTMLInputElement>('#shelf-' + field)?.value).toBe(value);
    }
    expect(root.querySelector('.image img')?.getAttribute('src')).toBe('/catalogue.jpg');
    expect(root.querySelector('.catalogue-actions button.personal')).toBeTruthy();
    const info = root.querySelector<HTMLButtonElement>('.field-title .info-trigger')!;
    expect(info.closest('label')).toBeNull();
    expect(info.type).toBe('button');
    expect(info.getAttribute('aria-expanded')).toBe('false');
    expect(root.textContent).not.toContain('Your changes apply to this copy');
    info.click();
    await settle();
    expect(info.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('[role=note]')?.textContent).toContain(
      'Your changes apply to this copy',
    );
    info.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await settle();
    expect(info.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(info);
    expect(updateItem).not.toHaveBeenCalled();
    for (const [field, value] of [
      ['name', 'My 408'],
      ['model_manufacturer', 'Personal maker'],
      ['description', 'New wheels'],
    ]) {
      const control = root.querySelector<HTMLInputElement>('#shelf-' + field)!;
      control.value = value;
      control.dispatchEvent(new Event('input'));
    }
    await settle();
    root.querySelector<HTMLButtonElement>('button[type=submit]')!.click();
    await settle();
    expect(updateItem).toHaveBeenCalledWith(
      'physical',
      {
        name: 'My 408',
        model_manufacturer: 'Personal maker',
        description: 'New wheels',
        copy_history: undefined,
      },
      row.updated_at,
    );
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(root.querySelector('h1')?.textContent).toContain('My 408');
      expect(root.querySelector<HTMLButtonElement>('.pencil')?.disabled).toBe(false);
    });
    expect(root.querySelector('dl')?.textContent).toContain('New wheels');
    expect(root.querySelector('dl')?.textContent).toContain('Personal maker');
    expect(root.querySelector('dl')?.textContent).toContain('Saratov line');
    expect(root.querySelector('.info a')?.getAttribute('href')).toBe(
      '/catalogue/items/base?generation=early&execution=civil&colour=paint',
    );
    root.querySelector<HTMLButtonElement>('.pencil')!.click();
    await settle();
    expect(root.querySelector<HTMLInputElement>('#shelf-model_manufacturer')?.value).toBe(
      'Personal maker',
    );
  });
  it.each([false, true])(
    'keeps the original metadata version across cover changes (changed elsewhere=%s)',
    async (concurrent) => {
      const params = convertToParamMap({ itemId: 'physical' });
      const row = {
        id: 'physical',
        name: 'Initial title',
        updated_at: '2026-12-01T10:00:00Z',
        lifecycle_status: 'owned',
        personal_media_summary: { ready_count: 2 },
      };
      let latest = row;
      let cover = 'one';
      const api = {
        getItem: vi.fn(() => of(latest)),
        listMedia: vi.fn(() =>
          of(
            ['one', 'two'].map((id) => ({
              id,
              is_primary: id === cover,
              original_filename: id,
              processing_status: 'ready',
              derivatives: [{ kind: 'detail', url: '/' + id }],
            })),
          ),
        ),
        setPrimaryMedia: vi.fn((id: string) => {
          cover = id;
          if (concurrent) {
            latest = { ...row, name: 'Other tab', updated_at: '2026-12-01T10:01:00Z' };
          }
          return of({});
        }),
        updateItem: vi.fn((_id: string, changes: Partial<typeof row>, version: string) => {
          if (version !== latest.updated_at)
            return throwError(
              () =>
                new HttpErrorResponse({
                  status: 409,
                  error: { detail: { code: 'ITEM_CHANGED' } },
                }),
            );
          latest = { ...latest, ...changes };
          return of(latest);
        }),
      };
      TestBed.configureTestingModule({
        providers: [
          provideRouter([]),
          {
            provide: ActivatedRoute,
            useValue: {
              paramMap: of(params),
              snapshot: { paramMap: params, queryParamMap: params },
            },
          },
          { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
          { provide: CollectionService, useValue: api },
        ],
      });
      const fixture = TestBed.createComponent(ShelfModelPage);
      const root: HTMLElement = fixture.nativeElement;
      const settle = async (selector?: string) => {
        if (selector) root.querySelector<HTMLButtonElement>(selector)!.click();
        fixture.detectChanges();
        await fixture.whenStable();
        fixture.detectChanges();
      };
      await settle();
      await settle('.pencil');
      const input = root.querySelector<HTMLInputElement>('#shelf-name')!;
      input.value = 'My draft';
      input.dispatchEvent(new Event('input'));
      await settle('[aria-label="two"]');
      await settle('.cover');
      await vi.waitFor(() => {
        fixture.detectChanges();
        expect(
          root.querySelector<HTMLButtonElement>('fieldset button[type=submit]')?.disabled,
        ).toBe(false);
      });
      expect(api.setPrimaryMedia).toHaveBeenCalledWith('two');
      expect(api.getItem).toHaveBeenCalledTimes(2);
      expect(input.value).toBe('My draft');
      await settle('fieldset button[type=submit]');
      expect(api.updateItem).toHaveBeenCalledWith(
        'physical',
        expect.objectContaining({ name: 'My draft' }),
        row.updated_at,
      );
      if (concurrent) {
        expect(latest.name).toBe('Other tab');
        expect(root.querySelector('#shelf-name')).toBe(input);
        expect(input.value).toBe('My draft');
        expect(root.querySelector('fieldset [role=alert]')?.textContent).toContain(
          'changed elsewhere',
        );
      } else {
        await vi.waitFor(() => {
          fixture.detectChanges();
          expect(root.querySelector('h1')?.textContent).toContain('My draft');
          expect(root.querySelector('.image img')?.getAttribute('src')).toBe('/two');
        });
      }
    },
  );
  it('focuses an invalid year and retries a lost reply using one request ID per draft', async () => {
    const params = convertToParamMap({});
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(params), snapshot: { paramMap: params, queryParamMap: params } },
        },
        { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
      ],
    });
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ShelfModelPage);
    const root: HTMLElement = fixture.nativeElement;
    const settle = async () => {
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    await settle();
    const fill = (selector: string, value: string) => {
      const input = root.querySelector<HTMLInputElement>(selector)!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    };
    fill('#shelf-name', 'Test model');
    fill('input[name=year]', '198');
    const save = root.querySelector<HTMLButtonElement>('fieldset button[type=submit]')!;
    save.click();
    await settle();
    expect(document.activeElement).toBe(root.querySelector('input[name=year]'));
    expect(document.activeElement?.getAttribute('aria-invalid')).toBe('true');
    expect(root.querySelector('#shelf-year-error')?.textContent).toContain('four-digit');
    http.verify();
    fill('input[name=year]', '1985');
    expect(root.querySelector('#shelf-year-error')).toBeNull();
    const attempt = async () => {
      save.click();
      const req = http.expectOne({ method: 'POST', url: '/api/v1/collections/main/items' });
      req.error(new ProgressEvent('error'));
      await settle();
      const error = root.querySelector('fieldset [role=alert]');
      expect(error?.nextElementSibling).toBe(save.parentElement);
      expect(document.activeElement).toBe(error);
      expect(error?.textContent).toContain('confirm the save');
      return req.request.body.client_request_id;
    };
    const first = await attempt();
    expect(first).toMatch(/^[a-f0-9-]{36}$/u);
    expect(await attempt()).toBe(first);
    fill('#shelf-name', 'New draft');
    expect(await attempt()).not.toBe(first);
    http.verify();
  });
  it('retains the saved instance after a failed photo, including its production year, on retry', async () => {
    const params = convertToParamMap({ section: 'archive', view: 'list' });
    const row = {
      id: 'saved',
      name: 'Custom',
      production_date: { precision: 'year', start: '1985-01-01', end: '1985-12-31' },
    } as CollectionItem;
    const api = {
      createPersonalModel: vi.fn(() => of(row)),
      listMedia: vi.fn(() => of([])),
      getItem: vi.fn(() => of(row)),
      createUploadIntent: vi.fn(() => throwError(() => new Error('offline'))),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(params), snapshot: { paramMap: params, queryParamMap: params } },
        },
        { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(ShelfModelPage);
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('fieldset a.outline')?.getAttribute('href')).toBe(
      '/collections?section=archive&view=list',
    );
    const fill = (input: HTMLInputElement, value: string) => {
      input.value = value;
      input.dispatchEvent(new Event('input'));
    };
    fill(root.querySelector<HTMLInputElement>('fieldset input')!, 'Custom');
    fill(root.querySelector<HTMLInputElement>('input[inputmode=numeric]')!, '1985');
    const file = root.querySelector<HTMLInputElement>('input[type=file]')!;
    Object.defineProperty(file, 'files', { value: [new File(['x'], 'camera.heic')] });
    file.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    for (let n = 0; n < 2; n++) {
      root.querySelector<HTMLButtonElement>('fieldset button[type=submit]')!.click();
      await fixture.whenStable();
      fixture.detectChanges();
      expect(root.querySelector('fieldset button[type=submit]')?.textContent).toContain(
        'Resume upload',
      );
      expect(root.querySelector('fieldset .shelf-error')?.nextElementSibling).toBe(
        root.querySelector('fieldset .shelf-actions'),
      );
    }
    expect(api.createPersonalModel).toHaveBeenCalledTimes(1);
    expect(api.createPersonalModel).toHaveBeenCalledWith(
      'main',
      expect.objectContaining({
        name: 'Custom',
        shelf_section: 'archive',
        production_date: { ...row.production_date, display_text: null },
      }),
      expect.any(String),
    );
    expect(api.createUploadIntent).toHaveBeenCalledTimes(2);
    const alert = root.querySelector<HTMLElement>('fieldset .shelf-error')!;
    expect(alert.textContent).toContain('model is saved');
    expect(document.activeElement).toBe(alert);
    const scroll = vi.fn();
    alert.scrollIntoView = scroll;
    vi.stubGlobal('innerWidth', window.innerWidth + 400);
    window.dispatchEvent(new Event('resize'));
    await vi.waitFor(() => expect(scroll).toHaveBeenCalledWith({ block: 'center' }));

    // A height-only resize or moving on to another field must not restore the old alert.
    window.dispatchEvent(new Event('resize'));
    await new Promise(requestAnimationFrame);
    expect(scroll).toHaveBeenCalledTimes(1);
    const name = root.querySelector<HTMLInputElement>('#shelf-name')!;
    name.focus();
    vi.stubGlobal('innerWidth', window.innerWidth - 400);
    window.dispatchEvent(new Event('resize'));
    await new Promise(requestAnimationFrame);
    expect(document.activeElement).toBe(name);
    expect(scroll).toHaveBeenCalledTimes(1);
  });
});

describe('Profile visibility on a personal model', () => {
  it('labels the next action, keeps the exchange option and lets Escape dismiss the dialog', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: CollectionService, useValue: {} },
        { provide: PublicProfileService, useValue: {} },
        { provide: ExchangeService, useValue: { getOwnerState: () => of({ offered: false }) } },
      ],
    });
    const fixture = TestBed.createComponent(ListingControls);
    const root = fixture.nativeElement as HTMLElement;
    const row = { id: 'my-copy', catalogue_item_id: 'base' };
    fixture.componentRef.setInput('duplicate', true);
    fixture.componentRef.setInput('exchangeEnabled', true);
    fixture.componentRef.setInput('item', { ...row, visibility: 'private' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const trigger = root.querySelector<HTMLButtonElement>('button.visibility')!;
    expect(trigger.textContent?.trim()).toBe('Show on profile');
    expect(trigger.querySelectorAll('svg path')).toHaveLength(1);
    expect(trigger.nextElementSibling?.textContent?.trim()).toBe('Offer for exchange');
    fixture.componentRef.setInput('item', { ...row, visibility: 'public' });
    fixture.detectChanges();
    expect(trigger.textContent?.trim()).toBe('Hide from profile');
    expect(trigger.querySelectorAll('svg path')).toHaveLength(2);
    const dialog = root.querySelector('dialog')!;
    expect(dialog.dispatchEvent(new Event('cancel', { cancelable: true }))).toBe(true);
  });
});
