import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { ThemeService } from '../core/theme.service';
import { CatalogueMediaPlaceholder } from './catalogue-media-placeholder';

describe('CatalogueMediaPlaceholder', () => {
  let fixture: ComponentFixture<CatalogueMediaPlaceholder>;
  const effective = signal<'light' | 'dark'>('light');

  beforeEach(() => {
    effective.set('light');
    fixture = TestBed.configureTestingModule({
      imports: [CatalogueMediaPlaceholder],
      providers: [{ provide: ThemeService, useValue: { effective } }],
    }).createComponent(CatalogueMediaPlaceholder);
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('renders an intentional accessible 4:3-ready branded fallback', () => {
    const root = fixture.nativeElement as HTMLElement;
    const placeholder = root.querySelector('[role="img"]');
    expect(placeholder?.getAttribute('aria-label')).toBe('No Catalogue image yet');
    expect(root.textContent).toContain('No Catalogue image yet');
    expect(root.querySelector('img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-wordmark-dark.svg',
    );
  });

  it('uses the approved light wordmark in dark theme', () => {
    effective.set('dark');
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('img')?.getAttribute('src')).toBe(
      'brand/oma-verstas-wordmark-light.svg',
    );
  });

  it.each([
    ['choose-colour', 'Choose a model colour'],
    ['loading', 'Loading image…'],
    ['error', "We couldn't load this image."],
  ] as const)(
    'announces the distinct %s state without claiming the image is missing',
    (state, copy) => {
      fixture.componentRef.setInput('variant', 'detail');
      fixture.componentRef.setInput('state', state);
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('[role=img]')?.getAttribute('aria-label')).toBe(copy);
      expect(root.querySelector('.placeholder-copy')?.textContent?.trim()).toBe(copy);
      expect(root.textContent).not.toContain('No Catalogue image yet');
    },
  );

  it('returns to the existing missing-image copy after a selection becomes exact', () => {
    fixture.componentRef.setInput('state', 'choose-colour');
    fixture.detectChanges();
    fixture.componentRef.setInput('state', 'missing');
    fixture.detectChanges();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.placeholder-copy')?.textContent,
    ).toBe('No Catalogue image yet');
  });
});
