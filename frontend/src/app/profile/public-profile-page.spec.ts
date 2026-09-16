import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { convertToParamMap } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { PublicProfileService } from '../core/public-profile.service';
import { PublicProfilePage } from './public-profile-page';

describe('PublicProfilePage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders only public allowlisted identity fields and safe links', async () => {
    const getPublic = vi.fn(() =>
      of({
        handle: 'collector-43',
        display_name: 'Коллекционер 43',
        bio: 'A public biography',
        location: 'Helsinki',
        interests: ['Soviet models'],
        links: [{ label: 'Reference', url: 'https://example.com' }],
        joined_at: '2026-09-17T00:00:00Z',
      }),
    );
    const getPublicContent = vi.fn(() => of(profileContent));
    const fixture = await createFixture(getPublic, getPublicContent);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Коллекционер 43');
    expect(root.textContent).toContain('@collector-43');
    expect(root.textContent).toContain('Soviet models');
    expect(root.querySelector('a[href="https://example.com"]')?.getAttribute('rel')).toContain(
      'noopener',
    );
    expect(root.textContent).not.toContain('email');
    expect(getPublic).toHaveBeenCalledWith('collector-43');
    expect(getPublicContent).toHaveBeenCalledWith('collector-43', 1, 1);
    expect(root.textContent).toContain('Public collections');
    expect(root.textContent).toContain('Numbered Saratov');
    expect(root.textContent).toContain('Public items');
    expect(root.textContent).toContain('Москвич-408');
    expect(root.textContent).toContain('Prototype illustration');
    expect(root.textContent).not.toContain('Private shelf');
    expect(root.textContent).not.toContain('Purchase price');
  });

  it('shows identity-safe empty states without suggesting hidden holdings', async () => {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() =>
        of({
          ...profileContent,
          collections: [],
          collections_total: 0,
          items: [],
          items_total: 0,
        }),
      ),
    );
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('No public collections yet');
    expect(text).toContain('No public items yet');
    expect(text).not.toContain('hidden');
  });

  it('uses the same privacy-preserving unavailable state for absent and hidden profiles', async () => {
    const fixture = await createFixture(
      vi.fn(() => throwError(() => ({ status: 404 }))),
      vi.fn(() => of(profileContent)),
      true,
    );
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'may not exist, or the collector may have chosen to hide it',
    );
  });
});

async function createFixture(
  getPublic: ReturnType<typeof vi.fn>,
  getPublicContent: ReturnType<typeof vi.fn>,
  notFound = false,
): Promise<ComponentFixture<PublicProfilePage>> {
  await TestBed.configureTestingModule({
    imports: [PublicProfilePage],
    providers: [
      provideRouter([]),
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: of(convertToParamMap({ handle: 'collector-43' })),
          queryParamMap: of(convertToParamMap({})),
        },
      },
      {
        provide: PublicProfileService,
        useValue: {
          getPublic,
          getPublicContent,
          isNotFound: () => notFound,
          errorMessage: () => 'Profile unavailable',
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(PublicProfilePage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

const publicProfile = {
  handle: 'collector-43',
  display_name: 'Коллекционер 43',
  bio: 'A public biography',
  location: 'Helsinki',
  interests: ['Soviet models'],
  links: [{ label: 'Reference', url: 'https://example.com' }],
  joined_at: '2026-09-17T00:00:00Z',
};

const safeItem = {
  public_id: '10000000-0000-4000-8000-000000000001',
  name: 'Москвич-408',
  description: null,
  vehicle_type: 'car',
  prototype_brand: 'Москвич',
  prototype_model: '408',
  model_manufacturer: 'Тантал',
  model_number: 'A1',
  article_number: 'С-СО-51Д',
  series: 'Numbered',
  scale: '1:43',
  colour: 'Red',
  colour_hex: '#AA0000',
  production_date: null,
  condition: 'excellent',
  catalogue: {
    name: 'Москвич-408',
    manufacturer: 'Тантал',
    brand: 'Москвич',
    series: 'Numbered',
    scale: '1:43',
    primary_image: {
      media_id: '20000000-0000-4000-8000-000000000001',
      url: 'https://media.invalid/prototype.webp',
      url_expires_at: '2026-09-17T01:00:00Z',
      media_type: 'image/webp',
      width: 640,
      height: 480,
      view_type: 'general',
      content_kind: 'prototype_illustration' as const,
      prototype_granularity: 'exact_modification' as const,
      alt_text: 'Тантал Москвич-408',
      attribution_required: false,
      public_attribution: null,
    },
  },
  collection: { slug: 'numbered-saratov', name: 'Numbered Saratov' },
};

const profileContent = {
  collections: [
    {
      slug: 'numbered-saratov',
      name: 'Numbered Saratov',
      description: 'Public models',
      public_item_count: 1,
      hero_image: safeItem.catalogue.primary_image,
    },
  ],
  collections_page: 1,
  collections_page_size: 6,
  collections_total: 1,
  items: [safeItem],
  items_page: 1,
  items_page_size: 12,
  items_total: 1,
};
