import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { ReleaseFeatures } from '../core/release-features';
import { CatalogueCollectActions } from './catalogue-collect-actions';
import { CatalogueCard } from './catalogue-card';

const record: CatalogueItemReference = {
  id: 'catalogue-a',
  name: 'Published model',
  manufacturer: { id: 'maker-a', name: 'Maker', created_at: '', updated_at: '' },
  owned: true,
  aliases: [],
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
  primary_image: null,
};

describe('Current web Catalogue release gates', () => {
  afterEach(() => TestBed.resetTestingModule());
  it.each(['guest', 'user', 'owner'] as const)(
    'keeps only Favourites for %s and rejects stale collection handlers',
    async (role) => {
      const collections = {
        listCollections: vi.fn(),
        createItem: vi.fn(),
        addCatalogueWishlist: vi.fn(() => of({ id: 'wish-a', state: 'active' })),
        dismissWishlist: vi.fn(),
      };
      const ownedCopies = vi.fn();
      const viewer = role === 'guest' ? null : { id: 'viewer', is_owner_admin: role === 'owner' };
      await TestBed.configureTestingModule({
        imports: [CatalogueCollectActions, CatalogueCard],
        providers: [
          provideRouter([]),
          { provide: AuthService, useValue: { user: signal(viewer) } },
          {
            provide: ActivatedRoute,
            useValue: {
              queryParamMap: of(convertToParamMap({ addToCollection: 'legacy-collection' })),
              snapshot: {
                queryParamMap: convertToParamMap({ addToCollection: 'legacy-collection' }),
              },
            },
          },
          { provide: CollectionService, useValue: collections },
          { provide: CatalogueService, useValue: { listOwnedCopies: ownedCopies } },
        ],
      }).compileComponents();
      expect(TestBed.inject(ReleaseFeatures).personalCollectionsEnabled).toBe(false);
      const fixture = TestBed.createComponent(CatalogueCollectActions);
      fixture.componentRef.setInput('item', record);
      fixture.detectChanges();
      const actions = fixture.componentInstance as unknown as {
        openAdd(): void;
        openCopies(): void;
        loadCollections(): void;
        loadCopies(page: number): void;
        save(event: Event): void;
        signIn(action: string): void;
      };
      actions.openAdd();
      actions.openCopies();
      actions.loadCollections();
      actions.loadCopies(1);
      actions.save(new Event('submit'));
      actions.signIn('collection');
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('button.primary')).toBeNull();
      expect(root.querySelector('.add-another')).toBeNull();
      expect(root.querySelector('[role="dialog"]')).toBeNull();
      expect(root.textContent).not.toContain('Open my copies');
      expect(root.querySelector('a[href^="/collections"], a[href^="/items"]')).toBeNull();
      expect(collections.listCollections).not.toHaveBeenCalled();
      expect(collections.createItem).not.toHaveBeenCalled();
      expect(ownedCopies).not.toHaveBeenCalled();
      root.querySelector<HTMLButtonElement>('.wishlist-action')!.click();
      fixture.detectChanges();
      if (role === 'guest')
        expect(root.querySelector('[role="dialog"]')?.textContent).toContain(
          'Sign in to use Favourites',
        );
      else expect(collections.addCatalogueWishlist).toHaveBeenCalledWith(record.id);

      const card = TestBed.createComponent(CatalogueCard);
      card.componentRef.setInput('item', record);
      card.componentRef.setInput('query', {});
      card.detectChanges();
      expect(card.nativeElement.querySelector('.catalogue-card')?.getAttribute('href')).toBe(
        '/catalogue/items/catalogue-a',
      );
      expect(card.nativeElement.querySelector('.full-actions')).toBeNull();
      expect(card.nativeElement.querySelector('button.primary')).toBeNull();
      card.destroy();
      fixture.destroy();
    },
  );
});
