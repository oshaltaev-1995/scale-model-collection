import AxeBuilder from '@axe-core/playwright';
import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r2b2c-owner@example.com';
const reviewerEmail = 'r2b2c-reviewer@example.com';
const ordinaryEmail = 'r2b2c-ordinary@example.com';
const password = 'bounded R2B2C browser passphrase';
const liveItemId = '72d2c000-0000-4000-8000-000000000001';
const duplicateItemId = '72d2c000-0000-4000-8000-000000000002';
const emptyItemId = '72d2c000-0000-4000-8000-000000000003';
const liveNameEn = 'Moskvich 408 — Provenance Edition';
const privateSentinel = 'R2D2C-PRIVATE-EVIDENCE-STORAGE-SENTINEL';
const evidenceDirectory = process.env['SMC_R2D2C_EVIDENCE_DIR'];

interface TimelineEvent {
  event_id: string;
  event_type: string;
  family: string;
  actor_label: string | null;
  preview: { state: string; url: string | null } | null;
}

interface TimelinePage {
  item: {
    id: string;
    is_tombstone: boolean;
    survivor_item_id: string | null;
  };
  items: TimelineEvent[];
  next_cursor: string | null;
}

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2D2C_REAL_TIMELINE'] !== '1',
  'requires the guarded R2D.2C isolated real-API fixture',
);

test('real API records an authoring event and enforces the protected bounded contract', async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const owner = await browser.newContext();
  try {
    await login(owner, ownerEmail);
    const recordBefore = await timeline(owner, liveItemId, { family: 'record', limit: '50' });
    const authoring = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${liveItemId}`,
    );
    expect(authoring.status()).toBe(200);
    const authoringRecord = (await authoring.json()) as { lock_version: number };
    const mutation = await owner.request.patch(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${liveItemId}`,
      {
        headers: await unsafeHeaders(owner),
        data: {
          expected_lock_version: authoringRecord.lock_version,
          description_en: 'Updated through the real R2D.2C acceptance API.',
        },
      },
    );
    expect(mutation.status()).toBe(200);

    const recordAfter = await timeline(owner, liveItemId, { family: 'record', limit: '50' });
    expect(recordAfter.items).toHaveLength(recordBefore.items.length + 1);
    expect(recordAfter.items[0]).toMatchObject({
      event_type: 'record.authoring_updated',
      actor_label: 'Timeline Owner',
    });

    const complete = await timeline(owner, liveItemId, { limit: '50' });
    expect(new Set(complete.items.map((event) => event.family))).toEqual(
      new Set(['record', 'provenance', 'media', 'publication', 'automation', 'merge']),
    );
    expect(complete.items.some((event) => event.event_type === 'publication.item_published')).toBe(
      true,
    );
    expect(
      complete.items.some((event) => event.event_type === 'publication.cohort_published'),
    ).toBe(true);
    expect(complete.items.some((event) => event.event_type === 'automation.quick_step')).toBe(true);
    expect(complete.items.some((event) => event.event_type === 'automation.batch_result')).toBe(
      true,
    );
    const serialized = JSON.stringify(complete);
    expect(serialized).not.toContain(privateSentinel);
    expect(serialized).not.toContain('storage_key');
    expect(serialized).not.toContain('evidence_json');
    expect(serialized).not.toContain(ownerEmail);

    const preview = complete.items.find((event) => event.event_type === 'media.submitted')?.preview;
    expect(preview?.state).toBe('available');
    expect(preview?.url).toBeTruthy();
    expect(preview?.url).toMatch(
      new RegExp(`/api/v1/catalogue/review/items/${liveItemId}/timeline/previews/`),
    );
    expect(preview?.url).not.toContain('catalogue-media-test');
    const previewResponse = await owner.request.get(
      new URL(preview?.url ?? 'about:blank', gatewayOrigin).href,
    );
    expect(previewResponse.status()).toBe(200);
    expect((await previewResponse.body()).byteLength).toBeGreaterThan(100);
    expect(previewResponse.headers()['cache-control']).toBe('private, no-store');

    const seen: string[] = [];
    let cursor: string | null = null;
    do {
      const page = await timeline(owner, liveItemId, {
        limit: '5',
        ...(cursor ? { cursor } : {}),
      });
      seen.push(...page.items.map((event) => event.event_id));
      cursor = page.next_cursor;
    } while (cursor);
    expect(seen.length).toBeGreaterThan(25);
    expect(new Set(seen).size).toBe(seen.length);

    const filtered = await timelineResponse(owner, liveItemId, {
      family: 'media',
      cursor:
        (await timeline(owner, liveItemId, { family: 'record', limit: '2' })).next_cursor ?? '',
    });
    expect(filtered.status()).toBe(422);
  } finally {
    await owner.close();
  }

  const reviewer = await browser.newContext();
  try {
    await login(reviewer, reviewerEmail);
    const response = await timelineResponse(reviewer, liveItemId);
    expect(response.status()).toBe(200);
    const reviewerBody = (await response.json()) as TimelinePage;
    expect(JSON.stringify(reviewerBody)).not.toContain(privateSentinel);
    const reviewerPreview = reviewerBody.items.find(
      (event) => event.event_type === 'media.submitted',
    )?.preview;
    expect(reviewerPreview?.url).toBeTruthy();
    const previewResponse = await reviewer.request.get(
      new URL(reviewerPreview?.url ?? 'about:blank', gatewayOrigin).href,
    );
    expect(previewResponse.status()).toBe(200);
  } finally {
    await reviewer.close();
  }

  const ordinary = await browser.newContext();
  try {
    await login(ordinary, ordinaryEmail);
    expect((await timelineResponse(ordinary, liveItemId)).status()).toBe(403);
    expect(
      (
        await ordinary.request.get(
          `${gatewayOrigin}/api/v1/catalogue/review/items/${liveItemId}/timeline/previews/72d2c000-0000-4000-8000-000000000007`,
        )
      ).status(),
    ).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    expect((await timelineResponse(guest, liveItemId)).status()).toBe(401);
    expect(
      (
        await guest.request.get(
          `${gatewayOrigin}/api/v1/catalogue/review/items/${liveItemId}/timeline/previews/72d2c000-0000-4000-8000-000000000007`,
        )
      ).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

test('Owner and Reviewer inspect localized responsive history and tombstone identity', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  try {
    await login(owner, ownerEmail);
    const page = await owner.newPage();
    await page.goto(`${englishOrigin}/catalogue/manage/items/${liveItemId}?history=1`);
    await expect(page.getByRole('heading', { name: liveNameEn })).toBeVisible();
    const panel = page.locator('app-catalogue-timeline-panel');
    await expect(panel.locator('.event-card').first()).toBeVisible();
    await expect(panel.getByText('Catalogue details updated').first()).toBeVisible();
    await expect(panel.locator('.event-preview').first()).toBeVisible();
    await expect(panel.getByRole('button', { name: 'Load more' })).toBeVisible();
    await panel.getByRole('button', { name: 'Load more' }).click();
    await expect.poll(() => panel.locator('.event-card').count()).toBeGreaterThan(25);
    await expectNoOverflow(page);
    await captureAt(page, panel, '09-history-populated-en-light-1440.png');

    await page.getByLabel('Appearance').selectOption('dark');
    await page.setViewportSize({ width: 768, height: 1024 });
    await panel.getByRole('button', { name: 'Sources', exact: true }).click();
    await expect(panel.getByText('Source record applied')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, panel, '10-history-sources-en-dark-768.png');

    await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${liveItemId}?history=1`);
    await expect(page.getByRole('heading', { name: liveNameEn })).toBeVisible();
    const russianPanel = page.locator('app-catalogue-timeline-panel');
    await expect(russianPanel.locator('.event-card').first()).toBeVisible();
    await russianPanel.getByRole('button', { name: 'Изображения', exact: true }).click();
    await expect(russianPanel.getByText('Добавлен вариант изображения')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, russianPanel, '11-history-media-ru-light-390.png');

    await page.evaluate(() => {
      localStorage.setItem('oma-verstas.theme', 'dark');
      document.documentElement.setAttribute('data-theme', 'dark');
    });
    await page.setViewportSize({ width: 320, height: 760 });
    const disclosure = russianPanel.getByText('Технические сведения').first();
    await disclosure.click();
    await expect(disclosure).toBeFocused();
    await expectNoOverflow(page);
    await captureAt(
      page,
      disclosure.locator('xpath=ancestor::li'),
      '12-history-details-ru-dark-320.png',
    );
    await page.keyboard.press('Escape');
    await expect(disclosure).toBeFocused();
    await expect(disclosure.locator('xpath=..')).not.toHaveAttribute('open', '');

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.evaluate(() => localStorage.setItem('oma-verstas.theme', 'light'));
    await page.goto(`${englishOrigin}/catalogue/manage/items/${duplicateItemId}?history=1`);
    await expect(page.getByRole('heading', { name: /duplicate archive/u })).toBeVisible();
    await expect(page.getByText('Merged into Moskvich 408 — Provenance Edition')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Open surviving model' })).toBeVisible();
    expect(await page.locator('.record-editor').count()).toBe(0);
    await expectNoOverflow(page);
    await capture(page, '13-merged-history-en-light-1440.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${emptyItemId}?history=1`);
    const emptyPanel = page.locator('app-catalogue-timeline-panel');
    await expect(emptyPanel.locator('.event-card').first()).toBeVisible();
    await emptyPanel.getByRole('button', { name: 'Процессы', exact: true }).click();
    await expect(
      emptyPanel.getByText('В этом представлении нет сохранённых событий.'),
    ).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, emptyPanel, '15-history-empty-ru-light-390.png');

    const accessibility = await new AxeBuilder({ page }).analyze();
    expect(
      accessibility.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
    ).toEqual([]);
  } finally {
    await owner.close();
  }

  const reviewer = await browser.newContext({ viewport: { width: 768, height: 1024 } });
  try {
    await reviewer.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
    await login(reviewer, reviewerEmail);
    const page = await reviewer.newPage();
    await page.goto(`${englishOrigin}/catalogue/manage/items/${liveItemId}?history=1`);
    await expect(page.getByText('Read-only review')).toBeVisible();
    const panel = page.locator('app-catalogue-timeline-panel');
    await expect(panel.locator('.event-card').first()).toBeVisible();
    expect(await page.locator('.record-editor, .upload-panel, .danger-zone').count()).toBe(0);
    await expectNoOverflow(page);
    await captureAt(page, panel, '14-reviewer-history-en-dark-768.png');
  } finally {
    await reviewer.close();
  }
});

async function timeline(
  context: BrowserContext,
  itemId: string,
  params: Record<string, string> = {},
): Promise<TimelinePage> {
  const response = await timelineResponse(context, itemId, params);
  expect(response.status()).toBe(200);
  return (await response.json()) as TimelinePage;
}

async function timelineResponse(
  context: BrowserContext,
  itemId: string,
  params: Record<string, string> = {},
) {
  const query = new URLSearchParams(params).toString();
  return context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/items/${itemId}/timeline${query ? `?${query}` : ''}`,
    { headers: { 'X-OMA-Locale': 'en' } },
  );
}

async function login(context: BrowserContext, email: string): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password },
  });
  expect(response.status()).toBe(200);
}

async function unsafeHeaders(context: BrowserContext): Promise<Record<string, string>> {
  const token = (await context.cookies(gatewayOrigin)).find(
    (cookie) => cookie.name === 'XSRF-TOKEN',
  )?.value;
  expect(token).toBeTruthy();
  return { Origin: gatewayOrigin, 'X-XSRF-TOKEN': token ?? '' };
}

async function captureAt(page: Page, locator: Locator, filename: string): Promise<void> {
  await locator.scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollBy(0, -72));
  await capture(page, filename);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    document.querySelector<HTMLElement>('.skip-link')?.style.setProperty('visibility', 'hidden');
  });
  try {
    await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
  } finally {
    await page.evaluate(() =>
      document.querySelector<HTMLElement>('.skip-link')?.style.removeProperty('visibility'),
    );
  }
}

async function expectNoOverflow(page: Page): Promise<void> {
  const result = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
    offenders: [...document.querySelectorAll<HTMLElement>('body *')]
      .filter((element) => {
        const rect = element.getBoundingClientRect();
        return (
          rect.right > document.documentElement.clientWidth + 1 ||
          element.scrollWidth > element.clientWidth + 1
        );
      })
      .slice(0, 8)
      .map((element) => ({
        node: `${element.tagName.toLowerCase()}.${element.className}`,
        client: element.clientWidth,
        scroll: element.scrollWidth,
        right: Math.round(element.getBoundingClientRect().right),
      })),
  }));
  expect(result.scroll, JSON.stringify(result.offenders)).toBeLessThanOrEqual(result.client + 1);
}
