import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';

import { AuthService, AuthUser } from '../core/auth.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { DEMO_WORKSPACE } from '../core/workspace-scope';
import { CatalogueCard } from './catalogue-card';
import { CatalogueEditLink } from './catalogue-edit-link';

@Component({ template: '' })
class DestinationPage {}

const owner: AuthUser = {
  id: 'owner-a',
  email: 'owner@example.test',
  preferred_locale: 'en',
  preferred_currency: 'EUR',
  status: 'active',
  default_collection_id: 'collection-a',
  default_collection_name: 'Collection',
  is_catalogue_reviewer: true,
  is_owner_admin: true,
};

const item: CatalogueItemReference = {
  id: 'model-a',
  manufacturer: { id: 'maker-a', name: 'Maker', created_at: '', updated_at: '' },
  brand: null,
  series: null,
  scale: null,
  name: 'Model',
  article_number: null,
  issue_number: null,
  prototype_model: null,
  colour_name: null,
  release_date: null,
  created_at: '',
  updated_at: '',
  aliases: [],
  primary_image: null,
};

describe('CatalogueEditLink', () => {
  const viewer = signal<AuthUser | null>(null);
  const returnContext = '/catalogue/series/series-a?q=Volga&page=2';

  beforeEach(async () => {
    viewer.set(null);
    await TestBed.configureTestingModule({
      imports: [CatalogueEditLink, CatalogueCard],
      providers: [
        provideRouter([{ path: '**', component: DestinationPage }]),
        { provide: AuthService, useValue: { user: viewer } },
        { provide: CatalogueService, useValue: {} },
        { provide: CollectionService, useValue: {} },
        { provide: DEMO_WORKSPACE, useValue: false },
      ],
    }).compileComponents();
  });

  it.each([
    ['guest', null],
    ['ordinary account', { ...owner, is_owner_admin: false, is_catalogue_reviewer: false }],
    ['catalogue reviewer', { ...owner, is_owner_admin: false }],
  ] as const)('does not render an editing action for a %s', (_label, user) => {
    viewer.set(user);
    const fixture = TestBed.createComponent(CatalogueEditLink);
    fixture.componentRef.setInput('identity', item.id);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });

  it('does not expose editing in the demo workspace even for an authenticated owner', () => {
    TestBed.overrideProvider(DEMO_WORKSPACE, { useValue: true });
    viewer.set(owner);
    const fixture = TestBed.createComponent(CatalogueEditLink);
    fixture.componentRef.setInput('identity', item.id);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });

  it.each([
    ['items', 'model-a', '/catalogue/manage/items/model-a', { edit: '1' }],
    ['manufacturers', 'maker-a', '/catalogue/manage', { kind: 'manufacturers', edit: 'maker-a' }],
    ['series', 'series-a', '/catalogue/manage', { kind: 'series', edit: 'series-a' }],
  ] as const)(
    'opens the %s editor with the complete return context',
    async (kind, id, path, query) => {
      viewer.set(owner);
      const router = TestBed.inject(Router);
      await router.navigateByUrl(returnContext);
      const fixture = TestBed.createComponent(CatalogueEditLink);
      fixture.componentRef.setInput('kind', kind);
      fixture.componentRef.setInput('identity', id);
      fixture.detectChanges();
      const link = fixture.nativeElement.querySelector('a') as HTMLAnchorElement;
      expect(link.getAttribute('aria-label')).toBe(
        kind === 'manufacturers'
          ? 'Edit manufacturer'
          : kind === 'series'
            ? 'Edit series'
            : 'Edit Catalogue card',
      );
      const target = new URL(link.getAttribute('href')!, 'https://example.test');
      expect(target.pathname).toBe(path);
      expect(Object.fromEntries(target.searchParams)).toEqual({ ...query, return: returnContext });
      link.click();
      await fixture.whenStable();
      const destination = router.parseUrl(router.url);
      expect(destination.queryParams).toEqual({ ...query, return: returnContext });
    },
  );

  it('removes the action when the owner capability is revoked and never links an empty identity', () => {
    viewer.set(owner);
    const fixture = TestBed.createComponent(CatalogueEditLink);
    fixture.componentRef.setInput('identity', item.id);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).not.toBeNull();
    viewer.set({ ...owner, is_owner_admin: false });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
    viewer.set(owner);
    fixture.componentRef.setInput('identity', '');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('a')).toBeNull();
  });

  it('updates the return context when a retained card survives a query-only navigation', async () => {
    viewer.set(owner);
    const router = TestBed.inject(Router);
    await router.navigateByUrl(returnContext);
    const fixture = TestBed.createComponent(CatalogueEditLink);
    fixture.componentRef.setInput('identity', item.id);
    fixture.detectChanges();
    const initial = new URL(
      fixture.nativeElement.querySelector('a').getAttribute('href'),
      'https://example.test',
    );
    expect(initial.searchParams.get('return')).toBe(returnContext);

    const nextContext = '/catalogue/series/series-a?q=Volga&sort=title&page=1';
    await router.navigateByUrl(nextContext);
    expect(router.url).toBe(nextContext);
    fixture.detectChanges();
    const updated = new URL(
      fixture.nativeElement.querySelector('a').getAttribute('href'),
      'https://example.test',
    );
    expect(updated.searchParams.get('return')).toBe(nextContext);
  });

  it('preserves an explicit navigation-group logo scope without adding it to ordinary editors', () => {
    viewer.set(owner);
    const fixture = TestBed.createComponent(CatalogueEditLink);
    fixture.componentRef.setInput('kind', 'manufacturers');
    fixture.componentRef.setInput('identity', 'maker-a');
    fixture.componentRef.setInput('logoGroup', 'nap');
    fixture.detectChanges();
    const scoped = new URL(
      fixture.nativeElement.querySelector('a').getAttribute('href'),
      'https://example.test',
    );
    expect(scoped.pathname).toBe('/catalogue/manage');
    expect(scoped.searchParams.get('kind')).toBe('manufacturers');
    expect(scoped.searchParams.get('edit')).toBe('maker-a');
    expect(scoped.searchParams.get('logoGroup')).toBe('nap');
    fixture.componentRef.setInput('logoGroup', '');
    fixture.detectChanges();
    const ordinary = new URL(
      fixture.nativeElement.querySelector('a').getAttribute('href'),
      'https://example.test',
    );
    expect(ordinary.searchParams.has('logoGroup')).toBe(false);
  });

  it('keeps the editor action outside the Catalogue card link and opens the editor independently', async () => {
    viewer.set(owner);
    const router = TestBed.inject(Router);
    await router.navigateByUrl(returnContext);
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', item);
    fixture.componentRef.setInput('query', {});
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const detail = root.querySelector<HTMLAnchorElement>('a.catalogue-card')!;
    const edit = root.querySelector<HTMLAnchorElement>('app-catalogue-edit-link a')!;
    expect(detail.getAttribute('href')).toBe('/catalogue/items/model-a');
    expect(detail.contains(edit)).toBe(false);
    expect(edit.closest('a.catalogue-card')).toBeNull();
    expect(root.querySelector('a a')).toBeNull();
    edit.click();
    await fixture.whenStable();
    expect(router.url.split('?')[0]).toBe('/catalogue/manage/items/model-a');
    expect(router.parseUrl(router.url).queryParams['return']).toBe(returnContext);
  });
});
