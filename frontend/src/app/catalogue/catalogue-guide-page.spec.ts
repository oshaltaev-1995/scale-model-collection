import { LOCALE_ID, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueService } from '../core/catalogue.service';
import { notesFor } from './catalogue-guide-notes';
import { CatalogueGuidePage } from './catalogue-guide-page';
import { Packaging, packagingFor } from './catalogue-packaging-data';
import { saratovPackagingIds } from './catalogue-packaging-series';

describe('CatalogueGuidePage', () => {
  function render({
    admin = false,
    locale = 'ru',
    id = 'm408',
    offlineGuide = false,
    packaging,
  }: {
    admin?: boolean;
    locale?: string;
    id?: string;
    offlineGuide?: boolean;
    packaging?: Packaging;
  } = {}) {
    const record = {
      id,
      name: 'Moskvich',
      editorial_state: 'published',
      lock_version: 12,
      description_ru: 'Текст',
      description_en: null,
    };
    const authoring = {
      get: vi.fn(() => of(record)),
      update: vi
        .fn()
        .mockReturnValue(of({ ...record, description_ru: 'Обновлено', description_en: 'Revised' })),
      errorMessage: () => 'Edit conflict',
    };
    TestBed.configureTestingModule({
      imports: [CatalogueGuidePage],
      providers: [
        provideRouter([]),
        { provide: LOCALE_ID, useValue: locale },
        {
          provide: AuthService,
          useValue: { user: signal({ is_owner_admin: admin }), ensureInitialized: () => of(null) },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: of(convertToParamMap({ catalogueItemId: record.id })),
            queryParamMap: of(convertToParamMap({})),
            snapshot: { data: { offlineGuide } },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem: () =>
              of({
                id: record.id,
                name: record.name,
                packaging,
                guide: { number: 'A1', description: 'Default', generations: [] },
              }),
          },
        },
        { provide: CatalogueAuthoringService, useValue: authoring },
      ],
    });
    const fixture = TestBed.createComponent(CatalogueGuidePage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    function click(selector: string) {
      root.querySelector<HTMLButtonElement>(selector)!.click();
      fixture.detectChanges();
    }
    function fill(value: string) {
      const field = root.querySelector('textarea')!;
      field.value = value;
      field.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    }
    return { fixture, root, record, authoring, click, fill };
  }

  it('shows the downloaded edition even on a model not known to the web bundle', () => {
    const packaging = packagingFor('b5cab3c2-412e-460e-accf-e8378aa629f2', false)!;
    packaging.title = 'Updated packaging';
    const { root } = render({ offlineGuide: true, packaging, id: 'new-model' });
    expect(root.querySelector('#packaging-title')?.textContent).toBe('Updated packaging');
    expect(root.querySelector('.pencil')).toBeNull();
  });

  it('does not request web images when the installed catalogue predates packaging', () => {
    const { root } = render({ offlineGuide: true, id: 'b5cab3c2-412e-460e-accf-e8378aa629f2' });
    expect(root.querySelector('.guide-hero')).not.toBeNull();
    expect(root.querySelector('app-catalogue-packaging')).toBeNull();
  });

  it('has no writing controls for a regular visitor', () => {
    const { root, authoring } = render();
    expect(root.querySelector('#packaging')).toBeNull();
    expect(root.querySelector('.pencil')).toBeNull();
    expect(root.querySelector<HTMLDetailsElement>('.finish-guide')?.open).toBe(false);
    expect(root.querySelector('.finish-guide')?.textContent).toContain('silver paint');
    expect(authoring.get).not.toHaveBeenCalled();
  });

  it('switches both winter views without changing another box or the model', () => {
    const { root, click, authoring } = render({ id: 'b5cab3c2-412e-460e-accf-e8378aa629f2' });
    const chapter = root.querySelector('#packaging')!;
    expect(chapter.querySelector('h2')?.textContent).toBe('Варианты упаковки');
    expect(root.querySelector('.chapter:last-child')?.textContent?.trim()).toBe(
      'Варианты упаковки',
    );
    const views = () =>
      Array.from(chapter.querySelectorAll('img'), (el) => el.getAttribute('src')?.split('/').pop());
    const prior = views();
    expect(prior).toHaveLength(20);
    const blister = prior.indexOf('elers-window.webp');
    expect(blister).toBeGreaterThan(0);
    expect(prior[blister + 1]).toBe('elers-art.webp');
    expect(prior.slice(0, 6)).toEqual([
      'early-408-art.webp',
      'early-408-window.webp',
      'six-art.webp',
      'six-408-window.webp',
      '408-yellow-art.webp',
      '408-yellow-window.webp',
    ]);
    click('.options button:nth-child(2)');
    const expected = [...prior];
    expected.splice(4, 2, '408-orange-art.webp', '408-orange-window.webp');
    expect(views()).toEqual(expected);
    click('.options button:last-child');
    expect(views().slice(4, 6)).toEqual(['408-red-art.webp', '408-red-window.webp']);
    expect(authoring.update).not.toHaveBeenCalled();
  });

  it('uses the 412 markings and shares later artwork in English', () => {
    const { root, click, fixture } = render({
      locale: 'en',
      id: '3aed2932-abcf-4024-9c92-7ea9457eac96',
    });
    const chapter = root.querySelector('#packaging')!;
    expect(chapter.querySelector('h2')?.textContent).toBe('Packaging variants');
    expect(chapter.querySelector('.options')).toBeNull();
    expect(chapter.querySelector('img[src$="six-412-window.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src$="412-red-art.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src$="rainbow-art.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src*="408-"]')).toBeNull();
    click('.switch button:last-child');
    expect(chapter.querySelector('.view.active img')?.getAttribute('src')).toContain(
      'early-412-window.webp',
    );
    expect(chapter.querySelectorAll('.pair:not(.single) .view.active:last-child')).toHaveLength(1);
    const blister = chapter.querySelector('img[src$="elers-window.webp"]')!.closest('section')!;
    expect(blister.querySelector('.view.active img')?.getAttribute('src')).toContain(
      'elers-window',
    );
    blister.querySelector<HTMLButtonElement>('.switch button:last-child')!.click();
    // The early box must keep its own selected face when the blister turns.
    fixture.detectChanges();
    expect(blister.querySelector('.view.active img')?.getAttribute('src')).toContain('elers-art');
    expect(chapter.querySelector('.view.active img')?.getAttribute('src')).toContain(
      'early-412-window',
    );
  });

  it('covers both languages for every additional Saratov guide with the same illustrations', () => {
    const ids = Object.values(saratovPackagingIds);
    expect(new Set(ids).size).toBe(61);
    expect(ids).toContain(saratovPackagingIds.izh24);
    expect(new Set(ids).size).toBe(ids.length);
    for (const ru of [true, false]) {
      const large = packagingFor(saratovPackagingIds.v2108_24, ru)!.editions;
      expect(large).toHaveLength(1);
      expect(large[0].windowFirst).toBe(true);
      expect(large[0].variants[0]).toMatchObject({
        art: 'assets/saratov/packaging/sputnik-24-art.webp',
        window: 'assets/saratov/packaging/sputnik-24-window.webp',
      });
      expect(JSON.stringify(packagingFor(saratovPackagingIds.v2108, ru))).not.toContain(
        'sputnik-24',
      );
    }
    for (const id of ids) {
      const ru = packagingFor(id, true)!;
      const en = packagingFor(id, false)!;
      expect(ru.editions.length).toBeGreaterThan(0);
      expect(ru.editions.length).toBe(en.editions.length);
      expect(Boolean(ru.closing)).toBe(Boolean(en.closing));
      ru.editions.forEach((box, i) => {
        const other = en.editions[i];
        expect(box.text).not.toEqual(other.text);
        expect(box.variants.length).toEqual(other.variants.length);
        box.variants.forEach(({ window, art }, j) => {
          expect(window || art).toMatch(/^assets\/saratov\/packaging\/[\w-]+\.webp$/);
          expect(other.variants[j]).toMatchObject({ window, art });
        });
      });
    }
    expect(packagingFor(undefined, true)).toBeNull();
  });

  it('separates the 31029 project from series production and counts modified bodies', () => {
    for (const russian of [true, false]) {
      const notes = notesFor(saratovPackagingIds.a38, russian).filter((n) =>
        n.text.includes('31029'),
      );
      expect(notes).toHaveLength(1);
      expect(notes[0].text).toMatch(/50 кузовов|50 bodies/);
      expect(notes[0].text).toMatch(/китов|kits/);
      expect(notes[0].text).not.toMatch(/30.*40|https?:|Юрченко|Yurchenko/i);
    }
  });

  it('keeps the correct punch mark when changing the 433 carton', () => {
    const { root, click } = render({ id: saratovPackagingIds.a5 });
    const images = () =>
      Array.from(root.querySelectorAll('#packaging section img'), (image) =>
        image.getAttribute('src')?.split('/').pop(),
      );
    const last = root.querySelector<HTMLButtonElement>('.options button:last-child')!;
    const before = images();
    click('#packaging section:nth-of-type(2) .switch button:last-child');
    click('.options button:last-child');
    expect(last.getAttribute('aria-pressed')).toBe('true');
    expect(
      root.querySelector('#packaging section:nth-of-type(2) .active img')?.getAttribute('src'),
    ).toContain('433-red-window');
    expect(images().slice(0, 2)).toEqual(['six-art.webp', 'six-433-window.webp']);
    expect(images().slice(2, 4)).not.toEqual(before.slice(2, 4));
    expect(images().slice(4)).toEqual(before.slice(4));
  });

  it('keeps the intermediate red Russian carton with the two Volgas in both locales', () => {
    const ids = {
      ...saratovPackagingIds,
      a1: 'b5cab3c2-412e-460e-accf-e8378aa629f2',
      a2: '3aed2932-abcf-4024-9c92-7ea9457eac96',
    };
    for (const [key, id] of Object.entries(ids)) {
      for (const ru of [true, false]) {
        const { editions, closing } = packagingFor(id, ru)!;
        const text = [...editions.map((e) => e.title + ' ' + e.text), closing].join(' ');
        const volga = key === 'a13' || key === 'a14';
        expect(/Автомобили России|Cars of Russia/.test(text)).toBe(volga);
        expect(
          editions.some((e) => e.variants.some((v) => v.window.endsWith('volga-ru-window.webp'))),
        ).toBe(volga);
        if (
          ['a1', 'a2', 'a3', 'a9', 'a11', 'a15', 'a18', 'a25', 'a27', 'a39', 'a40'].includes(key)
        ) {
          expect(closing).toMatch(
            ru ? /бел[а-я]+ коробк[а-я]* «Агата»/ : /Agat’s standard white carton/,
          );
        }
        if (key === 'a1') expect(text).not.toMatch(/[АA]10|январ[еёя]м? 1977|January 1977/);
      }
    }
  });

  it('keeps the selected side in view when comparing the two patrol designs', () => {
    const { root, click } = render({ id: saratovPackagingIds.a8 });
    const block = root.querySelector('#packaging section')!;
    expect(block.querySelectorAll('img')).toHaveLength(2);
    expect(block.querySelector('.active img')?.getAttribute('src')).toContain('patrol-ru-art');
    click('.switch button:last-child');
    expect(block.querySelector('.active img')?.getAttribute('src')).toContain('patrol-ru-window');
    click('.options button:last-child');
    expect(block.querySelector('.active img')?.getAttribute('src')).toContain('patrol-en-window');
    click('.switch button:first-child');
    expect(block.querySelector('.active img')?.getAttribute('src')).toContain('patrol-en-art');
    click('.options button:first-child');
    expect(block.querySelector('.active img')?.getAttribute('src')).toContain('patrol-ru-art');
  });

  it('keeps the ELERS blister off the Volga pages despite the printed name', () => {
    const ids = {
      ...saratovPackagingIds,
      a1: 'b5cab3c2-412e-460e-accf-e8378aa629f2',
      a2: '3aed2932-abcf-4024-9c92-7ea9457eac96',
    };
    for (const [key, id] of Object.entries(ids)) {
      for (const ru of [true, false]) {
        const { editions } = packagingFor(id, ru)!;
        const boxes = editions.flatMap((e) => e.variants);
        const blister = boxes.filter((v) => v.window.endsWith('elers-window.webp'));
        const shared = ['a1', 'a2', 'a3', 'a4', 'a5', 'a6', 'a8', 'a9', 'a11'].includes(key);
        const withBlister = shared || key === 'a19';
        expect(blister).toHaveLength(withBlister ? 1 : 0);
        if (key === 'a19') {
          expect(editions[0].period).toContain('1981');
          expect(editions[0].text).toContain(ru ? 'комплектность' : 'original');
        }
        if (withBlister) {
          expect(blister[0].art).toBe('assets/saratov/packaging/elers-art.webp');
          expect(editions.find((e) => e.variants.includes(blister[0]))?.windowFirst).toBe(true);
        }
        const anniversary = boxes.find((v) => v.art.endsWith('jubilee-art.webp'));
        expect(Boolean(anniversary)).toBe(shared || key === 'a10');
        if (anniversary) expect(anniversary.window).toContain('jubilee-window');
      }
    }
  });

  it('shares the wide RAF tray window and keeps the later carton with the 2203', () => {
    const early = packagingFor(saratovPackagingIds.a18, true)!;
    const olympic = packagingFor(saratovPackagingIds.a21, true)!;
    for (const page of [early, olympic]) {
      expect(page.editions[0].variants[0]).toMatchObject({
        art: 'assets/saratov/packaging/raf-tray-art.webp',
        window: 'assets/saratov/packaging/raf-tray-window.webp',
      });
    }
    expect(early.editions[1].variants.map((v) => v.window.split('/').pop())).toEqual([
      'raf-bottom-early-window.webp',
      'raf-bottom-window.webp',
    ]);
    expect(early.editions[1].windowCaption).toContain('Основание');
    expect(early.editions[2].variants[0].art).toContain('raf-art');
    expect(olympic.editions[1].text).toContain('будут обеспечивать');
    expect(olympic.editions[1].variants).toHaveLength(1);
    expect(olympic.editions[1].variants[0].window).toBe(early.editions[1].variants[0].window);
    expect(olympic.editions).toHaveLength(2);
    for (const russian of [true, false]) {
      const pack = packagingFor(saratovPackagingIds.a21, russian)!;
      expect(pack.markings?.examples.join(' ')).toMatch(/СЕНТЯБРЬ\s+82/);
      const content = JSON.stringify(pack.editions);
      expect(content).not.toMatch(
        /обеспечивали|raf-bottom-window|сентябр|September|09[./-](19)?80/i,
      );
    }
    expect(olympic.editions[0].text).toContain('134Д-ОЛ');
  });

  it('opens the 2110 guide with the marbled box and keeps both silver fronts separate', () => {
    for (const russian of [true, false]) {
      const { editions } = packagingFor(saratovPackagingIds.v2110, russian)!;
      expect(editions[0].variants[0].art).toContain('marble-2110-art.webp');
      expect(editions[0].variants[0].window).toContain('marble-2110-window.webp');
      expect(editions[1].variants.map((v) => v.window.split('/').pop())).toEqual([
        'marble-plum-window.webp',
        'marble-slate-window.webp',
      ]);
      expect(editions[2].variants.map((v) => v.window.split('/').pop())).toEqual([
        'silver-2110-window.webp',
        'dealer-2110-window.webp',
      ]);
      expect(editions[2].variants.every((v) => !!v.label)).toBe(true);
      expect(editions[2].variants.map((v) => v.art)).toEqual([
        '',
        'assets/saratov/packaging/dealer-2110-art.webp',
      ]);
    }
  });

  it('keeps the window visible when switching between the two silver 2110 cartons', () => {
    const { root, click } = render({ id: saratovPackagingIds.v2110 });
    const row = '#packaging section:nth-of-type(3)';
    const active = () => root.querySelector(row + ' .view.active img')?.getAttribute('src');
    expect(active()).toContain('silver-2110-window');
    click(row + ' .options button:last-child');
    expect(active()).toContain('dealer-2110-window');
    click(row + ' .switch button:last-child');
    expect(active()).toContain('dealer-2110-art');
    click(row + ' .options button:first-child');
    expect(active()).toContain('silver-2110-window');
    expect(root.querySelector(row + ' .switch')).toBeNull();
  });

  it('pairs dated Skif cartons and preserves the exact scope of the extra views', () => {
    for (const russian of [true, false]) {
      const guide = (key: keyof typeof saratovPackagingIds) =>
        packagingFor(saratovPackagingIds[key], russian)!.editions;
      for (const key of ['a20', 'skif'] as const) {
        const skif = guide(key).find((ed) =>
          ed.variants.some((v) => v.window.endsWith('/skif-window.webp')),
        )!;
        expect(skif.text).toContain('1991');
        expect(skif.text).toContain('1992');
        expect(skif.variants.map((v) => v.art.split('/').pop())).toEqual([
          'skif-art.webp',
          'skif-ru-art.webp',
        ]);
      }
      for (const key of ['v2110', 'v2112'] as const) {
        const box = guide(key).find((ed) =>
          ed.variants.some((v) => v.window.endsWith('/lada-case-window.webp')),
        )!;
        expect(box.variants.map((v) => v.art.split('/').pop())).toEqual([
          'lada-case-art.webp',
          'lada-sleeve-art.webp',
          'lada-spec-list-art.webp',
        ]);
        expect(box.variants[0].artCaption).not.toEqual(box.variants[2].artCaption);
      }
      expect(guide('dnepr2')[0].variants.map((v) => !!v.art)).toEqual([true, false]);
      expect(
        guide('a18').some((ed) => ed.variants.some((v) => v.art.endsWith('/raf-escort-art.webp'))),
      ).toBe(true);
      expect(JSON.stringify(guide('a21'))).not.toContain('raf-escort');
      expect(
        guide('a36').find((ed) => ed.variants[0]?.window.endsWith('/rb-red-window.webp'))!
          .variants[0].art,
      ).toBe('');
    }
  });

  it('keeps the two Russo-Balt lists with their respective body styles', () => {
    for (const key of ['a22', 'a32', 'a35', 'a36', 'a37'] as const) {
      const triple = ['a22', 'a32', 'a37'].includes(key);
      const data = packagingFor(saratovPackagingIds[key], true)!;
      const files = data.editions
        .flatMap((e) => e.variants.flatMap((v) => [v.art, v.window]))
        .join(' ');
      expect(files).toContain(triple ? 'rb-blue-list-window' : 'rb-brown-list-window');
      expect(files).not.toContain(triple ? 'rb-brown' : 'rb-blue');
      if (!triple) expect(files).toContain('rb-brown-ru-art');
      if (key === 'a32') {
        expect(data.editions[0].variants[0].window).toContain('rb-limousine-window');
        expect(data.editions[0].text).toContain('ОТК 890');
        expect(data.editions[0].text).toContain('Даты выпуска на ней нет');
        expect(data.editions[2].text).toMatch(/С24\/40.*С24\/35/);
      }
    }
  });

  it.each([
    ['a32', 'rb-limousine-window.webp'],
    ['a23', 'escort-kit-window.webp'],
  ] as const)('shows the outside first on the %s display', (key, file) => {
    const { root } = render({ id: saratovPackagingIds[key] });
    expect(root.querySelector('#packaging .view.active img[src$="' + file + '"]')).toBeTruthy();
  });

  it('switches the country on the brown carton without replacing its window', () => {
    const { root, click } = render({ id: saratovPackagingIds.a35 });
    const src = () =>
      Array.from(root.querySelectorAll('#packaging section:first-of-type img'), (img) =>
        img.getAttribute('src')?.split('/').pop(),
      );
    expect(src()).toEqual(['rb-brown-art.webp', 'rb-brown-window.webp']);
    click('.options button:last-child');
    expect(src()).toEqual(['rb-brown-ru-art.webp', 'rb-brown-window.webp']);
  });

  it('shows three Russian colours on the civilian Volgas and slotted inserts on the service cars', () => {
    for (const key of ['a13', 'a14', 'a24', 'a26'] as const) {
      const editions = packagingFor(saratovPackagingIds[key], true)!.editions;
      const section = editions.find((e) =>
        e.variants.some((v) => v.window.endsWith('volga-ru-window.webp')),
      );
      if (key === 'a13' || key === 'a14') {
        expect(section?.variants.map((v) => v.label)).toEqual([
          'Красная',
          'Синяя',
          'Сине-фиолетовая',
        ]);
        expect(section?.variants.every((v) => v.art && v.window)).toBe(true);
        expect(section?.variants[2].art).toMatch(/volga-ru-violet-art\.webp$/);
      } else {
        expect(section).toBeUndefined();
        expect(editions.flatMap((e) => e.variants.map((v) => v.window.split('/').pop()))).toEqual([
          'volga-slots-window.webp',
          'volga-slots-white-window.webp',
          'volga-slots-russia-window.webp',
        ]);
      }
    }
  });

  it('does not present a loose display case as factory packaging for GAZelles', () => {
    const editions = packagingFor(saratovPackagingIds.gaz2705, true)!.editions;
    expect(editions.flatMap((e) => e.variants.map((v) => v.window.split('/').pop()))).toEqual([
      'gazelle-window.webp',
    ]);
    expect(editions[0].text).toContain('увеличенная');
  });

  it('pairs both Gorky rear photographs with the same window', () => {
    const chapter = packagingFor(saratovPackagingIds.a38, true)!.editions.at(-1)!;
    expect(chapter.variants.map((v) => v.art.split('/').pop())).toEqual([
      'gorky-yellow-art.webp',
      'gorky-blue-art.webp',
    ]);
    expect(chapter.variants.every((v) => v.window.endsWith('gorky-yellow-window.webp'))).toBe(true);
  });

  it('shows the Bizon pickup and its separate trailer set', () => {
    const { root } = render({ id: saratovPackagingIds.bizon });
    const block = root.querySelector('#packaging')!;
    expect(block.textContent).toContain('ФВК-2302');
    expect(block.querySelector('img[src$="niva-russia-window.webp"]')).toBeTruthy();
    expect(block.querySelector('img[src$="bizon-set-art.webp"]')).toBeTruthy();
    expect(block.textContent).not.toContain('Радуг');
  });

  it.each(['ru', 'en'])('edits only the current %s description with the latest lock', (locale) => {
    const { root, record, authoring, click, fill, fixture } = render({ admin: true, locale });
    click('.pencil');
    expect(root.querySelector('textarea')!.value).toBe(locale === 'ru' ? 'Текст' : 'Default');
    fill('   ');
    expect(root.querySelector<HTMLButtonElement>('.save')!.disabled).toBe(true);
    const text = locale === 'ru' ? 'Обновлено' : 'Revised';
    fill(text);
    click('.save');
    expect(authoring.update).toHaveBeenCalledWith('items', record, {
      name: record.name,
      ['description_' + locale]: text,
    });
    expect(root.querySelector('.prose')?.textContent).toContain(text);
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
  });

  it('retains the draft on conflict and lets the owner cancel without writing again', async () => {
    const { root, authoring, click, fill, fixture } = render({ admin: true });
    authoring.update.mockReturnValue(throwError(() => new Error('conflict')));
    click('.pencil');
    fill('My changes');
    click('.save');
    expect(root.querySelector('[role=alert]')?.textContent).toContain('Edit conflict');
    expect(root.querySelector('textarea')!.value).toBe('My changes');
    const pending = fixture.componentInstance.canDeactivate();
    fixture.detectChanges();
    click('[data-dialog-initial-focus]');
    expect(await pending).toBe(false);
    click('.cancel');
    expect(root.querySelector('.prose')?.textContent).toContain('Default');
    expect(authoring.update).toHaveBeenCalledTimes(1);
  });
});
