import { expect, Page, test } from '@playwright/test';

import { englishOrigin, russianOrigin } from './environment';
import { capturePhase4, expectPhase4Accessible } from './phase4-review';

const ownerId = '10000000-0000-4000-8000-000000000037';
const makerId = '80000000-0000-4000-8000-000000000001';
const seriesId = '81000000-0000-4000-8000-000000000001';
const pixel = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==';

const json = (body: unknown, status = 200) => ({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
});

function item(index: number) {
  const suffix = String(index).padStart(2, '0');
  const id = `82000000-0000-4000-8000-0000000000${suffix}`;
  const hasImage = index !== 24;
  return {
    id,
    name:
      index === 23
        ? 'ГАЗ-24-02 Аэрофлот — длинное название специального выпуска'
        : `ГАЗ-24 выпуск ${index}`,
    display_name_ru: `ГАЗ-24 выпуск ${index}`,
    issue_number: String(index),
    article_number: `AL-${suffix}`,
    manufacturer_id: makerId,
    manufacturer_name: 'DeAgostini',
    series_id: seriesId,
    series_name: 'Автолегенды СССР',
    presentation_group: null,
    review_state: hasImage
      ? index === 2
        ? 'replacement_required'
        : 'requires_review'
      : 'no_image',
    selection: hasImage
      ? {
          media_id: `83000000-0000-4000-8000-0000000000${suffix}`,
          attempt_id: `84000000-0000-4000-8000-0000000000${suffix}`,
          content_sha256: 'a'.repeat(64),
          selection_fingerprint: `${index.toString(16).padStart(2, '0')}${'b'.repeat(62)}`,
          processing_status: index === 3 ? 'hidden' : 'approved',
          thumbnail_url: pixel,
          detail_url: pixel,
        }
      : null,
    decision:
      index === 2
        ? {
            id: '85000000-0000-4000-8000-000000000002',
            decision: 'replacement_required',
            comment: 'Wrong service execution',
            decision_source: 'catalogue_reviewer',
            reviewer_user_id: ownerId,
            source_ref: null,
            selection_fingerprint: `02${'b'.repeat(62)}`,
          }
        : null,
    public_state: 'withheld',
    public_reason: hasImage ? 'no_matching_complete_cohort_publication' : 'no_current_selection',
  };
}

async function mockReviewWorkspace(page: Page): Promise<ReturnType<typeof item>[]> {
  const items = Array.from({ length: 24 }, (_, index) => item(index + 1));
  await page.route('**/api/v1/**', (route) => route.fulfill(json({ detail: 'unmocked' }, 501)));
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'review-csrf', url: englishOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: ownerId,
        email: 'owner@example.test',
        preferred_locale: route.request().headers()['x-oma-locale'] === 'ru' ? 'ru' : 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '20000000-0000-4000-8000-000000000013',
        default_collection_name: 'My Collection',
        is_owner_admin: true,
        is_catalogue_reviewer: true,
        is_community_moderator: false,
      }),
    ),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: true, community_network_enabled: true })),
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
        privacy_policy_version: '2026-10-17',
        terms_accepted: true,
        privacy_policy_acknowledged: true,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/manufacturers**', (route) =>
    route.fulfill(
      json({
        items: [{ id: makerId, name: 'DeAgostini', created_at: '', updated_at: '' }],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/series**', (route) =>
    route.fulfill(
      json({
        items: [
          {
            id: seriesId,
            manufacturer_id: makerId,
            name: 'Автолегенды СССР',
            created_at: '',
            updated_at: '',
          },
        ],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/review/illustrations/items?**', (route) =>
    route.fulfill(
      json({
        items,
        page: 1,
        page_size: 24,
        total: 24,
        summary: {
          scope_kind: 'series',
          scope_key: seriesId,
          search_applied: false,
          item_count: 24,
          suitable_count: 0,
          requires_review_count: 22,
          replacement_required_count: 1,
          no_image_count: 1,
          published_count: 0,
        },
        cohort: {
          scope_kind: 'series',
          scope_key: seriesId,
          item_count: 24,
          ready_count: 0,
          missing_count: 1,
          requires_review_count: 22,
          replacement_required_count: 1,
          readiness_fingerprint: 'c'.repeat(64),
          ready: false,
          published: false,
        },
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/review/illustrations/items/${items[0]?.id}`, (route) =>
    route.fulfill(
      json({
        ...items[0],
        media_history: [
          {
            source: 'catalogue_media',
            id: '83000000-0000-4000-8000-000000000099',
            status: 'hidden',
            content_sha256: 'd'.repeat(64),
            is_primary: false,
            url: pixel,
            created_at: '2026-10-01T10:00:00Z',
          },
        ],
        decision_history: [],
        related_releases: [
          {
            catalogue_item_id: items[1]?.id,
            name: items[1]?.name,
            illustration_job_id: '86000000-0000-4000-8000-000000000001',
          },
        ],
      }),
    ),
  );
  await page.route(`**/api/v1/catalogue/review/illustrations/cohorts/series/${seriesId}`, (route) =>
    route.fulfill(
      json({
        scope_kind: 'series',
        scope_key: seriesId,
        item_count: 24,
        ready_count: 0,
        missing_count: 1,
        requires_review_count: 22,
        replacement_required_count: 1,
        readiness_fingerprint: 'c'.repeat(64),
        ready: false,
        published: false,
      }),
    ),
  );
  await page.route('**/api/v1/catalogue/review/illustrations/items/*/decision', (route) =>
    route.fulfill(
      json({
        id: '85000000-0000-4000-8000-000000000001',
        decision: 'suitable',
        comment: null,
        decision_source: 'owner',
        reviewer_user_id: ownerId,
        source_ref: null,
        selection_fingerprint: items[0]?.selection?.selection_fingerprint,
      }),
    ),
  );
  return items;
}

test('ordinary Catalogue media route redirects to text contributions', async ({ page }) => {
  await page.route('**/api/v1/**', (route) => route.fulfill(json({ detail: 'unmocked' }, 501)));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: '10000000-0000-4000-8000-000000000036',
        email: 'collector@example.test',
        preferred_locale: 'en',
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: null,
        default_collection_name: null,
        is_owner_admin: false,
        is_catalogue_reviewer: false,
      }),
    ),
  );
  await page.route('**/api/v1/runtime-capabilities', (route) =>
    route.fulfill(json({ messaging_exchange_enabled: true, community_network_enabled: true })),
  );
  await page.route('**/api/v1/catalogue-contributions**', (route) =>
    route.fulfill(json({ items: [], page: 1, page_size: 20, total: 0 })),
  );

  await page.goto(`${englishOrigin}/catalogue/media`);
  await expect(page).toHaveURL(/\/en\/catalogue\/contributions$/);
  await expect(page.getByRole('heading', { name: 'Catalogue contributions' })).toBeVisible();
  await expect(page.getByText('Image file')).toHaveCount(0);
});

test('owner reviews a 24-release series grid and exact release detail across viewports', async ({
  page,
}) => {
  const items = await mockReviewWorkspace(page);
  await page.addInitScript(() => {
    if (!localStorage.getItem('oma-verstas.theme')) {
      localStorage.setItem('oma-verstas.theme', 'light');
    }
  });
  await page.setViewportSize({ width: 1440, height: 1100 });
  await page.goto(`${englishOrigin}/catalogue/media-review?maker=${makerId}&series=${seriesId}`);
  await expect(page.getByRole('heading', { name: 'Illustration review' })).toBeVisible();
  await expect(page.locator('.review-card')).toHaveCount(24);
  await expect(page.locator('.review-card [data-state="no_image"]')).toBeVisible();
  await expect(page.locator('.review-card [data-state="replacement_required"]')).toBeVisible();
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'catalogue-illustration-grid-en-light-desktop.png');

  await page.locator('.review-card').first().click();
  await expect(page).toHaveURL(new RegExp(`item=${items[0]?.id}`));
  await expect(page.getByRole('heading', { name: items[0]?.name })).toBeVisible();
  await expect(page.getByText('Alternative media')).toBeVisible();
  await expect(page.getByText('hidden')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Publish complete cohort' })).toBeDisabled();
  await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'dark'));
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expectPhase4Accessible(page);
  await capturePhase4(page, 'catalogue-illustration-detail-en-dark-desktop.png');

  await page.getByRole('button', { name: 'Back to review grid' }).click();
  await expect(page.locator(`#review-item-${items[0]?.id}`)).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.locator(`#review-item-${items[1]?.id}`)).toBeFocused();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${russianOrigin}/catalogue/media-review?maker=${makerId}&series=${seriesId}`);
  await expect(page.getByRole('heading', { name: 'Проверка изображений' })).toBeVisible();
  await expect(page.locator('.review-card')).toHaveCount(24);
  await expect(page.getByText('Выбранная серия')).toBeVisible();
  await page.locator('.review-card').first().click();
  await expect(page.getByText('Другие медиа')).toBeVisible();
  await expect(page.getByText('История решений')).toHaveCount(0);
  await page.getByRole('button', { name: 'Вернуться к сетке проверки' }).click();
  await expect(page.locator(`#review-item-${items[0]?.id}`)).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    await page.evaluate(() => document.documentElement.clientWidth + 1),
  );
  await capturePhase4(page, 'catalogue-illustration-grid-ru-dark-mobile.png');
});
