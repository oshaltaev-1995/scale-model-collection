import { HttpErrorResponse, HttpRequest, HttpResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom, of } from 'rxjs';
import { describe, expect, it, vi } from 'vitest';
import { createDemoSeed, type DemoLocale } from './demo-seed';
import { demoHttpInterceptor } from './demo-http';
import { DEMO_DATABASE, DemoStateStore } from './demo-state';
import type { CatalogueItemReference } from '../core/catalogue.service';
import { LocaleService } from '../core/locale.service';
import type { WishlistPageResult } from '../core/collection.service';

describe('public Demo data boundary', () => {
  function transport(seedLocale: DemoLocale = 'en') {
    const state = createDemoSeed(seedLocale);
    const locale = { current: seedLocale };
    let db = state;
    TestBed.configureTestingModule({
      providers: [
        { provide: LocaleService, useValue: locale },
        {
          provide: DemoStateStore,
          useValue: {
            read: (f: (current: typeof state) => unknown) => f(structuredClone(db)),
            write: (f: (current: typeof state) => unknown) => {
              const copy = structuredClone(db),
                result = f(copy);
              db = copy;
              return result;
            },
          },
        },
      ],
    });
    const downstream = vi.fn(() => of(new HttpResponse({ body: { private: 'leaked' } })));
    const send = (method: string, url: string, body: Record<string, unknown> | null = null) =>
      firstValueFrom(
        TestBed.runInInjectionContext(() =>
          demoHttpInterceptor(new HttpRequest(method, url, body), downstream),
        ),
      );
    return { send, downstream, state, locale, snapshot: () => structuredClone(db) };
  }

  it('fails closed for private, Owner, unsupported methods and foreign URL paths', async () => {
    const { send, downstream } = transport();
    for (const [method, path] of [
      ['GET', '/api/v1/auth/me'],
      ['GET', '/api/v1/public-profile'],
      ['GET', '/api/v1/messages'],
      ['POST', '/api/v1/catalogue/manage/items'],
      ['POST', '/api/v1/collections'],
      ['GET', 'https://not-a-demo-host.invalid/api/v1/collections'],
      ['GET', '/api/v1/corrupted%2Fpath'],
    ])
      await expect(send(method, path)).rejects.toMatchObject({ status: 403 });
    expect(downstream).not.toHaveBeenCalled();
  });

  it('keeps synthetic acquisition and notes on link, rejects stale deletion, and restores the same exact item', async () => {
    const { send, downstream, state } = transport();
    const ref = state.items.find((i) => i.catalogue_item_id)!;
    const owner = state.collections[0].id;
    const result = (await send('POST', '/api/v1/collections/' + owner + '/items', {
      name: 'A separate physical model',
    })) as HttpResponse<{ id: string; updated_at: string }>;
    const physicalId = result.body!.id,
      old = result.body!.updated_at;
    const path = '/api/v1/items/' + physicalId;
    await send('PATCH', path, { private_notes: 'Private demo note' });
    await send('PUT', path + '/acquisition', {
      acquisition_type: 'purchase',
      price: '0',
      currency: 'EUR',
    });
    const linked = (await send('PUT', path + '/catalogue-link', {
      catalogue_item_id: ref.catalogue_item_id,
    })) as HttpResponse<{
      updated_at: string;
      private_notes: string;
      display_image: { source: string };
    }>;
    expect(linked.body).toMatchObject({
      private_notes: 'Private demo note',
      display_image: { source: 'catalogue' },
    });
    const acquisition = (await send('GET', path + '/acquisition')) as HttpResponse<unknown>;
    expect(acquisition.body).toMatchObject({ price: '0.0000', currency: 'EUR' });
    const removal = {
      confirmed: true,
      purpose: 'mistaken_entry',
      expected_previous_deletion_generation_id: null,
      deletion_generation_id: crypto.randomUUID(),
    };
    await expect(
      send('POST', path + '/soft-delete', { ...removal, expected_item_updated_at: old }),
    ).rejects.toBeInstanceOf(HttpErrorResponse);
    const removed = (await send('POST', path + '/soft-delete', {
      ...removal,
      expected_item_updated_at: linked.body!.updated_at,
    })) as HttpResponse<{ deleted_at: string }>;
    const restored = (await send('POST', path + '/restore', {
      confirmed: true,
      deletion_generation_id: removal.deletion_generation_id,
      expected_deleted_at: removed.body!.deleted_at,
    })) as HttpResponse<unknown>;
    expect(restored.body).toMatchObject({
      id: physicalId,
      deleted_at: null,
      private_notes: 'Private demo note',
    });
    expect(downstream).not.toHaveBeenCalled();
  });

  it('finds, pages and links an exact published demo identity without a bundled image', async () => {
    const { send, state, downstream } = transport();
    const gaz24 = '84606a5a-2a74-450f-a2c5-5b0a149323a7';
    const items = '/api/v1/catalogue/items';
    for (const alias of ['газ 24', 'газ-24', 'ГАЗ‑24', 'GAZ 24', 'GAZ-24 Volga']) {
      const result = await send('GET', items + '?q=' + encodeURIComponent(alias));
      expect(result).toMatchObject({
        body: {
          items: [{ id: gaz24, issue_number: '9', primary_image: null }],
          total: 1,
        },
      });
    }
    const first = (await send('GET', items + '?page_size=4')) as HttpResponse<{
      items: { id: string }[];
    }>;
    const second = (await send('GET', items + '?page_size=4&page=2')) as typeof first;
    expect(first.body?.items).toHaveLength(4);
    expect(second.body?.items).toHaveLength(4);
    expect(
      second.body?.items.every((row) => !first.body?.items.some(({ id }) => id === row.id)),
    ).toBe(true);
    const physical = (await send(
      'POST',
      '/api/v1/collections/' + state.collections[0].id + '/items',
      { name: 'My GAZ-24' },
    )) as HttpResponse<{ id: string }>;
    const path = '/api/v1/items/' + physical.body!.id;
    await send('PUT', path + '/catalogue-link', { catalogue_item_id: gaz24 });
    expect(await send('GET', path)).toMatchObject({
      body: { catalogue_item_id: gaz24, display_image: null },
    });
    expect(downstream).not.toHaveBeenCalled();
  });

  it('serves refreshed exact catalogue names in both locales and retains searches by old names', async () => {
    const { send, locale, downstream } = transport();
    const cases = [
      [
        'be48d4c8-0d97-4bf8-b5be-57d47b1683a3',
        'FIAT 125P (Polonia)',
        'Polski Fiat 125p',
        'Polski Fiat 125p',
        null,
      ],
      [
        '9db2c4ae-da50-40f5-be8e-eeb7775c9cc8',
        'WARTBURG 312 (Alemania Democrática)',
        'Wartburg 312',
        'Wartburg 312',
        null,
      ],
      [
        '84606a5a-2a74-450f-a2c5-5b0a149323a7',
        'GAZ-24 Volga (1970–1984)',
        'GAZ-24 «Volga»',
        'ГАЗ-24 «Волга»',
        '1970–1984',
      ],
      [
        '09e4d83f-43fa-402f-9dca-27c876b7852b',
        'Moskvich-427 (1967-1976)',
        'Moskvich-427',
        'Москвич-427',
        '1967–1976',
      ],
    ] as const;
    for (const language of ['en', 'ru'] as const) {
      locale.current = language;
      for (const [id, oldName, en, ru, years] of cases) {
        const newName = language === 'ru' ? ru : en;
        expect(await send('GET', '/api/v1/catalogue/items/' + id)).toMatchObject({
          body: { id, name: newName, prototype_production_years: years },
        });
        expect(
          await send('GET', '/api/v1/catalogue/items?q=' + encodeURIComponent(oldName)),
        ).toMatchObject({ body: { total: 1, items: [{ id, name: newName }] } });
      }
    }
    expect(downstream).not.toHaveBeenCalled();
  });

  it('never uses the ordinary local collection database name', () => {
    expect(DEMO_DATABASE).not.toBe('oma-verstas-local');
  });

  it('projects only exact demo Catalogue images onto the local Wishlist page', async () => {
    const { send, state, downstream } = transport();
    const wish = state.wishlist.find((item) => item.catalogue_item_id)!;
    const manual = (await send('POST', '/api/v1/wishlist', { name: wish.name })) as HttpResponse<{
      id: string;
    }>;
    const listed = (await send('GET', '/api/v1/wishlist')) as HttpResponse<WishlistPageResult>;
    const rows = listed.body!.items;
    expect(rows.find((row) => row.id === wish.id)?.catalogue_preview?.image?.url).toMatch(
      /^\/en\/.*\.webp$/,
    );
    expect(rows.find((row) => row.id === manual.body!.id)?.catalogue_preview).toBeNull();
    expect(downstream).not.toHaveBeenCalled();
  });

  it('localizes the confirmed series in Catalogue and Wishlist without editing the saved session', async () => {
    // Older English demos stored the same Russian series text as these seeded wishes.
    const { send, state, locale, snapshot } = transport('ru');
    const seriesId = '9247bf3c-4983-4377-9e6b-b305c685d627';
    const russian = 'Автолегенды СССР';
    const english = 'Autolegends of the USSR';
    const [saved, edited] = state.wishlist.filter((row) => row.series === russian);
    await send('PATCH', '/api/v1/wishlist/' + edited.id, {
      name: 'My own wishlist title',
      series: 'My own series',
      notes: 'Private demo note',
    });
    const before = snapshot();

    for (const [language, seriesName] of [
      ['en', english],
      ['ru', russian],
      ['en', english],
    ] as const) {
      locale.current = language;
      const catalogue = (await send(
        'GET',
        '/api/v1/catalogue/items?series_id=' + seriesId,
      )) as HttpResponse<{ items: CatalogueItemReference[] }>;
      expect(catalogue.body!.items).toHaveLength(8);
      expect(catalogue.body!.items.every((row) => row.series?.name === seriesName)).toBe(true);

      const list = (await send('GET', '/api/v1/wishlist')) as HttpResponse<WishlistPageResult>;
      expect(list.body!.items.find((row) => row.id === saved.id)).toMatchObject({
        series: russian,
        catalogue_preview: { series_name: seriesName },
      });
      expect(list.body!.items.find((row) => row.id === edited.id)).toMatchObject({
        name: 'My own wishlist title',
        series: 'My own series',
        notes: 'Private demo note',
        catalogue_preview: { series_name: null },
      });
    }
    const matches = (await send(
      'GET',
      '/api/v1/wishlist?q=' + encodeURIComponent(english),
    )) as HttpResponse<WishlistPageResult>;
    expect(matches.body!.items.map((row) => row.id)).toContain(saved.id);
    expect(snapshot()).toEqual(before);
  });

  it('fulfils a Wishlist entry with an existing copy and retains that history after a new save', async () => {
    const { send, state, downstream } = transport();
    const ref = state.items.find(
      (item) =>
        item.catalogue_item_id &&
        !state.wishlist.some((wish) => wish.catalogue_item_id === item.catalogue_item_id),
    )!.catalogue_item_id!;
    const physical = (await send(
      'POST',
      '/api/v1/collections/' + state.collections[0].id + '/items',
      { name: 'Unlinked physical model' },
    )) as HttpResponse<{ id: string }>;
    await send('PATCH', '/api/v1/items/' + physical.body!.id, { private_notes: 'Keep this note' });
    const path = '/api/v1/wishlist/catalogue/' + ref;
    const saved = (await send('PUT', path)) as HttpResponse<{ id: string }>;
    const wishPath = '/api/v1/wishlist/' + saved.body!.id;
    const converted = (await send('POST', wishPath + '/convert', {
      existing_collection_item_id: physical.body!.id,
    })) as HttpResponse<unknown>;
    expect(converted.body).toMatchObject({
      collection_item: {
        id: physical.body!.id,
        catalogue_item_id: ref,
        private_notes: 'Keep this note',
      },
    });
    const newWish = (await send('PUT', path)) as HttpResponse<{ id: string; state: string }>;
    expect(newWish.body!.id).not.toBe(saved.body!.id);
    expect(newWish.body!.state).toBe('active');
    const fulfilled = (await send('GET', '/api/v1/wishlist?state=fulfilled')) as HttpResponse<{
      items: unknown[];
    }>;
    expect(fulfilled.body!.items).toContainEqual(
      expect.objectContaining({
        id: saved.body!.id,
        fulfilled_collection_item_id: physical.body!.id,
      }),
    );
    expect(downstream).not.toHaveBeenCalled();
  });
});
