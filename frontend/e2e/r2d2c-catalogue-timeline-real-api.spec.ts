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
const mediaId = '72d2c000-0000-4000-8000-000000000004';
const unavailableMediaId = '72d2c000-0000-4000-8000-000000000018';
const legacyMediaId = '72d2c000-0000-4000-8000-00000000001b';
const liveNameEn = 'Moskvich 408 — Provenance Edition';
const duplicateNameEn = 'Moskvich 408 — duplicate archive';
const duplicateNameRu = 'Москвич-408 — архивный дубликат';
const privateSentinel = 'R2D2C-PRIVATE-EVIDENCE-STORAGE-SENTINEL';
const routeCreatedName = 'R2D2C2 route-created model';
const c2EvidenceDirectory = process.env['SMC_R2D2C2_EVIDENCE_DIR'];
const evidenceDirectory =
  c2EvidenceDirectory ??
  process.env['SMC_R2D2C1_EVIDENCE_DIR'] ??
  process.env['SMC_R2D2C_EVIDENCE_DIR'];

interface TimelineEvent {
  event_id: string;
  event_type: string;
  family: string;
  occurred_at: string;
  actor_label: string | null;
  actor_relationship: 'performed_by' | 'authorized_by';
  parameters: {
    result: string | null;
    outcome: string | null;
    review_basis: 'legacy_current_state' | 'legacy_unmoved_audit' | null;
  };
  related: { media_id: string | null };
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
    const duplicateBefore = await timeline(owner, duplicateItemId, { limit: '50' });
    const approvalBefore = duplicateBefore.items.find(
      (event) => event.event_type === 'media.approved' && event.related.media_id === mediaId,
    );
    expect(approvalBefore).toBeTruthy();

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

    const hidden = await owner.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${mediaId}/hide`,
      {
        headers: await unsafeHeaders(owner),
        data: { reason: 'Synthetic post-merge moderation sequence.' },
      },
    );
    expect(hidden.status()).toBe(200);
    const unhidden = await owner.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${mediaId}/unhide`,
      { headers: await unsafeHeaders(owner), data: {} },
    );
    expect(unhidden.status()).toBe(200);

    const complete = await timeline(owner, duplicateItemId, { limit: '50' });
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
    const approvalAfter = complete.items.find(
      (event) => event.event_type === 'media.approved' && event.related.media_id === mediaId,
    );
    expect(approvalAfter?.event_id).toBe(approvalBefore?.event_id);
    expect(approvalAfter?.occurred_at).toBe(approvalBefore?.occurred_at);
    expect(approvalAfter?.parameters.review_basis).toBeNull();
    const legacyCurrentState = complete.items.find(
      (event) => event.related.media_id === legacyMediaId && event.event_type === 'media.approved',
    );
    expect(legacyCurrentState?.parameters.review_basis).toBe('legacy_current_state');
    expect(complete.items.some((event) => event.event_type === 'media.hidden')).toBe(false);
    expect(complete.items.some((event) => event.event_type === 'media.unhidden')).toBe(false);
    const postMerge = await timeline(owner, liveItemId, { limit: '50' });
    expect(postMerge.items.some((event) => event.event_type === 'media.hidden')).toBe(true);
    expect(postMerge.items.some((event) => event.event_type === 'media.unhidden')).toBe(true);
    expect(postMerge.items.some((event) => event.event_type === 'media.approved')).toBe(false);
    const quickStep = complete.items.find((event) => event.event_type === 'automation.quick_step');
    expect(quickStep?.actor_relationship).toBe('authorized_by');
    const batchResult = complete.items.find(
      (event) => event.event_type === 'automation.batch_result',
    );
    expect(batchResult?.parameters.result).toBe('blocked');
    const serialized = JSON.stringify(complete);
    expect(serialized).not.toContain(privateSentinel);
    expect(serialized).not.toContain('storage_key');
    expect(serialized).not.toContain('evidence_json');
    expect(serialized).not.toContain(ownerEmail);

    const preview = complete.items.find(
      (event) => event.event_type === 'media.submitted' && event.related.media_id === mediaId,
    )?.preview;
    expect(preview?.state).toBe('available');
    expect(preview?.url).toBeTruthy();
    expect(preview?.url).toMatch(
      new RegExp(`/api/v1/catalogue/review/items/${duplicateItemId}/timeline/previews/`),
    );
    expect(preview?.url).not.toContain('catalogue-media-test');
    const previewResponse = await owner.request.get(
      new URL(preview?.url ?? 'about:blank', gatewayOrigin).href,
    );
    expect(previewResponse.status()).toBe(200);
    expect((await previewResponse.body()).byteLength).toBeGreaterThan(100);
    expect(previewResponse.headers()['cache-control']).toBe('private, no-store');
    const unavailablePreview = complete.items.find(
      (event) =>
        event.event_type === 'media.submitted' && event.related.media_id === unavailableMediaId,
    )?.preview;
    expect(unavailablePreview).toEqual({ state: 'unavailable', url: null });
    const unrelated = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/items/${emptyItemId}/timeline/previews/${mediaId}`,
    );
    expect(unrelated.status()).toBe(404);

    const seen: string[] = [];
    let cursor: string | null = null;
    do {
      const page = await timeline(owner, duplicateItemId, {
        limit: '5',
        ...(cursor ? { cursor } : {}),
      });
      seen.push(...page.items.map((event) => event.event_id));
      cursor = page.next_cursor;
    } while (cursor);
    expect(seen.length).toBeGreaterThan(25);
    expect(new Set(seen).size).toBe(seen.length);

    const filtered = await timelineResponse(owner, duplicateItemId, {
      family: 'media',
      cursor:
        (await timeline(owner, duplicateItemId, { family: 'record', limit: '2' })).next_cursor ??
        '',
    });
    expect(filtered.status()).toBe(422);
  } finally {
    await owner.close();
  }

  const reviewer = await browser.newContext();
  try {
    await login(reviewer, reviewerEmail);
    const response = await timelineResponse(reviewer, duplicateItemId);
    expect(response.status()).toBe(200);
    const reviewerBody = (await response.json()) as TimelinePage;
    expect(JSON.stringify(reviewerBody)).not.toContain(privateSentinel);
    const reviewerPreview = reviewerBody.items.find(
      (event) => event.event_type === 'media.submitted' && event.related.media_id === mediaId,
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
    expect((await timelineResponse(ordinary, duplicateItemId)).status()).toBe(403);
    expect(
      (
        await ordinary.request.get(
          `${gatewayOrigin}/api/v1/catalogue/review/items/${duplicateItemId}/timeline/previews/${mediaId}`,
        )
      ).status(),
    ).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    expect((await timelineResponse(guest, duplicateItemId)).status()).toBe(401);
    expect(
      (
        await guest.request.get(
          `${gatewayOrigin}/api/v1/catalogue/review/items/${duplicateItemId}/timeline/previews/${mediaId}`,
        )
      ).status(),
    ).toBe(401);
  } finally {
    await guest.close();
  }
});

test('actual links update the reused workspace through merge history, Back and Forward', async ({
  browser,
}) => {
  test.setTimeout(240_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 960 } });
  try {
    await login(owner, ownerEmail);
    const page = await owner.newPage();
    await page.goto(
      `${englishOrigin}/catalogue/manage/items/${liveItemId}?history=1&return=%2Fcatalogue%2Fmanage`,
    );
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);
    let panel = page.locator('app-catalogue-timeline-panel');
    await expect(panel.getByText('Image hidden')).toBeVisible();
    await expect(panel.getByText('Image restored')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, panel, '01-survivor-moderation-en-light-1440.png');

    const originalLink = panel.getByRole('link', { name: 'View original duplicate history' });
    await expect(originalLink).toBeVisible();
    await originalLink.click();
    await expectWorkspaceIdentity(page, duplicateItemId, /duplicate archive/u);
    panel = page.locator('app-catalogue-timeline-panel');
    await expect(page.getByText('Merged into Moskvich 408 — Provenance Edition')).toBeVisible();
    expect(await page.locator('.record-editor').count()).toBe(0);

    const survivorLink = page.getByRole('link', { name: 'Open surviving model' });
    await survivorLink.click();
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);
    await page.goBack();
    await expectWorkspaceIdentity(page, duplicateItemId, /duplicate archive/u);
    await page.goForward();
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);

    await page.getByRole('link', { name: 'View original duplicate history' }).click();
    await expectWorkspaceIdentity(page, duplicateItemId, /duplicate archive/u);
    panel = page.locator('app-catalogue-timeline-panel');
    await setTheme(page, 'dark');
    await page.setViewportSize({ width: 768, height: 1024 });
    await panel.getByRole('button', { name: 'Sources', exact: true }).click();
    await expect(panel.getByText('Source record applied')).toBeVisible();
    await expect(panel.getByText('Loading history…')).toHaveCount(0);
    await expectNoOverflow(page);
    await captureAt(page, panel, '02-original-sources-en-dark-768.png');

    await setTheme(page, 'light');
    await page.setViewportSize({ width: 1440, height: 960 });
    await panel.getByRole('button', { name: 'Images', exact: true }).click();
    await expect(panel.getByText('Image candidate added').first()).toBeVisible();
    await expectImagesLoaded(panel);
    const unavailablePreview = panel.getByLabel('Preview unavailable');
    await expect(unavailablePreview).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, panel, '03-original-previews-en-light-1440.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureAt(page, unavailablePreview, '04-original-preview-unavailable-en-light-390.png');

    await page.setViewportSize({ width: 768, height: 1024 });
    await setTheme(page, 'dark');
    await panel.getByRole('button', { name: 'Processes', exact: true }).click();
    await expect(panel.getByText('Authorized by Timeline Owner').first()).toBeVisible();
    await expect(panel.getByText('Completed successfully.')).toBeVisible();
    await expect(panel.getByText('Blocked by required checks.')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, panel, '05-automation-outcomes-en-dark-768.png');

    await page.setViewportSize({ width: 320, height: 760 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${liveItemId}?history=1`);
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);
    const russianPanel = page.locator('app-catalogue-timeline-panel');
    await russianPanel.getByRole('button', { name: 'Изображения', exact: true }).click();
    await expect(russianPanel.getByText('Изображение скрыто')).toBeVisible();
    await expect(russianPanel.getByText('Изображение восстановлено')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, russianPanel, '06-moderation-sequence-ru-dark-320.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${duplicateItemId}?history=1`);
    await expectWorkspaceIdentity(page, duplicateItemId, duplicateNameRu);
    const russianOriginalPanel = page.locator('app-catalogue-timeline-panel');
    await russianOriginalPanel.getByRole('button', { name: 'Процессы', exact: true }).click();
    await expect(russianOriginalPanel.getByText(/Авторизовал/u).first()).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, russianOriginalPanel, '07-original-automation-ru-dark-390.png');

    await page.setViewportSize({ width: 1440, height: 900 });
    await setTheme(page, 'light');
    await page.goto(`${englishOrigin}/catalogue/logos?returnTo=%2Fcatalogue%2Fmanage`);
    const picker = page.locator('app-searchable-picker input[role="combobox"]');
    await picker.fill('Browser Fixture');
    await page.getByRole('option').filter({ hasText: 'R2B2C Browser Fixture Maker' }).click();
    await expect(page.locator('.no-logo-state')).toBeVisible();
    await expect(page.locator('.current-stage')).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Add logo' })).toBeVisible();
    await expectNoOverflow(page);
    await capture(page, '08-logos-empty-en-light-1440.png');

    await page.setViewportSize({ width: 320, height: 760 });
    await setTheme(page, 'dark');
    await page.goto(
      `${russianOrigin}/catalogue/logos?kind=manufacturer&target=72b2c000-0000-4000-8000-000000000003`,
    );
    await expect(page.locator('.no-logo-state')).toBeVisible();
    await expect(page.locator('.current-stage')).toHaveCount(0);
    await expectNoOverflow(page);
    await capture(page, '09-logos-empty-ru-dark-320.png');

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
    await page.goto(`${englishOrigin}/catalogue/manage/items/${duplicateItemId}?history=1`);
    await expectWorkspaceIdentity(page, duplicateItemId, /duplicate archive/u);
    const panel = page.locator('app-catalogue-timeline-panel');
    await expect(panel.getByText('Image candidate approved').first()).toBeVisible();
    expect(await page.locator('.record-editor, .upload-panel, .danger-zone').count()).toBe(0);
    await expectImagesLoaded(panel);
    await expectNoOverflow(page);
    await captureAt(page, panel, '10-reviewer-original-history-en-dark-768.png');
  } finally {
    await reviewer.close();
  }
});

test('history jump to the create route clears A and creates a distinct B with POST only', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 960 } });
  try {
    await login(owner, ownerEmail);
    const page = await owner.newPage();
    const writes: { method: string; url: string }[] = [];
    page.on('request', (request) => {
      if (/\/api\/v1\/catalogue\/authoring\/items(?:\/|$)/u.test(request.url())) {
        writes.push({ method: request.method(), url: request.url() });
      }
    });

    const aBeforeResponse = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${liveItemId}`,
    );
    expect(aBeforeResponse.status()).toBe(200);
    const aBefore = (await aBeforeResponse.json()) as {
      id: string;
      name: string;
      lock_version: number;
      description_en: string | null;
    };

    await page.goto(
      `${englishOrigin}/catalogue/manage/items/${liveItemId}?history=1&return=%2Fcatalogue%2Fmanage`,
    );
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);
    await page.getByRole('button', { name: 'Back to list' }).click();
    await expect(page).toHaveURL(/\/en\/catalogue\/manage(?:\?|$)/u);
    await page.getByRole('link', { name: 'Create model' }).click();
    await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/new/u);

    await page.evaluate(() => history.go(-2));
    await expectWorkspaceIdentity(page, liveItemId, liveNameEn);
    await page.evaluate(() => history.go(2));
    await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/new/u);
    await expect(
      page.getByRole('heading', { level: 1, name: 'New Catalogue model' }),
    ).toBeVisible();
    await expect(page.locator('#workspace-name')).toHaveValue('');
    await expect(page.locator('#workspace-name')).not.toHaveAttribute('readonly');
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await capture(page, 'c2-01-empty-new-after-history-jump-en-light-390.png');

    await page.locator('#workspace-name').fill(routeCreatedName);
    const manufacturer = page.getByRole('combobox', { name: 'Manufacturer / publisher' });
    await manufacturer.fill('R2B2C Browser Fixture Maker');
    await manufacturer.press('Enter');
    await page
      .locator('#catalogue-workspace-record-form')
      .getByRole('button', { name: 'Save', exact: true })
      .click();
    await expect(page).toHaveURL(/\/en\/catalogue\/manage\/items\/[0-9a-f-]+/u);
    const createdItemId = page.url().match(/\/items\/([0-9a-f-]+)/u)?.[1] ?? '';
    expect(createdItemId).not.toBe('');
    expect(createdItemId).not.toBe(liveItemId);
    await expect(page.getByRole('heading', { level: 1, name: routeCreatedName })).toBeVisible();
    await expect(
      page.getByText('Draft saved. You can add its image without leaving this workspace.'),
    ).toBeVisible();

    const aAfterResponse = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${liveItemId}`,
    );
    expect(aAfterResponse.status()).toBe(200);
    const aAfter = (await aAfterResponse.json()) as typeof aBefore;
    expect(aAfter).toMatchObject(aBefore);
    const bResponse = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/authoring/items/${createdItemId}`,
    );
    expect(bResponse.status()).toBe(200);
    expect(await bResponse.json()).toMatchObject({ id: createdItemId, name: routeCreatedName });
    expect(
      writes.filter(
        (request) =>
          request.method === 'POST' && /\/api\/v1\/catalogue\/authoring\/items$/u.test(request.url),
      ),
    ).toHaveLength(1);
    expect(
      writes.filter(
        (request) => request.method === 'PATCH' && request.url.includes(`/items/${liveItemId}`),
      ),
    ).toHaveLength(0);

    await page.setViewportSize({ width: 1440, height: 900 });
    await expectNoOverflow(page);
    await capture(page, 'c2-02-distinct-b-created-en-light-1440.png');

    await page.setViewportSize({ width: 768, height: 1024 });
    await setTheme(page, 'dark');
    await page.goto(`${englishOrigin}/catalogue/manage/items/${duplicateItemId}?history=1`);
    const englishPanel = page.locator('app-catalogue-timeline-panel');
    await englishPanel.getByRole('button', { name: 'Images', exact: true }).click();
    const englishLegacyLabel = englishPanel.getByText(
      'Legacy review state; no separate action record.',
    );
    await expect(englishLegacyLabel).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, englishLegacyLabel, 'c2-03-legacy-review-label-en-dark-768.png');

    await page.setViewportSize({ width: 320, height: 760 });
    await page.goto(`${russianOrigin}/catalogue/manage/items/${duplicateItemId}?history=1`);
    const russianPanel = page.locator('app-catalogue-timeline-panel');
    await russianPanel.getByRole('button', { name: 'Изображения', exact: true }).click();
    const russianLegacyLabel = russianPanel.getByText(
      'Сохранённый статус проверки; отдельной записи о действии нет.',
    );
    await expect(russianLegacyLabel).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, russianLegacyLabel, 'c2-04-legacy-review-label-ru-dark-320.png');
  } finally {
    await owner.close();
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

async function expectWorkspaceIdentity(
  page: Page,
  itemId: string,
  heading: string | RegExp,
): Promise<void> {
  await expect(page).toHaveURL(new RegExp(`/catalogue/manage/items/${itemId}`, 'u'));
  await expect(page.getByRole('heading', { name: heading, level: 1 })).toBeVisible();
  await expect(page.locator('app-catalogue-timeline-panel')).toBeVisible();
}

async function expectImagesLoaded(scope: Locator): Promise<void> {
  const images = scope.locator('img.event-preview');
  await expect.poll(() => images.count()).toBeGreaterThan(0);
  await expect
    .poll(() =>
      images.evaluateAll((nodes) =>
        nodes.every(
          (node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0,
        ),
      ),
    )
    .toBe(true);
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
}

async function captureAt(page: Page, locator: Locator, filename: string): Promise<void> {
  await locator.scrollIntoViewIfNeeded();
  await page.evaluate(() => window.scrollBy(0, -72));
  await capture(page, filename);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  if (c2EvidenceDirectory && !filename.startsWith('c2-')) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    document.querySelector<HTMLElement>('.skip-link')?.style.setProperty('visibility', 'hidden');
  });
  try {
    await page.screenshot({
      path: join(evidenceDirectory, filename),
      fullPage: false,
      timeout: 30_000,
    });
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
