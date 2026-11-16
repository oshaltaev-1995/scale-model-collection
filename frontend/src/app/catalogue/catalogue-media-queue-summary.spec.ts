import { TestBed } from '@angular/core/testing';

import { CatalogueMediaQueueSummary } from './catalogue-media-queue-summary';

describe('CatalogueMediaQueueSummary', () => {
  it.each([
    [0, '0 models in this view'],
    [1, '1 model in this view'],
    [2, '2 models in this view'],
  ])('uses the right result label for %s', (total, label) => {
    const fixture = TestBed.createComponent(CatalogueMediaQueueSummary);
    fixture.componentRef.setInput('counts', {
      total,
      suitable: 0,
      requires_review: 0,
      replacement_required: 0,
      no_image: 0,
      published: 0,
    });
    fixture.componentRef.setInput('total', total);
    fixture.detectChanges();

    const scope = (fixture.nativeElement as HTMLElement).querySelector('.readiness-scope');
    expect(scope?.textContent?.replace(/\s+/gu, ' ').trim()).toBe(label);
  });
});
