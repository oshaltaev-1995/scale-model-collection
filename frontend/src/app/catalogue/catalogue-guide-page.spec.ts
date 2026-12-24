import { LOCALE_ID, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueGuidePage } from './catalogue-guide-page';

describe('CatalogueGuidePage', () => {
  function render({ admin = false, locale = 'ru', id = 'm408' } = {}) {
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
            snapshot: {},
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem: () =>
              of({
                id: record.id,
                name: record.name,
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
    expect(chapter.querySelector('h2')?.textContent).toBe('Упаковка');
    expect(root.querySelector('.chapter:last-child')?.textContent?.trim()).toBe('Упаковка');
    const views = () =>
      Array.from(chapter.querySelectorAll('img'), (el) => el.getAttribute('src')?.split('/').pop());
    const prior = views();
    expect(prior).toHaveLength(16);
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
    const { root, click } = render({ locale: 'en', id: '3aed2932-abcf-4024-9c92-7ea9457eac96' });
    const chapter = root.querySelector('#packaging')!;
    expect(chapter.querySelector('h2')?.textContent).toBe('Packaging');
    expect(chapter.querySelector('.options')).toBeNull();
    expect(chapter.querySelector('img[src$="six-412-window.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src$="412-red-art.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src$="rainbow-art.webp"]')).toBeTruthy();
    expect(chapter.querySelector('img[src*="408-"]')).toBeNull();
    click('.switch button:last-child');
    expect(chapter.querySelector('.view.active img')?.getAttribute('src')).toContain(
      'early-412-window.webp',
    );
    expect(chapter.querySelectorAll('.view.active:last-child')).toHaveLength(1);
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
