import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CatalogueSectionHeader } from './catalogue-section-header';

describe('CatalogueSectionHeader', () => {
  let fixture: ComponentFixture<CatalogueSectionHeader>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [CatalogueSectionHeader] }).compileComponents();
    fixture = TestBed.createComponent(CatalogueSectionHeader);
    fixture.componentRef.setInput('title', 'Manufacturer');
  });

  it('renders the supplied localized description once as ordinary text', () => {
    for (const text of [
      'Модели советской автомобильной техники.',
      'Models of Soviet road vehicles.',
    ]) {
      fixture.componentRef.setInput('details', `  ${text}  `);
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      const paragraphs = root.querySelectorAll('.taxonomy-description');
      expect(paragraphs).toHaveLength(1);
      expect(paragraphs[0].textContent).toBe(text);
      expect(root.querySelector('app-info-disclosure')).toBeNull();
      expect(root.querySelector('button')).toBeNull();
    }
  });

  it('does not render a description or credit placeholder when content is absent', () => {
    fixture.componentRef.setInput('details', '  ');
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.taxonomy-description')).toBeNull();
    expect(root.querySelector('.logo-credit')).toBeNull();
    expect(root.querySelector('h1')?.textContent).toBe('Manufacturer');
  });

  it('keeps an existing logo attribution visible as a normal source link', () => {
    fixture.componentRef.setInput('logo', {
      logo_source_url: 'https://example.test/permission',
      logo_attribution: 'Artwork source',
    });
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const link = root.querySelector('.logo-credit a') as HTMLAnchorElement;
    expect(link.getAttribute('href')).toBe('https://example.test/permission');
    expect(link.textContent?.trim()).toBe('Artwork source');
    expect(link.rel).toBe('noopener noreferrer');
    expect(root.querySelector('.taxonomy-description')).toBeNull();
    expect(root.querySelector('app-info-disclosure')).toBeNull();
  });
});
