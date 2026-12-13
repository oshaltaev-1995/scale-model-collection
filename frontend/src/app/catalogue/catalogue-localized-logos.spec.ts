import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CatalogueLogoService, CatalogueLogoTargetDetail } from '../core/catalogue-logo.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueLocalizedLogos } from './catalogue-localized-logos';
import { CatalogueLogoPage } from './catalogue-logo-page';

const TARGET = { kind: 'manufacturer' as const, key: 'maker-a' };

describe('CatalogueLocalizedLogos', () => {
  let fixture: ComponentFixture<CatalogueLocalizedLogos>;
  let api: { getTarget: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    api = {
      getTarget: vi.fn((kind, key, _cursor, locale) =>
        of({
          target: { kind, key, label: 'Maker', parent_label: null, editorial_state: 'published' },
          locale_scope: locale,
          active: null,
          cleared: false,
          history: [],
          history_next_cursor: null,
          latest_operation: null,
        } satisfies CatalogueLogoTargetDetail),
      ),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueLocalizedLogos],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: signal({ is_owner_admin: true }) } },
        { provide: CatalogueLogoService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            getManufacturer: vi.fn((_key, locale) =>
              of({ manufacturer: { logo_url: `/${locale}.webp` } }),
            ),
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueLocalizedLogos);
    fixture.componentRef.setInput('target', TARGET);
    fixture.componentRef.setInput('authorName', 'Mila');
    fixture.detectChanges();
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(fixture.nativeElement.querySelectorAll('.current-stage img')).toHaveLength(2);
    });
  });

  afterEach(() => TestBed.resetTestingModule());

  it('renders RU then EN with independent exact-language reads and unique controls', () => {
    const root = fixture.nativeElement as HTMLElement;
    const editors = fixture.debugElement.queryAll(By.directive(CatalogueLogoPage));
    expect(editors.map((editor) => editor.componentInstance.embeddedLocale)).toEqual(['ru', 'en']);
    expect(api.getTarget).toHaveBeenCalledWith(TARGET.kind, TARGET.key, undefined, 'ru');
    expect(api.getTarget).toHaveBeenCalledWith(TARGET.kind, TARGET.key, undefined, 'en');
    expect(
      [...root.querySelectorAll<HTMLImageElement>('.current-stage img')].map((image) =>
        image.getAttribute('src'),
      ),
    ).toEqual(['/ru.webp', '/en.webp']);
    const ids = [...root.querySelectorAll('[id]')].map((element) => element.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(root.querySelectorAll('select[name=logoLocaleScope]')).toHaveLength(0);
    expect(root.querySelectorAll('.status-chip')).toHaveLength(0);
  });

  it('keeps metadata locked until both language operations finish', () => {
    const busy = vi.fn();
    fixture.componentInstance.busyChange.subscribe(busy);
    const editors = fixture.debugElement.queryAll(By.directive(CatalogueLogoPage));
    const ru = editors[0].componentInstance as CatalogueLogoPage;
    const en = editors[1].componentInstance as CatalogueLogoPage;
    ru.busyChange.emit(true);
    en.busyChange.emit(true);
    ru.busyChange.emit(false);
    expect(busy).toHaveBeenLastCalledWith(true);
    en.busyChange.emit(false);
    expect(busy).toHaveBeenLastCalledWith(false);
  });

  it('keeps navigation dirty while either language still has an unsaved replacement', () => {
    const dirty = vi.fn();
    fixture.componentInstance.dirtyChange.subscribe(dirty);
    const editors = fixture.debugElement.queryAll(By.directive(CatalogueLogoPage));
    const ru = editors[0].componentInstance as CatalogueLogoPage;
    const en = editors[1].componentInstance as CatalogueLogoPage;
    ru.dirtyChange.emit(true);
    en.dirtyChange.emit(true);
    ru.dirtyChange.emit(false);
    expect(dirty).toHaveBeenLastCalledWith(true);
    en.dirtyChange.emit(false);
    expect(dirty).toHaveBeenLastCalledWith(false);
  });
});
