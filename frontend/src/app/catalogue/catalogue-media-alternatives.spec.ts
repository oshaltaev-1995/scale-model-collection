import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CatalogueIllustrationMediaHistoryEntry } from '../core/catalogue-media.service';
import { CatalogueMediaAlternatives } from './catalogue-media-alternatives';

describe('CatalogueMediaAlternatives', () => {
  let fixture: ComponentFixture<CatalogueMediaAlternatives>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaAlternatives],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueMediaAlternatives);
  });

  it('keeps an unavailable candidate readable and selectable without retrying its broken URL', () => {
    const entry = {
      id: 'candidate-a',
      source: 'catalogue_media',
      status: 'approved',
      url: '/protected/thumbnail-a',
    } as CatalogueIllustrationMediaHistoryEntry;
    fixture.componentRef.setInput('entries', [entry]);
    fixture.componentRef.setInput('owner', true);
    fixture.detectChanges();
    fixture.nativeElement.querySelector('img').dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Preview unavailable');
    expect(fixture.nativeElement.querySelector('article > p').textContent).toBe('Approved');
    expect(fixture.nativeElement.textContent).toContain('Select this candidate');
    fixture.componentRef.setInput('entries', [{ ...entry, url: '/protected/thumbnail-b' }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img').getAttribute('src')).toBe(
      '/protected/thumbnail-b',
    );
  });
});
