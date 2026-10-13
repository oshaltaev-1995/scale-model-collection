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
    expect(placeholder?.getAttribute('aria-label')).toBe('Catalogue image under review');
    expect(root.textContent).toContain('Catalogue image under review');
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
});
