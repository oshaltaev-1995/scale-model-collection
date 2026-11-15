import { expect, Page, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { englishOrigin, russianOrigin } from './environment';

const collectionId = 'collection-p2-4';
const itemId = 'item-p2-4-authoritative';
const catalogueLabel = 'Москвич-407 — DeAgostini · Автолегенды СССР · #1 · Красный';

const collection = {
  id: collectionId,
  name: 'My Collection',
  description: null,
  is_default: true,
  slug: 'my-collection',
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
  archived_at: null,
  item_count: 0,
  duplicate_count: 0,
};

const item = {
  id: itemId,
  collection_id: collectionId,
  catalogue_item_id: null as string | null,
  name: 'Quick captured model',
  lifecycle_status: 'owned',
  holding_role: 'collection',
  vehicle_type: null,
  prototype_brand: null,
  prototype_model: null,
  model_manufacturer: null,
  model_number: null,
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
  archived_at: null,
  deleted_at: null,
  purge_after: null,
  primary_media_id: null,
  primary_thumbnail_url: null,
  primary_thumbnail_expires_at: null,
};

async function mockWorkspace(
  page: Page,
  failFirstCreate = false,
  linkedCatalogue = false,
): Promise<() => number> {
  await mockSharedAuthenticatedApis(page);
  let createAttempts = 0;
  let currentItem = {
    ...item,
    catalogue_item_id: linkedCatalogue ? 'catalogue-p3-1' : null,
  };
  const tags = [
    {
      id: 'tag-favourite',
      name: 'Favourite',
      created_at: '2026-08-29T08:00:00Z',
      updated_at: '2026-08-29T08:00:00Z',
      usage_count: 1,
    },
    {
      id: 'tag-ussr',
      name: 'СССР',
      created_at: '2026-08-29T08:00:00Z',
      updated_at: '2026-08-29T08:00:00Z',
      usage_count: 0,
    },
  ];
  let assigned = [{ id: tags[0].id, name: tags[0].name }];
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'browser-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{}' }),
  );
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'owner-p2-4',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: collectionId,
        default_collection_name: 'My Collection',
      }),
    }),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([collection]),
    }),
  );
  await page.route(`**/api/v1/collections/${collectionId}/items**`, async (route) => {
    if (route.request().method() === 'POST') {
      createAttempts += 1;
      if (failFirstCreate && createAttempts === 1) {
        await route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: '{"detail":{"code":"SYNTHETIC_RETRY"}}',
        });
      } else {
        await route.fulfill({
          status: 201,
          contentType: 'application/json',
          body: JSON.stringify(currentItem),
        });
      }
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [currentItem], page: 1, page_size: 24, total: 1 }),
    });
  });
  for (const path of [
    `**/api/v1/collections/${collectionId}/categories`,
    `**/api/v1/collections/${collectionId}/characteristics`,
    `**/api/v1/items/${itemId}/characteristics`,
    `**/api/v1/items/${itemId}/packaging`,
    `**/api/v1/items/${itemId}/valuations`,
    `**/api/v1/items/${itemId}/dispositions`,
    `**/api/v1/items/${itemId}/custom-events`,
    `**/api/v1/items/${itemId}/timeline`,
    `**/api/v1/items/${itemId}/media`,
  ]) {
    await page.route(path, (route) =>
      route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }),
    );
  }
  await page.route(`**/api/v1/items/${itemId}/acquisition`, (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: 'null' }),
  );
  await page.route('**/api/v1/catalogue/items/catalogue-p3-1', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        id: 'catalogue-p3-1',
        manufacturer: {
          id: 'manufacturer-p3-1',
          name: 'DeAgostini',
          created_at: '2026-08-31T10:00:00Z',
          updated_at: '2026-08-31T10:00:00Z',
        },
        brand: { id: 'brand-p3-1', name: 'Москвич' },
        series: {
          id: 'series-p3-1',
          manufacturer_id: 'manufacturer-p3-1',
          name: 'Автолегенды СССР',
          created_at: '2026-08-31T10:00:00Z',
          updated_at: '2026-08-31T10:00:00Z',
        },
        scale: {
          id: 'scale-p3-1',
          denominator: 43,
          display_name: '1:43',
          created_at: '2026-08-31T10:00:00Z',
          updated_at: '2026-08-31T10:00:00Z',
        },
        name: 'Москвич-407',
        article_number: null,
        issue_number: '1',
        prototype_model: '407',
        colour_name: 'Красный',
        release_date: null,
        created_at: '2026-08-31T10:00:00Z',
        updated_at: '2026-08-31T10:00:00Z',
        aliases: ['Moskvich 407'],
      }),
    }),
  );
  await page.route('**/api/v1/catalogue/items/catalogue-p3-1/provenance', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        requested_catalogue_item_id: 'catalogue-p3-1',
        catalogue_item_id: 'catalogue-p3-1',
        summary: {
          fact_count: 5,
          supported_fact_count: 5,
          unsupported_fact_count: 0,
          conflicting_fact_count: 0,
          multiple_source_fact_count: 0,
          assertion_count: 5,
          truncated: false,
        },
        facts: [
          {
            fact_key: 'name',
            current_value: 'Москвич-407',
            status: 'supported',
            supporting_source_count: 1,
            evidence: [
              {
                id: 'assertion-p3-7',
                value: 'Москвич-407',
                supports_current_value: true,
                origin: 'external_dataset',
                status: 'supported',
                source_title: 'Issue schedule',
                source_reference: 'issue:1',
                source_url: 'https://example.test/issue-1',
                source_record_id: 'source-record-p3-7',
                contribution_id: null,
                created_at: '2026-09-16T10:00:00Z',
              },
            ],
          },
        ],
        specialized_evidence: {
          variants: 0,
          article_assignments: 0,
          price_evidence: 0,
          production_assignments: 0,
        },
        media_provenance_separate: true,
      }),
    }),
  );
  await page.route(`**/api/v1/items/${itemId}/catalogue-suggestions`, (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        state: currentItem.catalogue_item_id ? 'linked' : 'unlinked',
        suggestions: currentItem.catalogue_item_id
          ? []
          : [
              {
                catalogue_item: {
                  id: 'catalogue-p3-1',
                  manufacturer: 'DeAgostini',
                  brand: 'Москвич',
                  series: 'Автолегенды СССР',
                  scale: '1:43',
                  name: 'Москвич-407',
                  article_number: null,
                  issue_number: '1',
                  prototype_model: '407',
                  colour_name: 'Красный',
                  release_date: null,
                },
                strength: 'strong',
                ambiguous: false,
                reasons: ['exact_series_issue', 'scale_match'],
              },
            ],
      }),
    }),
  );
  await page.route(`**/api/v1/items/${itemId}/catalogue-link`, async (route) => {
    currentItem = {
      ...currentItem,
      catalogue_item_id: (route.request().postDataJSON() as { catalogue_item_id: string | null })
        .catalogue_item_id,
    };
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(currentItem),
    });
  });
  await page.route(`**/api/v1/items/${itemId}/tags`, async (route) => {
    if (route.request().method() === 'PUT') {
      const input = route.request().postDataJSON() as { tag_ids: string[] };
      assigned = input.tag_ids.map((id) => {
        const tag = tags.find((candidate) => candidate.id === id)!;
        return { id: tag.id, name: tag.name };
      });
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(assigned),
    });
  });
  await page.route('**/api/v1/tags**', async (route) => {
    if (route.request().method() === 'POST') {
      const input = route.request().postDataJSON() as { name: string };
      const created = {
        id: 'tag-created',
        name: input.name,
        created_at: '2026-08-29T08:01:00Z',
        updated_at: '2026-08-29T08:01:00Z',
        usage_count: 0,
      };
      tags.push(created);
      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify(created),
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(tags),
    });
  });
  await page.route(new RegExp(`/api/v1/items/${itemId}(?:\\?.*)?$`, 'u'), (route) => {
    if (route.request().method() === 'PATCH') {
      currentItem = {
        ...currentItem,
        ...(route.request().postDataJSON() as Record<string, unknown>),
      };
    }
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(currentItem),
    });
  });
  return () => createAttempts;
}

async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    clientWidth: document.documentElement.clientWidth,
    scrollWidth: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth + 1);
}

test('P2.4 Quick Add shows a local error, retains its draft, and retries to the returned item id', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const attempts = await mockWorkspace(page, true);
  await page.goto(`${englishOrigin}/collections`);

  const trigger = page.getByRole('button', { name: /^(Quick Add|Add manually)$/u });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Add an item' });
  const name = dialog.getByLabel('Item name');
  await expect(name).toBeFocused();
  await name.fill('Quick captured model');
  await dialog.getByRole('button', { name: 'Save', exact: true }).click();

  await expect(dialog.getByRole('alert')).toHaveText('Could not save the item.');
  await expect(name).toHaveValue('Quick captured model');
  await dialog.getByRole('button', { name: 'Save', exact: true }).click();

  await expect(page).toHaveURL((url) => url.pathname === `/en/items/${itemId}`);
  await expect(page.getByRole('heading', { name: 'Quick captured model' })).toBeVisible();
  expect(attempts()).toBe(2);
  await expectNoHorizontalOverflow(page);
});

test('P2.4 Quick Add keeps phone focus contained and returns it after Escape', async ({ page }) => {
  await mockWorkspace(page);
  await page.goto(`${englishOrigin}/collections`);

  const trigger = page.getByRole('button', { name: /^(Quick Add|Add manually)$/u });
  await trigger.focus();
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Add an item' });
  await expect(dialog.getByLabel('Item name')).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(dialog.getByLabel('Target collection')).toBeFocused();
  await expectNoHorizontalOverflow(page);

  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(trigger).toBeFocused();
});

test('post-Phase-2 visual shade is optional, saved explicitly, and reset to automatic', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await mockWorkspace(page);
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();

  await page.getByLabel('Colour', { exact: true }).fill('Green');
  const picker = page.getByLabel('Choose shade');
  await expect(picker).toHaveAttribute('type', 'color');
  await picker.fill('#123abc');
  await expect(page.getByRole('button', { name: 'Reset shade' })).toBeVisible();
  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByText('Overview saved.', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'More item actions' })).toBeFocused();
  await expect(page.locator('.item-summary .colour-swatch')).toHaveCSS(
    'background-color',
    'rgb(18, 58, 188)',
  );

  await page.goto(`${englishOrigin}/collections`);
  const card = page.locator('.item-card').filter({ hasText: 'Quick captured model' });
  await expect(card.locator('.colour-value')).toContainText('Green');
  await expect(card.locator('.colour-swatch')).toHaveCSS('background-color', 'rgb(18, 58, 188)');
  await card.getByRole('link', { name: 'Quick captured model' }).click();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();

  await page.getByRole('button', { name: 'Reset shade' }).click();
  await expect(page.getByRole('button', { name: 'Reset shade' })).toHaveCount(0);
  await expect(page.getByLabel('Colour', { exact: true })).toHaveValue('Green');
  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByText('Overview saved.', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'More item actions' })).toBeFocused();
  await expect(page.locator('.item-summary .colour-swatch')).toHaveCSS(
    'background-color',
    'rgb(82, 118, 91)',
  );
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 412, height: 915 });
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 1280, height: 900 });
  await expectNoHorizontalOverflow(page);
});

test('P3.1 linked Catalogue reference unlinks by keyboard without changing the Item', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await mockWorkspace(page, false, true);
  await page.goto(`${englishOrigin}/items/${itemId}`);

  await expect(page.getByRole('heading', { name: 'Catalogue' })).toBeVisible();
  const catalogueLink = page.getByRole('link', { name: catalogueLabel, exact: true });
  await expect(catalogueLink).toBeVisible();
  await expect(catalogueLink).toHaveAttribute('href', '/en/catalogue/items/catalogue-p3-1');
  await expect(page.getByText('Source-backed')).toBeVisible();
  await page.getByText('Sources', { exact: true }).click();
  await expect(page.getByRole('link', { name: 'Issue schedule' })).toBeVisible();
  const unlink = page.getByRole('button', { name: 'Unlink' });
  await unlink.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Not linked')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Quick captured model' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
  await page.setViewportSize({ width: 412, height: 915 });
  await expectNoHorizontalOverflow(page);
});

test('P3.3 suggestion requires confirmation and unlink preserves the physical Item', async ({
  page,
}) => {
  await mockWorkspace(page);
  await page.goto(`${englishOrigin}/items/${itemId}`);

  await expect(page.getByText('Strong match')).toBeVisible();
  await expect(page.getByText(catalogueLabel, { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Quick captured model' })).toBeVisible();
  await page.getByRole('button', { name: 'Link reference' }).click();
  await expect(page.getByRole('button', { name: 'Unlink' })).toBeVisible();
  await expect(page.getByText('Catalogue reference linked.')).toBeVisible();

  await page.getByRole('button', { name: 'Unlink' }).click();
  await expect(page.getByText('Not linked')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Quick captured model' })).toBeVisible();
  await expect(page.getByText('Strong match')).toBeVisible();
});

test('P3.1 Catalogue reference is localized in Russian while catalogue data stays unchanged', async ({
  page,
}) => {
  await mockWorkspace(page, false, true);
  await page.goto(`${russianOrigin}/items/${itemId}`);

  await expect(page.getByRole('heading', { name: 'Каталог' })).toBeVisible();
  const catalogueLink = page.getByRole('link', { name: catalogueLabel, exact: true });
  await expect(catalogueLink).toBeVisible();
  await expect(catalogueLink).toHaveAttribute('href', '/ru/catalogue/items/catalogue-p3-1');
  await expect(page.getByRole('button', { name: 'Отвязать' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

test('P2.9 Item Tags load, create explicitly, assign authoritatively, and wrap on phone', async ({
  page,
}) => {
  await mockWorkspace(page);
  await page.goto(`${englishOrigin}/items/${itemId}`);
  await expect(page.getByLabel('Assigned Tags')).toContainText('Favourite');
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();
  const tagsEditor = page.locator('details.edit-disclosure').filter({ hasText: 'Tags' }).first();
  await tagsEditor.locator('summary').first().click();
  await tagsEditor.getByLabel('СССР').check();
  await tagsEditor.getByLabel('Tag name').first().fill('Реставрация — длинная метка');
  await tagsEditor.getByRole('button', { name: 'Create Tag' }).click();
  await expect(tagsEditor.getByRole('status')).toContainText('created and selected');
  await tagsEditor.getByRole('button', { name: 'Save Tags' }).click();
  await expect(tagsEditor.getByRole('status')).toContainText('Tags saved');
  await expect(tagsEditor.getByLabel('Selected Tags')).toContainText('Реставрация — длинная метка');
  await expectNoHorizontalOverflow(page);
});
