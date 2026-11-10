import { TestBed } from '@angular/core/testing';

import { CatalogueIllustrationReviewItem } from '../core/catalogue-media.service';
import { CatalogueMediaReviewGrid } from './catalogue-media-review-grid';

describe('CatalogueMediaReviewGrid', () => {
  it('keeps a failed image readable and retries only when the supplied URL changes', () => {
    const fixture = TestBed.configureTestingModule({
      imports: [CatalogueMediaReviewGrid],
    }).createComponent(CatalogueMediaReviewGrid);
    const row = {
      id: 'model-a',
      name: 'Model A',
      manufacturer_name: 'Maker',
      candidate_thumbnail_url: '/missing-thumbnail',
      candidate_count: 1,
      candidate_source: 'manual_upload',
      image_state: 'needs_review',
      publication_state: 'unpublished',
      owner_action_required: true,
    } as CatalogueIllustrationReviewItem;
    fixture.componentRef.setInput('items', [row]);
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('img') as HTMLImageElement).dispatchEvent(
      new Event('error'),
    );
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Preview unavailable');
    expect(fixture.nativeElement.textContent).toContain('Model A');
    expect(fixture.nativeElement.querySelector('.open-item')).not.toBeNull();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')).toBeNull();

    fixture.componentRef.setInput('items', [{ ...row, candidate_thumbnail_url: '/new-thumbnail' }]);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('img')?.getAttribute('src')).toBe('/new-thumbnail');
    expect(fixture.nativeElement.textContent).not.toContain('Preview unavailable');
  });
});
