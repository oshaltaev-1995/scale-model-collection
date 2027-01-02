import { Component, input, output, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { By } from '@angular/platform-browser';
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
import { LoopingCarousel } from '../ui/looping-carousel';

@Component({ selector: 'app-catalogue-card', template: '<span>{{ item().name }}</span>' })
class CatalogueCardStub {
  readonly item = input.required<CatalogueItemReference>();
  readonly query = input.required<CatalogueItemQuery>();
  readonly refreshItems = input<unknown>();
  readonly showSeries = input(true);
  readonly compactVehicleTitle = input(false);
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

  it('describes the catalogue and Favourites without promising a live personal collection', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('#discovery-makers-title')?.textContent).toBe('Manufacturers');
    expect(root.querySelector('.hero-description')?.textContent).not.toContain(
      'build your personal collection',
    );
    expect(root.querySelector('.hero-description')?.textContent).toContain(
      'save models to your favourites',
    );
    expect(root.querySelector('a[href^="/collections"], a[href^="/items"]')).toBeNull();
  });

  it('places the hand, support label and chevron immediately after the description', () => {
    const root = fixture.nativeElement as HTMLElement;
    const photo = root.querySelector<HTMLImageElement>('.hero-cars img');
    expect(photo?.getAttribute('src')).toBe('images/mila-home-hero.webp');
    expect(photo?.getAttribute('alt')).toBe('');
    expect(root.querySelector('.hero-cars')?.getAttribute('aria-hidden')).toBe('true');
    expect(root.querySelector('.hero-copy h1')).not.toBeNull();
    expect(root.querySelector('.hero-copy .hero-description')).not.toBeNull();
    const support = root.querySelector('.hero-copy .hero-description + .hero-support');
    expect(support?.getAttribute('href')).toBe('/support-project');
    expect(support?.querySelector('app-support-icon + span')?.textContent).toBe('Support us');
    expect(support?.querySelector('span + svg[aria-hidden="true"]')).not.toBeNull();
  });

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

  it.each(['discovery-manufacturers', 'discovery-models'])(
    'connects both arrows to the continuous controller for %s',
    (id) => {
      requests[0].next({ ...catalogue, popular_models: [model] });
      requests[0].complete();
      fixture.detectChanges();
      const track = fixture.debugElement
        .queryAll(By.directive(LoopingCarousel))
        .find((element) => element.nativeElement.id === id)!;
      const controller = track.injector.get(LoopingCarousel);
      const move = vi.spyOn(controller, 'move').mockImplementation(() => undefined);
      fixture.nativeElement.querySelector(`button.previous[aria-controls="${id}"]`).click();
      fixture.nativeElement.querySelector(`button.next[aria-controls="${id}"]`).click();
      expect(move.mock.calls).toEqual([[-1], [1]]);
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
    const cards = fixture.debugElement.queryAll(By.directive(CatalogueCardStub));
    expect(cards.every((card) => card.componentInstance.compactVehicleTitle())).toBe(true);
  });

  it('shows phone carousel controls only when another page is available', () => {
    requests[0].next({
      ...catalogue,
      popular_models: Array.from({ length: 6 }, (_, index) => ({ ...model, id: `model-${index}` })),
    });
    requests[0].complete();
    fixture.detectChanges();
    const root: HTMLElement = fixture.nativeElement;
    expect(root.querySelector('.single-phone-page #discovery-manufacturers')).toBeNull();
    expect(root.querySelector('.single-phone-page #discovery-models')).not.toBeNull();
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
