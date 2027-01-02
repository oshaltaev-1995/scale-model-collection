import { expect, test } from '@playwright/test';

import { mockSharedAuthenticatedApis } from './api-fixtures';
import { russianOrigin } from './environment';

test.use({ hasTouch: false, isMobile: false, viewport: { width: 1440, height: 900 } });

test(
  'Model links on navy match the header hover colour',
  { tag: '@web-release' },
  async ({ page }) => {
    const manufacturer = {
      id: '93000000-0000-4000-8000-000000000010',
      name: 'Досуг',
      item_count: 1,
    };
    const item = {
      id: '93000000-0000-4000-8000-000000000001',
      manufacturer,
      name: 'Нива',
      aliases: [],
      primary_image: null,
    };
    const copy = {
      id: '93000000-0000-4000-8000-000000000020',
      catalogue_item_id: item.id,
      name: item.name,
      manufacturer: manufacturer.name,
      manufacturer_id: manufacturer.id,
    };
    const listing = { page: 1, total: 1, page_size: 24 };
    await page.route('**/api/v1/**', (route) => route.fulfill({ json: [] }));
    await mockSharedAuthenticatedApis(page);
    await page.route('**/api/v1/auth/me', (route) =>
      route.fulfill({
        json: {
          id: '93000000-0000-4000-8000-000000000030',
          email: 'collector@example.test',
          preferred_locale: 'ru',
          status: 'active',
          default_collection_id: '93000000-0000-4000-8000-000000000040',
        },
      }),
    );
    await page.route('**/api/v1/catalogue/discovery', (route) =>
      route.fulfill({
        json: { manufacturers: [manufacturer], popular_models: [item], selection: 'curated' },
      }),
    );
    await page.route('**/api/v1/catalogue/items/' + item.id, (route) =>
      route.fulfill({ json: item }),
    );
    await page.route('**/api/v1/wishlist**', (route) =>
      route.fulfill({ json: { ...listing, items: [{ ...copy, state: 'active' }] } }),
    );
    await page.route('**/api/v1/search/shelf?**', (route) =>
      route.fulfill({ json: { ...listing, items: [copy], manufacturers: [manufacturer.name] } }),
    );

    const checkLink = async (target: string, label = target) => {
      await page.locator(target).hover();
      await expect(page.locator(label)).toHaveCSS('color', 'rgb(218, 84, 88)');
    };
    await page.goto(russianOrigin + '/');
    await checkLink('.main-navigation > a');
    await checkLink('.manufacturer-card', '.manufacturer-card strong');
    await checkLink('.catalogue-card', '.catalogue-card strong');
    await page.locator('.catalogue-card').click();
    await checkLink('.record-maker');
    await page.goto(russianOrigin + '/wishlist');
    await checkLink('.card-open-link', '.wishlist-card h3');
    await page.goto(russianOrigin + '/collections');
    await checkLink('.model', '.model h4');
  },
);
