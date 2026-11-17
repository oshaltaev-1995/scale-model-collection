import manifest from '../../../public/demo-assets/v1/manifest.json';
import type { CatalogueItemReference, CataloguePrimaryImage } from '../core/catalogue.service';
import type {
  AcquisitionRecord,
  Category,
  CollectionSummary,
  ConditionValue,
  HistoricalDate,
  PackagingRecord,
  TagResponse,
  WishlistItem,
} from '../core/collection.service';
import type { DemoItem, DemoState } from './demo-state';

export type DemoLocale = 'en' | 'ru';

export const DEMO_SEED_VERSION = manifest.version;
export const DEMO_SEED_TITLE_REVISION = 3;

export const DEMO_AUTOLEGENDS_SERIES = {
  id: '9247bf3c-4983-4377-9e6b-b305c685d627',
  en: 'Autolegends of the USSR',
  ru: 'Автолегенды СССР',
} as const;

const fixtureDate = '2025-02-01T12:00:00.000Z';

function identity(namespace: number, index: number): string {
  return `de00000${namespace}-2025-4000-8000-${String(index).padStart(12, '0')}`;
}

function choose(locale: DemoLocale, en: string, ru: string): string {
  return locale === 'ru' ? ru : en;
}

function granularity(value: string | null): CataloguePrimaryImage['prototype_granularity'] {
  if (value === 'exact_modification' || value === 'base_vehicle' || value === 'vehicle_family') {
    return value;
  }
  return null;
}

export function demoCatalogue(locale: DemoLocale): CatalogueItemReference[] {
  const illustrated = manifest.assets.map((asset): CatalogueItemReference => {
    const series = asset.series;
    const section = asset.catalogue_section;
    const name = asset.name[locale];
    return {
      id: asset.item_id,
      name,
      aliases: asset.aliases,
      manufacturer: {
        id: asset.manufacturer.id,
        name: asset.manufacturer[locale],
        created_at: fixtureDate,
        updated_at: fixtureDate,
      },
      series: series
        ? {
            id: series.id,
            name: series[locale],
            manufacturer_id: asset.manufacturer.id,
            created_at: fixtureDate,
            updated_at: fixtureDate,
          }
        : null,
      scale: asset.scale
        ? { ...asset.scale, created_at: fixtureDate, updated_at: fixtureDate }
        : null,
      brand: asset.brand ? { id: asset.brand.id, name: asset.brand[locale] } : null,
      catalogue_section: section ? { key: section.key, display_name: section[locale] } : null,
      article_number: asset.article_number,
      issue_number: asset.issue_number,
      prototype_model: asset.prototype_model,
      prototype_production_years: asset.prototype_production_years ?? null,
      colour_name: asset.colour_name,
      release_date: asset.release_date,
      primary_image: {
        media_id: asset.media_id,
        // Angular ships the immutable public assets below each localized web root.
        url: `/${locale}${asset.path}`,
        url_expires_at: '',
        media_type: 'image/webp',
        width: asset.width,
        height: asset.height,
        view_type: asset.view_type,
        content_kind: 'prototype_illustration',
        prototype_granularity: granularity(asset.prototype_granularity),
        alt_text: name,
        attribution_required: asset.attribution_required,
        public_attribution: asset.public_attribution,
      },
      created_at: fixtureDate,
      updated_at: fixtureDate,
    };
  });

  // This is the public DeAgostini issue 9 identity. The demo has no bundled derivative for it.
  const gaz24: CatalogueItemReference = {
    id: '84606a5a-2a74-450f-a2c5-5b0a149323a7',
    name: choose(locale, 'GAZ-24 «Volga»', 'ГАЗ-24 «Волга»'),
    aliases: [
      'ГАЗ-24',
      'GAZ-24',
      'GAZ-24 Volga',
      'GAZ-24 Volga (1970–1984)',
      'ГАЗ-24 «Волга» (1970–1984)',
    ],
    manufacturer: {
      id: 'b9f200e2-d4dd-4b82-801b-09b131384cfc',
      name: 'DeAgostini',
      created_at: fixtureDate,
      updated_at: fixtureDate,
    },
    series: {
      id: DEMO_AUTOLEGENDS_SERIES.id,
      manufacturer_id: 'b9f200e2-d4dd-4b82-801b-09b131384cfc',
      name: DEMO_AUTOLEGENDS_SERIES[locale],
      created_at: fixtureDate,
      updated_at: fixtureDate,
    },
    brand: { id: '4dd2dc51-0742-4d4f-894b-13595d469923', name: choose(locale, 'GAZ', 'ГАЗ') },
    scale: {
      id: '88ea0fcf-d443-4247-8a78-26f20e11fbf4',
      denominator: 43,
      display_name: '1:43',
      created_at: fixtureDate,
      updated_at: fixtureDate,
    },
    article_number: null,
    issue_number: '9',
    prototype_model: null,
    prototype_production_years: '1970–1984',
    colour_name: null,
    release_date: '2009-06-09',
    primary_image: null,
    created_at: fixtureDate,
    updated_at: fixtureDate,
  };

  return [...illustrated, gaz24];
}

export function newDemoItem(
  id: string,
  collectionId: string,
  name: string,
  time: string,
): DemoItem {
  return {
    id,
    collection_id: collectionId,
    catalogue_item_id: null,
    name,
    lifecycle_status: 'owned',
    holding_role: 'collection',
    visibility: 'private',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: null,
    model_number: null,
    issue_number: null,
    article_number: null,
    series: null,
    scale: null,
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: null,
    category_id: null,
    description: null,
    private_notes: null,
    display_image: null,
    display_delivery_state: 'none',
    personal_media_state: 'none',
    personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
    primary_media_id: null,
    primary_thumbnail_url: null,
    primary_thumbnail_expires_at: null,
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    deletion_generation_id: null,
    created_at: time,
    updated_at: time,
  };
}

const collectionNames = [
  ['Display cabinet', 'Витрина миниатюр'],
  ['Service vehicles', 'Служебные машины'],
  ['Special editions', 'Специальные выпуски'],
] as const;

interface ItemPlan {
  asset?: string;
  name?: readonly [string, string];
  condition?: ConditionValue;
  notes?: readonly [string, string];
  duplicate?: boolean;
  type?: 'car' | 'van' | 'race_car';
}

const plans: readonly (readonly ItemPlan[])[] = [
  [
    {
      asset: 'al-73',
      condition: 'excellent',
      notes: ['Blue display stand.', 'Подставка синего цвета.'],
    },
    { asset: 'saratov-a2', condition: 'good' },
    { asset: 'al-53', condition: 'mint' },
    { asset: 'al-57', condition: 'good' },
    { asset: 'saratov-a12' },
    {
      asset: 'saratov-a2',
      duplicate: true,
      condition: 'fair',
      notes: ['Spare copy for comparison.', 'Второй экземпляр для сравнения.'],
    },
  ],
  [
    { asset: 'saratov-a17', condition: 'excellent' },
    { asset: 'saratov-a18', condition: 'good', type: 'van' },
    { asset: 'al-68', condition: 'excellent', type: 'van' },
    { asset: 'saratov-a20' },
    { name: ['Workshop van', 'Фургон мастерской'], type: 'van', condition: 'good' },
    { name: ['Municipal road service model', 'Машина дорожной службы'] },
  ],
  [
    { asset: 'sport-pobeda', condition: 'excellent', type: 'race_car' },
    { asset: 'sport-zis', condition: 'mint', type: 'race_car' },
    { asset: 'fso-fiat', condition: 'good' },
    { asset: 'wartburg' },
    { name: ['Rally project miniature', 'Миниатюра раллийного проекта'] },
    {
      name: ['Unidentified coupe', 'Неопознанное купе'],
      notes: ['Check the underside marking.', 'Проверить маркировку на днище.'],
    },
  ],
];

/**
 * Exact seeded labels grouped by the revision that replaces them. A later update
 * must not rename an earlier item again after the visitor has changed its title.
 */
const LEGACY_PHYSICAL_TITLES_V2 = [
  [
    1,
    '15192c81-37c3-40a1-9d18-34cbadbd421b',
    'GAZ-21P "Volga" (1965-1970)',
    'ГАЗ-21P "Волга" (1965-1970)',
  ],
  [
    3,
    'f74f482a-06d5-48e2-81e1-5042e9e62ba3',
    'ZAZ-968M "Zaporozhets" (1979-1994)',
    'ЗАЗ-968M "Запорожец" (1979-1994)',
  ],
  [
    4,
    '09e4d83f-43fa-402f-9dca-27c876b7852b',
    'Moskvich-427 (1967-1976)',
    'Москвич-427 (1967-1976)',
  ],
  [
    9,
    'fd9500ed-f535-4506-a502-5bc80a7a4353',
    'ZIL-118K "Youth" (1970-1998)',
    'ЗИЛ-118K "Юность" (1970-1998)',
  ],
  [15, 'be48d4c8-0d97-4bf8-b5be-57d47b1683a3', 'FIAT 125P (Polonia)', 'FIAT 125P (Polonia)'],
  [
    16,
    '9db2c4ae-da50-40f5-be8e-eeb7775c9cc8',
    'WARTBURG 312 (Alemania Democrática)',
    'WARTBURG 312 (Alemania Democrática)',
  ],
] as const;

const LEGACY_PHYSICAL_TITLES_V3 = [
  [
    13,
    '059b0628-5305-4438-ba2c-65c5b3c6913c',
    'GAZ-M-20 Pobeda "Victory" Sport SG1',
    'ГАЗ-M-20 Победа "Победа" Sport SG1',
  ],
] as const;

export function refreshSeededDemoItemTitles(state: DemoState, previousRevision: number): DemoState {
  const edited = new Map<string, string>();
  const previousTitles = [
    ...(previousRevision < 2 ? LEGACY_PHYSICAL_TITLES_V2 : []),
    ...(previousRevision < 3 ? LEGACY_PHYSICAL_TITLES_V3 : []),
  ];
  for (const [ordinal, catalogueId, oldEn, oldRu] of previousTitles) {
    const item = state.items.find(({ id }) => id === identity(2, ordinal));
    if (!item || item.catalogue_item_id !== catalogueId || item.deleted_at) continue;
    const name = manifest.assets.find((asset) => asset.item_id === catalogueId)?.name;
    if (name && item.name === oldEn) edited.set(item.id, name.en);
    else if (name && item.name === oldRu) edited.set(item.id, name.ru);
  }
  return edited.size
    ? {
        ...state,
        items: state.items.map((item) => {
          const name = edited.get(item.id);
          return name === undefined ? item : { ...item, name };
        }),
      }
    : state;
}

function seedItem(
  plan: ItemPlan,
  index: number,
  collection: CollectionSummary,
  assets: Map<string, CatalogueItemReference>,
  locale: DemoLocale,
): DemoItem {
  const catalogue = plan.asset ? assets.get(plan.asset) : undefined;
  const name = catalogue?.name ?? (plan.name ? choose(locale, ...plan.name) : '');
  const time = `2025-02-${String(index + 1).padStart(2, '0')}T12:00:00.000Z`;
  const item = newDemoItem(identity(2, index + 1), collection.id, name, time);
  item.holding_role = plan.duplicate ? 'duplicate' : 'collection';
  item.condition = plan.condition ?? null;
  item.private_notes = plan.notes ? choose(locale, ...plan.notes) : null;
  if (catalogue) {
    item.catalogue_item_id = catalogue.id;
    item.model_manufacturer = catalogue.manufacturer.name;
    item.prototype_brand = catalogue.brand?.name ?? null;
    item.prototype_model = catalogue.prototype_model;
    item.model_number = catalogue.aliases.find((alias) => /^A\d+$/u.test(alias)) ?? null;
    item.issue_number = catalogue.issue_number;
    item.article_number = catalogue.article_number;
    item.series = catalogue.series?.name ?? null;
    item.scale = catalogue.scale?.display_name ?? null;
    item.colour = catalogue.colour_name;
    item.vehicle_type = plan.type ?? 'car';
  } else {
    item.vehicle_type = plan.type ?? null;
  }
  return item;
}

function date(day: string): HistoricalDate {
  return { start: day, end: day, precision: 'exact_day', display_text: null };
}

function purchase(
  item: DemoItem,
  ordinal: number,
  locale: DemoLocale,
  price: string | null,
  currency: string | null,
  when: HistoricalDate | null,
): AcquisitionRecord {
  return {
    id: identity(4, ordinal),
    collection_item_id: item.id,
    acquisition_type: 'purchase',
    date: when,
    price,
    currency,
    seller_name: choose(locale, 'Miniature fair', 'Ярмарка миниатюр'),
    source: choose(locale, 'Collectors’ market', 'Рынок коллекционеров'),
    notes: null,
  };
}

function seedPackaging(item: DemoItem, locale: DemoLocale): PackagingRecord {
  return {
    id: identity(5, 1),
    collection_item_id: item.id,
    presence: 'present',
    condition: 'normal',
    kind: 'original',
    description: choose(locale, 'Original display box', 'Оригинальная витринная коробка'),
    acquired_date: null,
    seller_name: null,
    source: null,
    acquisition_price: null,
    currency: null,
    notes: null,
    voided_at: null,
    void_reason: null,
    created_at: fixtureDate,
    updated_at: fixtureDate,
    is_current: true,
  };
}

function seedWishlist(
  assets: Map<string, CatalogueItemReference>,
  collections: CollectionSummary[],
  locale: DemoLocale,
): WishlistItem[] {
  const wishNames = [
    choose(locale, 'Museum shop roadster', 'Родстер из музейного магазина'),
    choose(locale, 'Vintage parcel van', 'Старинный почтовый фургон'),
  ];
  return ['al-60', 'sport-samara', 'al-98', '', ''].map((asset, index) => {
    const catalogue = assets.get(asset);
    return {
      id: identity(7, index + 1),
      name: catalogue?.name ?? wishNames[index - 3],
      manufacturer: catalogue?.manufacturer.name ?? null,
      model_number: null,
      article_number: catalogue?.article_number ?? null,
      series: catalogue?.series?.name ?? null,
      scale: catalogue?.scale?.display_name ?? null,
      desired_variant: null,
      desired_condition: null,
      maximum_price: index === 0 ? '32.00' : null,
      currency: index === 0 ? 'EUR' : null,
      priority: index < 2 ? 'high' : 'normal',
      notes: null,
      target_collection_id: index < 3 ? collections[index].id : null,
      catalogue_item_id: catalogue?.id ?? null,
      state: 'active',
      fulfilled_at: null,
      fulfilled_collection_item_id: null,
      dismissed_at: null,
      created_at: fixtureDate,
      updated_at: fixtureDate,
    };
  });
}

export function createDemoSeed(locale: DemoLocale): DemoState {
  const allAssets = demoCatalogue(locale);
  const assets = new Map(manifest.assets.map((asset, index) => [asset.key, allAssets[index]]));
  const collections = collectionNames.map(([en, ru], index): CollectionSummary => ({
    id: identity(1, index + 1),
    name: choose(locale, en, ru),
    description: null,
    slug: `demo-shelf-${index + 1}`,
    is_default: index === 0,
    visibility: 'private',
    created_at: fixtureDate,
    updated_at: fixtureDate,
    archived_at: null,
    item_count: index === 0 ? 5 : 6,
    duplicate_count: index === 0 ? 1 : 0,
  }));
  const items = plans.flatMap((group, shelfIndex) =>
    group.map((plan, index) =>
      seedItem(plan, shelfIndex * group.length + index, collections[shelfIndex], assets, locale),
    ),
  );
  const categories: Category[] = [
    {
      id: identity(3, 1),
      collection_id: collections[0].id,
      name: choose(locale, 'Display models', 'Витринные модели'),
      sort_order: 0,
      is_active: true,
    },
  ];
  items[0].category_id = categories[0].id;
  const tags: TagResponse[] = [
    {
      id: identity(6, 1),
      name: choose(locale, 'Display', 'Для витрины'),
      created_at: fixtureDate,
      updated_at: fixtureDate,
      usage_count: 2,
    },
    {
      id: identity(6, 2),
      name: choose(locale, 'Restoration', 'На реставрацию'),
      created_at: fixtureDate,
      updated_at: fixtureDate,
      usage_count: 1,
    },
  ];
  const acquisitions = [
    purchase(items[0], 1, locale, '38.25', 'EUR', date('2024-09-14')),
    purchase(items[1], 2, locale, '0.00', 'EUR', date('2024-11-05')),
    purchase(items[2], 3, locale, null, null, date('2025-01-03')),
    purchase(items[6], 4, locale, '1500.00', 'RUB', null),
    purchase(items[8], 5, locale, '22.50', 'EUR', date('2025-01-09')),
    purchase(items[12], 6, locale, '42.00', 'USD', {
      start: '2024-01-01',
      end: '2024-12-31',
      precision: 'year',
      display_text: null,
    }),
  ];
  return {
    collections,
    items,
    acquisitions: Object.fromEntries(
      acquisitions.map((record) => [record.collection_item_id, record]),
    ),
    packaging: { [items[0].id]: [seedPackaging(items[0], locale)] },
    categories,
    tags,
    itemTags: {
      [items[0].id]: [tags[0].id],
      [items[4].id]: [tags[0].id],
      [items[5].id]: [tags[1].id],
    },
    wishlist: seedWishlist(assets, collections, locale),
  };
}
