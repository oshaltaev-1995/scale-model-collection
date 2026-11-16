import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Locator, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';
import { captureR2AEvidence } from './r2a-evidence';

type Role = 'ordinary' | 'owner' | 'reviewer';
type Locale = 'en' | 'ru';
type Theme = 'light' | 'dark';
type FailureMode = 'conflict' | 'unavailable' | null;

interface AuthoringRecord {
  id: string;
  manufacturer_id: string;
  series_id: string | null;
  brand_id: string | null;
  scale_id: string | null;
  name: string;
  display_name_en: string | null;
  display_name_ru: string | null;
  description_en: string | null;
  description_ru: string | null;
  article_number: string | null;
  issue_number: string | null;
  prototype_model: string | null;
  colour_name: string | null;
  release_date: string | null;
  display_order: number;
  editorial_state: 'draft' | 'published';
  lock_version: number;
  aliases: string[];
}

interface FixtureState {
  createBodies: Record<string, unknown>[];
  getItemCalls: number;
  nextUpdateFailure: FailureMode;
  publishCalls: number;
  records: AuthoringRecord[];
  updateBodies: Record<string, unknown>[];
}

interface BrowserCase {
  height: number;
  locale: Locale;
  role: Role;
  state: 'conflict' | 'edit' | 'nav' | 'new';
  theme: Theme;
  width: number;
}

const gatewayOrigin = new URL(englishOrigin).origin;
const manufacturerId = '92000000-0000-4000-8000-000000000001';
const seriesId = '92000000-0000-4000-8000-000000000002';
const brandId = '92000000-0000-4000-8000-000000000003';
const scaleId = '92000000-0000-4000-8000-000000000004';
const firstItemId = '92000000-0000-4000-8000-000000000100';
const createdItemId = '92000000-0000-4000-8000-000000000199';
const authoringRoot = '/api/v1/catalogue/authoring';
const evidencePhase = process.env['SMC_R2A_EVIDENCE_PHASE'];

const manufacturer = {
  id: manufacturerId,
  name: 'R2A Fixture Models',
  display_name_en: 'R2A Fixture Models',
  display_name_ru: 'Модели R2A',
  description_en: null,
  description_ru: null,
  official_website_url: null,
  display_order: 0,
  is_catalogue_placeholder: false,
  editorial_state: 'published',
  published_at: '2026-10-01T10:00:00Z',
  archived_at: null,
  lock_version: 2,
};

const series = {
  id: seriesId,
  manufacturer_id: manufacturerId,
  name: 'R2A Documented Series',
  display_name_en: 'R2A Documented Series',
  display_name_ru: 'Документированная серия R2A',
  description_en: null,
  description_ru: null,
  release_state: 'completed',
  catalogue_completeness: 'complete',
  expected_item_count: 24,
  composition_source_url: null,
  composition_source_note: null,
  release_start: '1970-01-01',
  release_end: '1972-12-31',
  release_date_precision: 'year',
  display_order: 0,
  editorial_state: 'published',
  published_at: '2026-10-01T10:00:00Z',
  archived_at: null,
  lock_version: 2,
};

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

test.describe.configure({ mode: 'serial' });

test('R2A before/after Catalogue workspace and role-navigation evidence matrix', async ({
  browser,
}) => {
  const cases: BrowserCase[] = [
    { role: 'owner', locale: 'en', theme: 'light', width: 1440, height: 1000, state: 'new' },
    { role: 'owner', locale: 'ru', theme: 'dark', width: 768, height: 1024, state: 'edit' },
    { role: 'owner', locale: 'en', theme: 'dark', width: 390, height: 844, state: 'new' },
    { role: 'owner', locale: 'ru', theme: 'light', width: 320, height: 760, state: 'conflict' },
    { role: 'reviewer', locale: 'en', theme: 'dark', width: 1440, height: 1000, state: 'nav' },
    { role: 'reviewer', locale: 'ru', theme: 'light', width: 390, height: 844, state: 'nav' },
    { role: 'ordinary', locale: 'en', theme: 'light', width: 768, height: 1024, state: 'nav' },
    { role: 'ordinary', locale: 'ru', theme: 'dark', width: 320, height: 760, state: 'nav' },
  ];

  for (const scenario of cases) {
    const { context, page, state } = await openFixture(browser, scenario);
    try {
      if (scenario.role === 'owner') {
        await page.goto(`${origin(scenario.locale)}/catalogue/manage`);
        await expect(page.locator('.manage-page')).toBeVisible();
        await expect(page.locator('.record-list li')).toHaveCount(24);

        if (scenario.state === 'edit' || scenario.state === 'conflict') {
          await page.locator('.record-list li button').first().click();
          await expect(page.locator('.record-editor #record-name')).toHaveValue(
            state.records[0]!.name,
          );
        } else {
          await page.locator('.new-record').click();
        }

        if (scenario.state === 'conflict') {
          state.nextUpdateFailure = 'conflict';
          await page.locator('#record-name-en').fill('Локальная устаревшая правка');
          await page.locator('.record-editor button[type="submit"]').click();
          await expect(page.getByRole('alert')).toBeVisible();
        }

        if (evidencePhase !== 'before') {
          await expectNoOverflow(page);
          if (scenario.state === 'new' || scenario.state === 'edit') {
            await expectEditorFocusedAndVisible(page);
          }
          if (scenario.state === 'new') await expectRequiredDraftState(page, scenario.locale);
        }
      } else {
        await page.goto(`${origin(scenario.locale)}/catalogue`);
        await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
        const navigation = await visibleNavigation(page, scenario.width);
        if (evidencePhase !== 'before') {
          await expectNoOverflow(page);
          await expectRoleNavigation(navigation, scenario.role);
        }
      }

      await expect(page.locator('html')).toHaveAttribute('data-theme', scenario.theme);
      await captureR2AEvidence(
        page,
        `${scenario.role}-workspace-${scenario.locale}-${scenario.theme}-${scenario.width}-${scenario.state}.png`,
        { preserveInteraction: true, viewportOnly: true },
      );
      if (scenario.role === 'owner' && evidencePhase !== 'before') {
        const navigation = await visibleNavigation(page, scenario.width);
        await expectOwnerNavigation(navigation);
      }
    } finally {
      await context.close();
    }
  }
});

test('Owner creates a draft, selects it, and edits it without publishing', async ({ browser }) => {
  const scenario: BrowserCase = {
    role: 'owner',
    locale: 'en',
    theme: 'light',
    width: 390,
    height: 844,
    state: 'new',
  };
  const { context, page, state } = await openFixture(browser, scenario);
  try {
    await page.goto(`${englishOrigin}/catalogue/manage`);
    await expect(page.locator('.manage-page')).toBeVisible();
    await page.locator('.new-record').click();
    await expectEditorFocusedAndVisible(page);

    const save = page.locator('.record-editor button[type="submit"]');
    await expect(save).toBeDisabled();
    await expectRequiredDraftState(page, 'en');
    expect(state.createBodies).toEqual([]);

    await page.locator('#record-name').fill('R2A Browser Draft');
    await chooseManufacturer(page);
    await expect(save).toBeEnabled();
    await save.click();
    await expect.poll(() => state.createBodies.length).toBe(1);
    expect(state.createBodies[0]).toMatchObject({
      manufacturer_id: manufacturerId,
      name: 'R2A Browser Draft',
    });
    expect(state.publishCalls).toBe(0);
    await expect(page.locator('.record-editor')).toContainText(/Draft/u);
    await expect(page.locator('.record-editor')).toContainText(/Version 1/u);

    await page.getByRole('button', { name: 'Back to records' }).click();
    await expect(page.locator('.record-list')).toBeVisible();
    await expect(page.locator('.new-record')).toBeFocused();
    await page.locator('.record-list li button').filter({ hasText: 'R2A Browser Draft' }).click();
    await expectEditorFocusedAndVisible(page);
    await page.locator('#record-name-en').fill('R2A Browser Draft revised');
    await save.click();
    await expect.poll(() => state.updateBodies.length).toBe(1);
    expect(state.updateBodies[0]).toMatchObject({
      display_name_en: 'R2A Browser Draft revised',
      expected_lock_version: 1,
    });
    expect(state.publishCalls).toBe(0);
    await expectNoOverflow(page);
  } finally {
    await context.close();
  }
});

test('Owner keeps failed edits and reloads the authoritative record after a stale version', async ({
  browser,
}) => {
  const { context, page, state } = await openFixture(browser, {
    role: 'owner',
    locale: 'en',
    theme: 'dark',
    width: 768,
    height: 1024,
    state: 'edit',
  });
  try {
    await page.goto(`${englishOrigin}/catalogue/manage`);
    await page.locator('.record-list li button').first().click();
    await expectEditorFocusedAndVisible(page);
    const displayName = page.locator('#record-name-en');
    const save = page.locator('.record-editor button[type="submit"]');

    state.nextUpdateFailure = 'unavailable';
    await displayName.fill('Draft retained after unavailable response');
    await save.click();
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(displayName).toHaveValue('Draft retained after unavailable response');

    state.nextUpdateFailure = 'conflict';
    await displayName.fill('Stale local edit');
    await save.click();
    const conflict = page.getByRole('alert');
    await expect(conflict).toBeVisible();
    await expect(conflict.getByRole('button')).toBeVisible();
    await conflict.getByRole('button').click();
    await expect.poll(() => state.getItemCalls).toBe(1);
    await expect(displayName).toHaveValue('Concurrent authoritative edit');
    await expect(page.locator('.record-editor')).toContainText(/Version 3/u);
    await expectNoOverflow(page);
    await expectAccessible(page);
  } finally {
    await context.close();
  }
});

test('Owner and Reviewer keep distinct Catalogue navigation while ordinary users get none', async ({
  browser,
}) => {
  for (const [role, width] of [
    ['owner', 1440],
    ['reviewer', 768],
    ['ordinary', 320],
  ] as const) {
    const scenario: BrowserCase = {
      role,
      locale: role === 'reviewer' ? 'ru' : 'en',
      theme: role === 'ordinary' ? 'dark' : 'light',
      width,
      height: width === 1440 ? 1000 : width === 768 ? 1024 : 760,
      state: 'nav',
    };
    const { context, page } = await openFixture(browser, scenario);
    try {
      await page.goto(
        role === 'owner'
          ? `${englishOrigin}/catalogue/manage`
          : `${origin(scenario.locale)}/catalogue`,
      );
      await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible();
      const navigation = await visibleNavigation(page, width);
      if (role === 'owner') await expectOwnerNavigation(navigation);
      else await expectRoleNavigation(navigation, role);
      await expectNoOverflow(page);
    } finally {
      await context.close();
    }
  }
});

test('entity tabs remain keyboard-operable and visible at 320 pixels', async ({ browser }) => {
  const { context, page } = await openFixture(browser, {
    role: 'owner',
    locale: 'ru',
    theme: 'dark',
    width: 320,
    height: 760,
    state: 'new',
  });
  try {
    await page.goto(`${russianOrigin}/catalogue/manage`);
    const tabs = page.locator('.entity-tabs button');
    await expect(tabs).toHaveCount(3);
    const items = page.locator('#catalogue-kind-items');
    const manufacturers = page.locator('#catalogue-kind-manufacturers');
    const seriesTab = page.locator('#catalogue-kind-series');
    await items.focus();
    await items.press('End');
    await expect(manufacturers).toBeFocused();
    await expect(manufacturers).toHaveAttribute('aria-selected', 'true');
    await expectHorizontallyVisible(page, manufacturers);
    await manufacturers.press('ArrowLeft');
    await expect(seriesTab).toBeFocused();
    await expect(seriesTab).toHaveAttribute('aria-selected', 'true');
    await expectHorizontallyVisible(page, seriesTab);
    await seriesTab.press('Home');
    await expect(items).toBeFocused();
    await expect(items).toHaveAttribute('aria-selected', 'true');
    await expectHorizontallyVisible(page, items);
    await expectNoOverflow(page);
  } finally {
    await context.close();
  }
});

async function openFixture(
  browser: Browser,
  scenario: BrowserCase,
): Promise<{ context: BrowserContext; page: Page; state: FixtureState }> {
  const context = await browser.newContext({
    colorScheme: scenario.theme,
    deviceScaleFactor: 1,
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    viewport: { width: scenario.width, height: scenario.height },
  });
  await context.addInitScript((theme: Theme) => {
    localStorage.setItem('oma-verstas.theme', theme);
  }, scenario.theme);
  const page = await context.newPage();
  const state = await mockWorkspace(page, scenario.role, scenario.locale);
  return { context, page, state };
}

async function mockWorkspace(page: Page, role: Role, locale: Locale): Promise<FixtureState> {
  const records = Array.from({ length: 24 }, (_, index): AuthoringRecord => ({
    id:
      index === 0
        ? firstItemId
        : `92000000-0000-4000-8000-${String(index + 100).padStart(12, '0')}`,
    manufacturer_id: manufacturerId,
    series_id: seriesId,
    brand_id: brandId,
    scale_id: scaleId,
    name:
      index === 0
        ? 'R2A long documented Catalogue record for responsive editing'
        : `R2A Catalogue record ${index + 1}`,
    display_name_en: index === 0 ? 'R2A documented model' : null,
    display_name_ru: index === 0 ? 'Документированная модель R2A' : null,
    description_en: null,
    description_ru: null,
    article_number: `R2A-${String(index + 1).padStart(2, '0')}`,
    issue_number: String(index + 1),
    prototype_model: `Prototype ${index + 1}`,
    colour_name: index === 0 ? 'Documented green' : null,
    release_date: null,
    display_order: index,
    editorial_state: index % 2 === 0 ? 'draft' : 'published',
    lock_version: 2,
    aliases: [],
  }));
  const state: FixtureState = {
    createBodies: [],
    getItemCalls: 0,
    nextUpdateFailure: null,
    publishCalls: 0,
    records,
    updateBodies: [],
  };

  await page.route('**/api/v1/**', (route) =>
    route.fulfill(json({ detail: { code: 'R2A_UNMOCKED_API' } }, 501)),
  );
  await page.route('**/health/live', (route) => route.fulfill(json({ status: 'ok' })));
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'r2a-browser-csrf', url: gatewayOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: `91000000-0000-4000-8000-00000000000${role === 'owner' ? '1' : role === 'reviewer' ? '2' : '3'}`,
        email: `${role}@example.test`,
        preferred_locale: locale,
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '91000000-0000-4000-8000-000000000010',
        default_collection_name: 'R2A Fixture Collection',
        is_owner_admin: role === 'owner',
        is_catalogue_reviewer: role === 'reviewer',
        is_community_moderator: false,
      }),
    ),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: true, community_network_enabled: false })),
  );
  await page.route('**/api/v1/direct-conversations/unread-count', (route) =>
    route.fulfill(json({ unread_conversation_count: 0 })),
  );
  await page.route('**/api/v1/notifications/unread-count', (route) =>
    route.fulfill(json({ unread_count: 0 })),
  );
  await page.route('**/api/v1/moderation/capabilities', (route) =>
    route.fulfill(json({ can_moderate_community: false })),
  );
  await page.route('**/api/v1/legal/acceptance', (route) =>
    route.fulfill(
      json({
        terms_version: '2026-10-17',
        privacy_policy_version: '2026-11-10',
        terms_accepted: true,
        privacy_policy_acknowledged: true,
      }),
    ),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: '91000000-0000-4000-8000-000000000010',
          name: 'R2A Fixture Collection',
          description: null,
          status: 'active',
          is_default: true,
          created_at: '2026-10-01T10:00:00Z',
          updated_at: '2026-10-01T10:00:00Z',
        },
      ]),
    ),
  );

  await page.route('**/api/v1/catalogue/overview', (route) =>
    route.fulfill(
      json({ manufacturer_count: 1, series_count: 1, item_count: 1, presentation_groups: [] }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturers?**', (route) =>
    route.fulfill(
      json({
        items: [
          {
            id: manufacturerId,
            name: manufacturer.name,
            display_name:
              locale === 'ru' ? manufacturer.display_name_ru : manufacturer.display_name_en,
            item_count: 1,
            series_count: 1,
            public_slug: 'r2a-fixture-models',
            created_at: '2026-10-01T10:00:00Z',
            updated_at: '2026-10-01T10:00:00Z',
          },
        ],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturer-groups', (route) =>
    route.fulfill(json({ items: [], total: 0 })),
  );
  await page.route('**/api/v1/catalogue/brands?**', (route) =>
    route.fulfill(
      json({ items: [{ id: brandId, name: 'R2A Brand' }], page: 1, page_size: 100, total: 1 }),
    ),
  );
  await page.route('**/api/v1/catalogue/series?**', (route) =>
    route.fulfill(
      json({
        items: [
          {
            id: seriesId,
            manufacturer_id: manufacturerId,
            name: series.name,
            display_name: locale === 'ru' ? series.display_name_ru : series.display_name_en,
            item_count: 1,
            created_at: '2026-10-01T10:00:00Z',
            updated_at: '2026-10-01T10:00:00Z',
          },
        ],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/scales?**', (route) =>
    route.fulfill(
      json({
        items: [
          {
            id: scaleId,
            denominator: 43,
            display_name: '1:43',
            created_at: '2026-10-01T10:00:00Z',
            updated_at: '2026-10-01T10:00:00Z',
          },
        ],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/items?**', (route) =>
    route.fulfill(
      json({
        items: [publicItem(records[0]!, locale)],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/progress', (route) => route.fulfill(json({ items: [] })));

  await page.route('**/api/v1/catalogue/authoring/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const method = request.method();
    if (role !== 'owner') {
      await route.fulfill(json({ detail: { code: 'ADMIN_FORBIDDEN' } }, 403));
      return;
    }
    if (path === `${authoringRoot}/overview`) {
      await route.fulfill(
        json({
          manufacturers: { published: 1 },
          series: { published: 1 },
          items: {
            draft: state.records.filter((row) => row.editorial_state === 'draft').length,
            published: state.records.filter((row) => row.editorial_state === 'published').length,
          },
        }),
      );
      return;
    }
    if (path === `${authoringRoot}/manufacturers`) {
      await route.fulfill(json([manufacturer]));
      return;
    }
    if (path === `${authoringRoot}/series`) {
      await route.fulfill(json([series]));
      return;
    }
    if (path === `${authoringRoot}/items/page`) {
      await route.fulfill(
        json({
          items: state.records.slice(0, 24),
          page: 1,
          page_size: 24,
          total: state.records.length,
        }),
      );
      return;
    }
    if (path === `${authoringRoot}/items` && method === 'GET') {
      await route.fulfill(json(state.records));
      return;
    }
    if (path === `${authoringRoot}/items` && method === 'POST') {
      const body = request.postDataJSON() as Record<string, unknown>;
      state.createBodies.push(body);
      const created: AuthoringRecord = {
        id: createdItemId,
        manufacturer_id: String(body['manufacturer_id']),
        series_id: typeof body['series_id'] === 'string' ? body['series_id'] : null,
        brand_id: typeof body['brand_id'] === 'string' ? body['brand_id'] : null,
        scale_id: typeof body['scale_id'] === 'string' ? body['scale_id'] : null,
        name: String(body['name']),
        display_name_en:
          typeof body['display_name_en'] === 'string' ? body['display_name_en'] : null,
        display_name_ru:
          typeof body['display_name_ru'] === 'string' ? body['display_name_ru'] : null,
        description_en: null,
        description_ru: null,
        article_number: null,
        issue_number: null,
        prototype_model: null,
        colour_name: null,
        release_date: null,
        display_order: 0,
        editorial_state: 'draft',
        lock_version: 1,
        aliases: [],
      };
      state.records.unshift(created);
      await route.fulfill(json(created, 201));
      return;
    }
    if (/\/(publish|archive)$/u.test(path) && method === 'POST') {
      state.publishCalls += 1;
      await route.fulfill(json({ detail: { code: 'R2A_UNEXPECTED_LIFECYCLE_ACTION' } }, 501));
      return;
    }
    const itemId = path.slice(`${authoringRoot}/items/`.length);
    const record = state.records.find((row) => row.id === itemId);
    if (!record) {
      await route.fulfill(json({ detail: { code: 'CATALOGUE_AUTHORING_NOT_FOUND' } }, 404));
      return;
    }
    if (method === 'GET') {
      state.getItemCalls += 1;
      await route.fulfill(json(record));
      return;
    }
    if (method === 'PATCH') {
      const body = request.postDataJSON() as Record<string, unknown>;
      state.updateBodies.push(body);
      if (state.nextUpdateFailure === 'unavailable') {
        state.nextUpdateFailure = null;
        await route.fulfill(json({ detail: { code: 'R2A_SYNTHETIC_UNAVAILABLE' } }, 503));
        return;
      }
      if (state.nextUpdateFailure === 'conflict') {
        state.nextUpdateFailure = null;
        record.display_name_en = 'Concurrent authoritative edit';
        record.lock_version += 1;
        await route.fulfill(
          json(
            {
              detail: {
                code: 'CATALOGUE_AUTHORING_VERSION_CONFLICT',
                lock_version: record.lock_version,
              },
            },
            409,
          ),
        );
        return;
      }
      for (const [key, value] of Object.entries(body)) {
        if (key !== 'expected_lock_version' && key in record) {
          (record as unknown as Record<string, unknown>)[key] = value;
        }
      }
      record.lock_version += 1;
      await route.fulfill(json(record));
      return;
    }
    await route.fulfill(json({ detail: { code: 'R2A_UNEXPECTED_AUTHORING_REQUEST' } }, 501));
  });
  await page.route('**/api/v1/catalogue/exports/materials/plan?**', (route) =>
    route.fulfill(json({ scope_item_count: 24, part_count: 1, part_size: 100 })),
  );
  await page.route('**/api/v1/catalogue/logos', (route) => route.fulfill(json([])));

  return state;
}

function publicItem(record: AuthoringRecord, locale: Locale): Record<string, unknown> {
  return {
    id: record.id,
    manufacturer: {
      id: manufacturerId,
      name: locale === 'ru' ? manufacturer.display_name_ru : manufacturer.display_name_en,
      display_name: locale === 'ru' ? manufacturer.display_name_ru : manufacturer.display_name_en,
      item_count: 1,
      series_count: 1,
      public_slug: 'r2a-fixture-models',
      created_at: '2026-10-01T10:00:00Z',
      updated_at: '2026-10-01T10:00:00Z',
    },
    brand: { id: brandId, name: 'R2A Brand' },
    series: {
      id: seriesId,
      manufacturer_id: manufacturerId,
      name: locale === 'ru' ? series.display_name_ru : series.display_name_en,
      public_slug: 'r2a-documented-series',
      created_at: '2026-10-01T10:00:00Z',
      updated_at: '2026-10-01T10:00:00Z',
    },
    scale: {
      id: scaleId,
      denominator: 43,
      display_name: '1:43',
      created_at: '2026-10-01T10:00:00Z',
      updated_at: '2026-10-01T10:00:00Z',
    },
    name: record.name,
    article_number: record.article_number,
    issue_number: record.issue_number,
    prototype_model: record.prototype_model,
    colour_name: record.colour_name,
    release_date: record.release_date,
    created_at: '2026-10-01T10:00:00Z',
    updated_at: '2026-10-01T10:00:00Z',
    aliases: [],
    merged_into_id: null,
    merged_at: null,
    primary_image: null,
    owned: false,
    wishlist_state: null,
    wishlist_item_id: null,
    catalogue_section: null,
  };
}

async function chooseManufacturer(page: Page): Promise<void> {
  const picker = page
    .locator('.record-editor app-searchable-picker input[role="combobox"]')
    .first();
  await picker.fill('R2A Fixture');
  await page.getByRole('option', { name: /R2A Fixture Models/u }).click();
}

async function visibleNavigation(page: Page, width: number) {
  if (width <= 1024) {
    await page.locator('.mobile-menu-button').click();
    const drawer = page.locator('#mobile-navigation');
    await expect(drawer).toBeVisible();
    return drawer;
  }
  const sidebar = page.locator('.app-sidebar .shell-navigation');
  await expect(sidebar).toBeVisible();
  return sidebar;
}

async function expectOwnerNavigation(navigation: Locator): Promise<void> {
  for (const suffix of [
    '/catalogue/manage',
    '/catalogue/media',
    '/catalogue/media-review',
    '/catalogue/duplicates',
    '/catalogue/logos',
  ]) {
    const link = navigation.locator(`.nav-group a[href$="${suffix}"]`);
    await expect(link).toHaveCount(1);
    await expect(link).toBeVisible();
  }
}

async function expectRoleNavigation(
  navigation: Locator,
  role: 'ordinary' | 'reviewer',
): Promise<void> {
  const ownerOnly = ['/catalogue/manage', '/catalogue/media', '/catalogue/logos'];
  for (const suffix of ownerOnly) {
    await expect(navigation.locator(`.nav-group a[href$="${suffix}"]`)).toHaveCount(0);
  }
  for (const suffix of ['/catalogue/media-review', '/catalogue/duplicates']) {
    await expect(navigation.locator(`.nav-group a[href$="${suffix}"]`)).toHaveCount(
      role === 'reviewer' ? 1 : 0,
    );
  }
}

async function expectRequiredDraftState(page: Page, locale: Locale): Promise<void> {
  const editor = page.locator('.record-editor');
  await expect(editor.locator('#record-name')).toHaveAttribute('required', '');
  await expect(editor.locator('#record-name')).toHaveAttribute(
    'aria-describedby',
    'catalogue-canonical-name-note',
  );
  await expect(editor.locator('#catalogue-canonical-name-note')).toBeVisible();
  await expect(
    editor.locator('app-searchable-picker input[role="combobox"]').first(),
  ).toHaveAttribute('aria-required', 'true');
  await expect(editor.locator('button[type="submit"]')).toBeDisabled();
  await expect(editor.locator('#catalogue-save-requirement')).toContainText(
    locale === 'en'
      ? /manufacturer.{0,100}(required|choose)|(required|choose).{0,100}manufacturer/iu
      : /(изготовител|производител).{0,100}(обязател|выбер)|(обязател|выбер).{0,100}(изготовител|производител)/iu,
  );
}

async function expectEditorFocusedAndVisible(page: Page): Promise<void> {
  const heading = page.locator('.editor-heading h2[tabindex="-1"]');
  await expect(heading).toBeFocused();

  const result = await page.locator('.record-editor').evaluate((editor) => {
    const bounds = editor.getBoundingClientRect();
    return {
      visible: bounds.top < innerHeight && bounds.bottom > 0,
    };
  });
  expect(result.visible).toBe(true);
}

async function expectHorizontallyVisible(page: Page, locator: Locator): Promise<void> {
  const result = await locator.evaluate((element) => {
    const bounds = element.getBoundingClientRect();
    return { left: bounds.left, right: bounds.right, viewport: innerWidth };
  });
  expect(result.left).toBeGreaterThanOrEqual(-1);
  expect(result.right).toBeLessThanOrEqual(result.viewport + 1);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const width = await page.evaluate(() => {
    const client = document.documentElement.clientWidth;
    return {
      client,
      scroll: document.documentElement.scrollWidth,
      offenders: [...document.querySelectorAll<HTMLElement>('body *')]
        .map((element) => {
          const bounds = element.getBoundingClientRect();
          return {
            selector: `${element.tagName.toLowerCase()}${element.id ? `#${element.id}` : ''}${
              element.classList.length ? `.${[...element.classList].join('.')}` : ''
            }`,
            left: Math.round(bounds.left),
            right: Math.round(bounds.right),
            width: Math.round(bounds.width),
          };
        })
        .filter(({ left, right }) => left < -1 || right > client + 1)
        .slice(0, 12),
    };
  });
  expect(
    width.scroll,
    `Horizontal overflow: ${JSON.stringify(width.offenders)}`,
  ).toBeLessThanOrEqual(width.client + 1);
}

async function expectAccessible(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

function origin(locale: Locale): string {
  return locale === 'ru' ? russianOrigin : englishOrigin;
}
