import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { vi } from 'vitest';
import {
  CatalogueItemPage,
  CataloguePrimaryImage,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueGalleryImage } from './catalogue-gallery-image';

describe('CatalogueGalleryImage discovery grants', () => {
  it('keeps the clean illustration on the tile and releases browser actions when replaced by a photo', () => {
    TestBed.configureTestingModule({
      providers: [{ provide: CatalogueService, useValue: {} }],
    });
    const fixture = TestBed.createComponent(CatalogueGalleryImage);
    fixture.componentRef.setInput('itemId', 'model');
    fixture.componentRef.setInput('query', {});
    for (const content_kind of ['prototype_illustration', 'photograph']) {
      const url = '/' + content_kind + '.webp';
      fixture.componentRef.setInput('initialImage', { content_kind, url, zoom_url: '/zoom.webp' });
      fixture.detectChanges();
      const img = fixture.nativeElement.querySelector('img') as HTMLImageElement;
      expect(img.getAttribute('src')).toBe(url);
      const event = new Event('contextmenu', { cancelable: true, bubbles: true });
      img.dispatchEvent(event);
      expect(event.defaultPrevented).toBe(content_kind === 'prototype_illustration');
    }
    fixture.destroy();
  });

  it('renews late curated models through their own feed and coalesces concurrent expired URLs', () => {
    const listItems = vi.fn();
    const response = new Subject<CatalogueItemPage>();
    const refresh = vi.fn(() => response.asObservable());
    TestBed.configureTestingModule({
      imports: [CatalogueGalleryImage],
      providers: [{ provide: CatalogueService, useValue: { listItems } }],
    });
    const query = {};
    const initial = {
      url: '/expired.webp',
      alt_text: 'Popular model',
      width: 960,
      height: 640,
    } as CataloguePrimaryImage;
    const figures: ComponentFixture<CatalogueGalleryImage>[] = [
      'popular-model-19',
      'popular-model-20',
    ].map((id) => {
      const figure = TestBed.createComponent(CatalogueGalleryImage);
      figure.componentRef.setInput('itemId', id);
      figure.componentRef.setInput('query', query);
      figure.componentRef.setInput('initialImage', initial);
      figure.componentRef.setInput('refreshItems', refresh);
      figure.detectChanges();
      figure.nativeElement.querySelector('img').dispatchEvent(new Event('error'));
      figure.detectChanges();
      return figure;
    });
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(listItems).not.toHaveBeenCalled();
    response.next({
      items: ['popular-model-19', 'popular-model-20'].map((id) => ({
        id,
        primary_image: { ...initial, url: `/renewed-${id}.webp` },
      })),
      page: 1,
      page_size: 2,
      total: 2,
    } as CatalogueItemPage);
    response.complete();
    figures.forEach((figure, index) => {
      figure.detectChanges();
      expect(figure.nativeElement.querySelector('img')?.getAttribute('src')).toBe(
        `/renewed-popular-model-${19 + index}.webp`,
      );
      figure.destroy();
    });
  });
});
