import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

type Locale = 'en' | 'ru';
type Role = 'owner' | 'reviewer';
type Theme = 'light' | 'dark';

interface Scenario {
  height: number;
  locale: Locale;
  role: Role;
  theme: Theme;
  width: number;
}

const gatewayOrigin = new URL(englishOrigin).origin;
const evidenceDirectory = process.env['SMC_R2D1_EVIDENCE_DIR'];
const survivorId = '72d10000-0000-4000-8000-000000000001';
const duplicateId = '72d10000-0000-4000-8000-000000000002';
const previewSha = 'a'.repeat(64);

const survivor = item(survivorId, 'Moskvich 408 documented edition', '408-01', '12');
const duplicate = item(duplicateId, 'Moskvich 408 alternate record', '408-ALT', '12');

test.describe.configure({ mode: 'serial' });

test('Owner and Reviewer get a responsive, readable duplicate comparison', async ({ browser }) => {
  test.setTimeout(120_000);
  const scenarios: Scenario[] = [
    { role: 'owner', locale: 'en', theme: 'light', width: 1440, height: 1000 },
    { role: 'owner', locale: 'ru', theme: 'dark', width: 768, height: 1024 },
    { role: 'owner', locale: 'en', theme: 'dark', width: 390, height: 844 },
    { role: 'owner', locale: 'ru', theme: 'light', width: 320, height: 760 },
    { role: 'reviewer', locale: 'ru', theme: 'light', width: 390, height: 844 },
  ];

  for (const scenario of scenarios) {
    const { context, page } = await openFixture(browser, scenario);
    try {
      await page.goto(
        `${origin(scenario.locale)}/catalogue/duplicates?catalogueItemId=${survivorId}`,
      );
      await expect(page.locator('.selected-record').first()).toContainText(survivor.name);
      await expect(page.getByText('No deterministic candidates found.')).toHaveCount(0);

      const duplicatePicker = page.locator('.record-pickers > section').nth(1);
      await duplicatePicker.locator('input').fill('Moskvich 408');
      await duplicatePicker.getByRole('button').click();
      await duplicatePicker.locator('select').selectOption(duplicateId);
      await expect(page.locator('.comparison').first()).toBeVisible();
      await expectNoOverflow(page);
      await capture(
        page,
        `01-selection-${scenario.role}-${scenario.locale}-${scenario.theme}-${scenario.width}.png`,
      );

      await page.getByRole('button', { name: /Preview merge|Предпросмотр объединения/u }).click();
      const preview = page.locator('[aria-labelledby="preview-heading"]');
      await expect(preview).toBeVisible();
      await expect(preview.locator('.record-image img')).toHaveCount(2);
      await expect(preview).toContainText(
        scenario.locale === 'ru'
          ? 'Опубликованное изображение дубликата не станет публичным изображением основной записи'
          : "The image published for the duplicate will not become the keeper's public image",
      );
      await expect(preview.locator('.technical-disclosure')).not.toHaveAttribute('open', '');
      await expectNoOverflow(page);
      await preview.scrollIntoViewIfNeeded();
      await capture(
        page,
        `02-preview-${scenario.role}-${scenario.locale}-${scenario.theme}-${scenario.width}.png`,
      );
      await preview.locator('.media-consequences').scrollIntoViewIfNeeded();
      await capture(
        page,
        `02b-consequences-${scenario.role}-${scenario.locale}-${scenario.theme}-${scenario.width}.png`,
      );

      if (scenario.role === 'owner') {
        await page.locator('textarea[name="reason"]').fill('Independent source evidence checked.');
        await page.locator('input[name="confirmed"]').check();
        const trigger = preview.locator('button.danger');
        await expect(trigger).toBeEnabled();
        await trigger.click();
        const dialog = page.getByRole('dialog');
        await expect(dialog).toBeVisible();
        await expect(dialog.locator('#merge-confirm-action')).toBeFocused();
        await capture(
          page,
          `03-confirm-${scenario.locale}-${scenario.theme}-${scenario.width}.png`,
        );
        await page.keyboard.press('Escape');
        await expect(dialog).toBeHidden();
        await expect(trigger).toBeFocused();
      } else {
        await expect(preview.locator('textarea[name="reason"]')).toHaveCount(0);
        await expect(preview.locator('button.danger')).toHaveCount(0);
        const readOnly = preview.getByText(/Финальное решение/u);
        await expect(readOnly).toBeVisible();
        await readOnly.scrollIntoViewIfNeeded();
        await capture(page, '04-reviewer-read-only-ru-light-390.png');
      }

      if (scenario.width === 1440) await expectAccessible(page);
    } finally {
      await context.close();
    }
  }
});

async function openFixture(
  browser: Browser,
  scenario: Scenario,
): Promise<{ context: BrowserContext; page: Page }> {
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
  await mockApplication(page, scenario);
  return { context, page };
}

async function mockApplication(page: Page, scenario: Scenario): Promise<void> {
  const json = (body: unknown, status = 200) => ({
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  });
  await page.route('**/api/v1/**', (route) =>
    route.fulfill(json({ detail: { code: 'R2D1_UNMOCKED_API' } }, 501)),
  );
  await page
    .context()
    .addCookies([{ name: 'XSRF-TOKEN', value: 'r2d1-visual-csrf', url: gatewayOrigin }]);
  await page.route('**/api/v1/auth/csrf', (route) => route.fulfill(json({ code: 'ready' })));
  await page.route('**/api/v1/auth/me', (route) =>
    route.fulfill(
      json({
        id: `72d10000-0000-4000-8000-00000000000${scenario.role === 'owner' ? '3' : '4'}`,
        email: `${scenario.role}@r2d1.test`,
        preferred_locale: scenario.locale,
        preferred_currency: 'EUR',
        status: 'active',
        default_collection_id: '72d10000-0000-4000-8000-000000000010',
        default_collection_name: 'R2D1 isolated collection',
        is_owner_admin: scenario.role === 'owner',
        is_catalogue_reviewer: scenario.role === 'reviewer',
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
        terms_version: '2026-11-17',
        privacy_policy_version: '2026-11-17',
        terms_accepted: true,
        privacy_policy_acknowledged: true,
      }),
    ),
  );
  await page.route('**/api/v1/collections', (route) =>
    route.fulfill(
      json([
        {
          id: '72d10000-0000-4000-8000-000000000010',
          name: 'R2D1 isolated collection',
          description: null,
          status: 'active',
          is_default: true,
          created_at: '2026-10-28T10:00:00Z',
          updated_at: '2026-10-28T10:00:00Z',
        },
      ]),
    ),
  );
  await page.route(`**/api/v1/catalogue-merge-reviews/items/${survivorId}`, (route) =>
    route.fulfill(json({ item: survivor, signals: [] })),
  );
  await page.route('**/api/v1/catalogue-merge-reviews/search**', (route) =>
    route.fulfill(json([{ item: duplicate, signals: ['same_normalized_name'] }])),
  );
  await page.route('**/api/v1/catalogue-merge-reviews/preview', (route) =>
    route.fulfill(json(previewPlan())),
  );
  await page.route('**/r2d1-media/keeper.svg', (route) =>
    route.fulfill({ contentType: 'image/svg+xml', body: imageSvg('#8d3f2d', 'KEEP') }),
  );
  await page.route('**/r2d1-media/duplicate.svg', (route) =>
    route.fulfill({ contentType: 'image/svg+xml', body: imageSvg('#51615d', 'MERGE') }),
  );
}

function previewPlan() {
  return {
    survivor,
    duplicate,
    differences: [
      {
        field: 'article_number',
        survivor: survivor.article_number,
        duplicate: duplicate.article_number,
      },
    ],
    conflicts: [],
    affected: {
      collection_items: 2,
      wishlist_items: 1,
      catalogue_media: 3,
      media_selections: 4,
      media_decisions: 4,
      item_publications: 3,
      cohort_publication_memberships: 2,
      quick_publish_intents: 1,
      batch_publication_items: 1,
    },
    actions: {
      rewire_collection_items: 2,
      rewire_wishlist_items: 1,
      rewire_catalogue_media: 1,
      retain_media_selection_history: 4,
      retain_media_decision_history: 4,
      retain_item_publication_history: 3,
    },
    media: {
      survivor: mediaSide('keeper', true),
      duplicate: mediaSide('duplicate', true),
      survivor_public_image_outcome: 'preserved',
      duplicate_public_image_outcome: 'not_transferred',
      moved_duplicate_media_count: 1,
      moved_media_requires_new_selection: true,
      moved_media_requires_new_suitability: true,
      moved_media_requires_new_publication: true,
      history_policy: 'retained_on_original_item_ids',
      active_quick_publish_count: 0,
      active_batch_publication_count: 0,
    },
    preview_sha256: previewSha,
    executable: true,
  };
}

function mediaSide(name: 'keeper' | 'duplicate', published: boolean) {
  return {
    catalogue_media_count: 1,
    selection_history_count: 2,
    decision_history_count: 2,
    item_publication_history_count: published ? 1 : 0,
    cohort_publication_history_count: 0,
    quick_publish_history_count: 0,
    batch_publication_history_count: 0,
    active_selection_id: `selection-${name}`,
    active_selection_media_id: `media-${name}`,
    active_decision_id: `decision-${name}`,
    latest_item_publication_id: published ? `publication-${name}` : null,
    latest_item_publication_event: published ? 'published' : null,
    current_public_media_id: published ? `media-${name}` : null,
    preview_media_id: `media-${name}`,
    preview_thumbnail_url: `${gatewayOrigin}/r2d1-media/${name}.svg`,
    public_image_available: published,
    active_quick_publish_count: 0,
    active_batch_publication_count: 0,
  };
}

function item(id: string, name: string, article: string, issue: string) {
  return {
    id,
    manufacturer: 'R2D1 Synthetic Models',
    brand: 'Evidence Line',
    series: 'Documented Series',
    scale: '1:43',
    name,
    article_number: article,
    issue_number: issue,
    prototype_model: 'Moskvich 408',
    colour_name: 'Documented blue',
    release_date: '1971-01-01',
    aliases: ['Synthetic evidence alias'],
    merged_into_id: null,
  };
}

function imageSvg(colour: string, label: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" role="img"><rect width="800" height="600" fill="#efe7d8"/><path d="M140 370h520l-50-145H260z" fill="${colour}"/><circle cx="260" cy="410" r="70" fill="#252525"/><circle cx="550" cy="410" r="70" fill="#252525"/><text x="400" y="110" text-anchor="middle" font-family="sans-serif" font-size="58" fill="#252525">${label}</text></svg>`;
}

async function capture(page: Page, name: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    const skipLink = document.querySelector<HTMLElement>('.skip-link');
    if (skipLink) skipLink.style.visibility = 'hidden';
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, name), fullPage: false });
  } finally {
    await page.evaluate(() => {
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility');
    });
  }
}

async function expectNoOverflow(page: Page): Promise<void> {
  const widths = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .map((element) => {
        const bounds = element.getBoundingClientRect();
        return {
          className: element.className.toString().slice(0, 100),
          left: Math.round(bounds.left),
          right: Math.round(bounds.right),
          tagName: element.tagName,
        };
      })
      .filter(({ left, right }) => left < -1 || right > document.documentElement.clientWidth + 1)
      .slice(0, 10),
  }));
  expect(
    widths.scroll,
    `Horizontal overflow: ${JSON.stringify(widths.offenders)}`,
  ).toBeLessThanOrEqual(widths.client + 1);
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
