import { Component, input, output, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueCard } from '../catalogue/catalogue-card';
import { AuthService } from '../core/auth.service';
import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueDiscovery, DiscoveryService } from './discovery.service';
import { DiscoveryHomePage } from './home-page';

@Component({ selector: 'app-catalogue-card', template: '<span>{{ item().name }}</span>' })
class CatalogueCardStub {
  readonly item = input.required<CatalogueItemReference>();
  readonly query = input.required<CatalogueItemQuery>();
  readonly refreshItems = input<unknown>();
  readonly showSeries = input(true);
  readonly created = output<void>();
}

const catalogue: CatalogueDiscovery = {
  manufacturers: Array.from({ length: 7 }, (_, index) => ({
    id: `maker-${index}`,
    name: `Manufacturer ${index}`,
    display_name: index === 0 ? 'Localized manufacturer' : null,
    item_count: index === 6 ? 1 : index + 10,
    created_at: '',
    updated_at: '',
  })),
  popular_models: [],
  selection: 'curated',
};

const model: CatalogueItemReference = {
  id: 'model-a',
  name: 'GAZ-21',
  manufacturer: catalogue.manufacturers[0],
  brand: null,
  series: null,
  scale: null,
  article_number: null,
  issue_number: null,
  prototype_model: null,
  colour_name: null,
  release_date: null,
  created_at: '',
  updated_at: '',
  aliases: [],
};

describe('DiscoveryHomePage', () => {
  let fixture: ComponentFixture<DiscoveryHomePage>;
  let requests: Subject<CatalogueDiscovery>[];
  let getHome: ReturnType<typeof vi.fn>;
  let getManufacturer: ReturnType<typeof vi.fn>;
  const viewer = signal<{ id: string } | null>(null);

  beforeEach(async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({ matches: false })),
    );
    viewer.set(null);
    requests = [];
    getHome = vi.fn(() => {
      const request = new Subject<CatalogueDiscovery>();
      requests.push(request);
      return request.asObservable();
    });
    getManufacturer = vi.fn(() =>
      of({ manufacturer: { ...catalogue.manufacturers[0], logo_url: '/fresh-logo.webp' } }),
    );
    await TestBed.configureTestingModule({
      imports: [DiscoveryHomePage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: viewer } },
        { provide: DiscoveryService, useValue: { getHome } },
        { provide: CatalogueService, useValue: { getManufacturer } },
      ],
    })
      .overrideComponent(DiscoveryHomePage, {
        remove: { imports: [CatalogueCard] },
        add: { imports: [CatalogueCardStub] },
      })
      .compileComponents();
    fixture = TestBed.createComponent(DiscoveryHomePage);
    fixture.detectChanges();
  });

  afterEach(() => vi.unstubAllGlobals());

  function renderTrack(id: string): HTMLElement {
    requests[0].next({
      ...catalogue,
      popular_models: Array.from({ length: 3 }, (_, index) => ({ ...model, id: `model-${index}` })),
    });
    requests[0].complete();
    fixture.detectChanges();
    const track = fixture.nativeElement.querySelector(`#${id}`) as HTMLElement;
    Object.defineProperties(track, {
      clientWidth: { configurable: true, value: 400 },
      scrollWidth: { configurable: true, value: 1200 },
      scrollLeft: { configurable: true, writable: true, value: 0 },
    });
    track.scrollTo = vi.fn();
    return track;
  }

  it.each(['discovery-manufacturers', 'discovery-models'])(
    'wraps %s at both boundaries while preserving ordinary viewport steps',
    (id) => {
      const track = renderTrack(id);
      const previous = fixture.nativeElement.querySelector(
        `button.previous[aria-controls="${id}"]`,
      ) as HTMLButtonElement;
      const next = fixture.nativeElement.querySelector(
        `button.next[aria-controls="${id}"]`,
      ) as HTMLButtonElement;
      previous.click();
      expect(track.scrollTo).toHaveBeenLastCalledWith({ left: 800, behavior: 'smooth' });
      track.scrollLeft = 799.75;
      next.click();
      expect(track.scrollTo).toHaveBeenLastCalledWith({ left: 0, behavior: 'smooth' });
      track.scrollLeft = 300;
      next.click();
      expect(track.scrollTo).toHaveBeenLastCalledWith({ left: 700, behavior: 'smooth' });
      track.scrollLeft = 500;
      previous.click();
      expect(track.scrollTo).toHaveBeenLastCalledWith({ left: 100, behavior: 'smooth' });
    },
  );

  it.each(['discovery-manufacturers', 'discovery-models'])(
    'uses reduced-motion scrolling for %s without waiting for animation timers',
    (id) => {
      vi.stubGlobal(
        'matchMedia',
        vi.fn(() => ({ matches: true })),
      );
      const track = renderTrack(id);
      fixture.nativeElement.querySelector(`button.previous[aria-controls="${id}"]`).click();
      expect(track.scrollTo).toHaveBeenCalledExactlyOnceWith({ left: 800, behavior: 'auto' });
    },
  );

  it.each(['discovery-manufacturers', 'discovery-models'])(
    'does not move %s when its list fits or layout width is zero',
    (id) => {
      const track = renderTrack(id);
      Object.defineProperty(track, 'scrollWidth', { configurable: true, value: 400 });
      fixture.nativeElement.querySelector(`button.previous[aria-controls="${id}"]`).click();
      fixture.nativeElement.querySelector(`button.next[aria-controls="${id}"]`).click();
      Object.defineProperty(track, 'clientWidth', { configurable: true, value: 0 });
      fixture.nativeElement.querySelector(`button.next[aria-controls="${id}"]`).click();
      expect(track.scrollTo).not.toHaveBeenCalled();
    },
  );

  it('renders all 22 models supplied by discovery without a client-side twelve-card cutoff', () => {
    requests[0].next({
      ...catalogue,
      popular_models: Array.from({ length: 22 }, (_, index) => ({
        ...model,
        id: `model-${index}`,
      })),
    });
    requests[0].complete();
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelectorAll('#discovery-models app-catalogue-card'),
    ).toHaveLength(22);
  });

  it('keeps every published manufacturer available in the carousel with real API counts', () => {
    requests[0].next(catalogue);
    requests[0].complete();
    fixture.detectChanges();

    const cards: NodeListOf<HTMLAnchorElement> =
      fixture.nativeElement.querySelectorAll('.manufacturer-card');
    expect(cards.length).toBe(7);
    expect(cards[0].textContent).toContain('Localized manufacturer');
    expect(cards[0].textContent).toContain('10 models in catalogue');
    expect(cards[6].getAttribute('href')).toBe('/catalogue/manufacturers/maker-6');
    expect(cards[6].textContent).toContain('1 model in catalogue');
    expect(fixture.nativeElement.textContent).not.toContain('153 models');
  });

  it('keeps the introduction and support action available when discovery fails, and retries', () => {
    requests[0].error(new Error('unavailable'));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('h1')?.textContent).toBe('OMA VERSTAS');
    expect(fixture.nativeElement.querySelector('.hero-support')?.getAttribute('href')).toBe(
      '/support-project',
    );
    expect(fixture.nativeElement.querySelector('[role="alert"]')).not.toBeNull();
    fixture.nativeElement.querySelector('.discovery-error button').click();
    expect(getHome).toHaveBeenCalledTimes(2);

    requests[1].next(catalogue);
    requests[1].complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alert"]')).toBeNull();
    expect(fixture.nativeElement.querySelectorAll('.manufacturer-card').length).toBe(7);
  });

  it('clears the previous viewer projection and ignores its pending response after account changes', () => {
    viewer.set({ id: 'alice' });
    fixture.detectChanges();
    expect(requests.length).toBe(2);
    viewer.set({ id: 'bob' });
    fixture.detectChanges();
    expect(requests.length).toBe(3);

    requests[1].next(catalogue);
    requests[1].complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('.manufacturer-card').length).toBe(0);

    requests[2].next({ ...catalogue, manufacturers: [catalogue.manufacturers[6]] });
    requests[2].complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelectorAll('.manufacturer-card').length).toBe(1);
    expect(fixture.nativeElement.textContent).toContain('Manufacturer 6');
    expect(fixture.nativeElement.textContent).not.toContain('Localized manufacturer');
  });

  it('renews an expired lazy logo once and keeps a stable fallback if the new URL also fails', () => {
    requests[0].next({
      ...catalogue,
      manufacturers: [{ ...catalogue.manufacturers[0], logo_url: '/expired-logo.webp' }],
    });
    requests[0].complete();
    fixture.detectChanges();
    fixture.nativeElement
      .querySelector('.manufacturer-image img')
      .dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(getManufacturer).toHaveBeenCalledWith('maker-0');
    expect(
      fixture.nativeElement.querySelector('.manufacturer-image img')?.getAttribute('src'),
    ).toBe('/fresh-logo.webp');

    fixture.nativeElement
      .querySelector('.manufacturer-image img')
      .dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(getManufacturer).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelector('.manufacturer-image img')).toBeNull();
    expect(fixture.nativeElement.querySelector('.manufacturer-card')?.textContent).toContain(
      'Localized manufacturer',
    );
  });
  it('keeps grouped catalogues separate from manufacturer UUIDs and links to their public sections', () => {
    requests[0].next({
      ...catalogue,
      manufacturers: [],
      manufacturer_groups: [
        {
          key: 'deagostini',
          name: 'DeAgostini',
          item_count: 600,
          landing_manufacturer_id: 'deagostini-uuid',
        },
        { key: 'saratov-lineage', item_count: 89 },
        { key: 'nash-avtoprom', item_count: 505 },
      ],
    });
    requests[0].complete();
    fixture.detectChanges();
    const cards = [
      ...fixture.nativeElement.querySelectorAll('.manufacturer-card'),
    ] as HTMLAnchorElement[];
    expect(cards.map((card) => card.getAttribute('href'))).toEqual([
      '/catalogue/manufacturers/deagostini-uuid',
      '/catalogue/sections/saratov-lineage',
      '/catalogue/sections/nash-avtoprom',
    ]);
    expect(cards[1].textContent).toContain('Saratov line');
    expect(cards[2].textContent).toContain('505 models in catalogue');
  });
});
