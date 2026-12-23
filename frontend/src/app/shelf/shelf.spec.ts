import { TransferService } from '../core/transfer.service';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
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
import { GarageAction, modelSnapshot } from './garage-action';
import { ShelfModelPage } from './shelf-model-page';
import { sectionOf, shelfSection } from './shelf-sections';
import { groupShelf, ShelfPage } from './shelf-page';
import { photoType, uploadPersonalPhoto } from './shelf-photo';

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
    expect(api.shelf).toHaveBeenCalledWith(
      1,
      48,
      'collection',
      { q: '434', manufacturer: 'Agat', sort: 'article' },
      true,
    );
    params.next(convertToParamMap({ section: 'trash' }));
    fixture.detectChanges();
    expect(root.querySelector('app-shelf-pdf, .shelf-hero a, .model')).toBeNull();
    expect(root.querySelector('time')?.dateTime).toBe(recovery.purge_after);
    root.querySelector<HTMLButtonElement>('app-shelf-trash button')!.click();
    fixture.detectChanges();
    expect(api.restoreItem).toHaveBeenCalledWith({ id: 'one', ...recovery });
    expect(root.querySelector('.restored a')?.getAttribute('href')).toContain('section=duplicates');
    expect(root.querySelector('.empty')?.textContent).toContain('Trash is empty');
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
      expect(href('.shelf-hero .light')).toContain('shelf=' + section);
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
      model_numbers: [{ code: 'A1' }],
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
    expect(
      modelSnapshot({
        ...base,
        catalogue_section: { key: 'saratov-lineage', display_name: 'Historical lineage' },
      }).model_manufacturer,
    ).toBe('Saratov line');
    expect(copy).toMatchObject({
      catalogue_item_id: 'a',
      name: '408',
      model_manufacturer: 'Maker',
      model_number: 'A2',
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
    const api = { createPersonalModel: vi.fn(() => throwError(() => ({ status: 503 }))) };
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
    dialog.querySelectorAll<HTMLButtonElement>('app-shelf-picker button')[1].click();
    fixture.detectChanges();
    await fixture.whenStable();
    const price = dialog.querySelector<HTMLInputElement>('.money input')!;
    price.value = '1450,25';
    price.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    dialog.querySelector<HTMLButtonElement>('button.accent')!.click();
    fixture.detectChanges();
    dialog.querySelector<HTMLButtonElement>('button.shelf-button')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(catalogue.listOwnedCopies).toHaveBeenCalledTimes(2);
    expect(api.createPersonalModel).toHaveBeenCalledTimes(1);
    expect(dialog.querySelector('a')?.getAttribute('href')).toBe(
      '/collections/models/already-saved',
    );
    expect(dialog.querySelector('details')?.open).toBe(true);
    expect(dialog.querySelector<HTMLInputElement>('.money input')!.value).toBe('1450,25');
    expect(dialog.querySelector('button.accent')?.textContent).toContain('Add to duplicates');
    fixture.destroy();
  });
  it('keeps the garage dialog outside moving cards and checks ownership before adding a copy', () => {
    const catalogue = { listOwnedCopies: vi.fn(() => of({ items: [{ id: 'copy' }] })) };
    const api = { createPersonalModel: vi.fn(() => of({ id: 'second' })) };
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
    fixture.componentInstance.addedToCollection.subscribe(refresh);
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
    dialog.querySelectorAll<HTMLButtonElement>('app-shelf-picker button')[2].click();
    fixture.detectChanges();
    dialog.querySelector<HTMLButtonElement>('button.accent')!.click();
    fixture.detectChanges();
    expect(api.createPersonalModel).toHaveBeenCalledWith(
      'main',
      expect.objectContaining({ catalogue_item_id: 'cat', shelf_section: 'archive' }),
    );
    expect(dialog.querySelector('a')?.getAttribute('href')).toBe('/collections/models/second');
    dialog.close = () => {
      dialog.open = false;
    };
    dialog.querySelector<HTMLButtonElement>('.close-dialog')!.click();
    expect(refresh).not.toHaveBeenCalled();
    root.querySelector('button')!.click();
    fixture.detectChanges();
    dialog.querySelector<HTMLButtonElement>('button.accent')!.click();
    fixture.detectChanges();
    expect(refresh).not.toHaveBeenCalled();
    dialog.querySelector<HTMLButtonElement>('.close-dialog')!.click();
    expect(refresh).toHaveBeenCalledTimes(1);
    fixture.destroy();
    expect(dialog.isConnected).toBe(false);
  });
  it('only accepts photo formats and handles blank camera MIME types', () => {
    expect(photoType(new File(['x'], 'IMG.HEIC'))).toBe('image/heic');
    expect(photoType(new File(['x'], 'bad.jpg', { type: 'text/plain' }))).toBeUndefined();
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
    expect(root.querySelector('button.remove-model')).toBeTruthy();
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
    }
    expect(api.createPersonalModel).toHaveBeenCalledTimes(1);
    expect(api.createPersonalModel).toHaveBeenCalledWith(
      'main',
      expect.objectContaining({
        name: 'Custom',
        shelf_section: 'archive',
        production_date: { ...row.production_date, display_text: null },
      }),
    );
    expect(api.createUploadIntent).toHaveBeenCalledTimes(2);
    expect(root.querySelector('[role=alert]')?.textContent).toContain('model is saved');
  });
});
