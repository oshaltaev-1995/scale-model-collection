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
const manufacturerId = '72b2c000-0000-4000-8000-000000000003';
const seriesId = '72b2c000-0000-4000-8000-000000000004';
const alternativeMediaId = '72d2d000-0000-4000-8000-000000000001';
const failedMediaId = '72d2d000-0000-4000-8000-000000000003';
const noMediaItemId = '72d2d000-0000-4000-8000-000000000010';
const privateSentinel = 'R2D2C-PRIVATE-EVIDENCE-STORAGE-SENTINEL';
const evidenceDirectory = process.env['SMC_R2D2D_EVIDENCE_DIR'];
const captureScreenshots = process.env['SMC_R2D2D_CAPTURE_SCREENSHOTS'] !== '0';

interface AuditCandidate {
  media_id: string;
  current_item: { id: string; name: string };
  original_item: { id: string };
  technical_state: string;
  attention_reasons: string[];
  relationship: {
    selection_state: string;
    suitability_state: string;
    publication_state: string;
    currently_public: boolean;
  };
  preview: { state: string; url: string | null };
}

interface AuditPage {
  items: AuditCandidate[];
  returned_count: number;
  next_cursor: string | null;
}

interface HistoryPage {
  items: {
    event_id: string;
    event_type: string;
    media_id: string | null;
    actor_relationship: 'performed_by' | 'authorized_by';
    outcome: string | null;
  }[];
  returned_count: number;
}

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R2D2D_REAL_AUDIT'] !== '1',
  'requires the guarded R2D.2D isolated media-audit fixture',
);

test('bounded API keeps exact candidate facts private and enforces the role matrix', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const owner = await browser.newContext();
  try {
    await login(owner, ownerEmail);
    const itemPage = await audit(owner, {
      item_id: liveItemId,
      limit: '50',
    });
    const historical = itemPage.items.find((candidate) => candidate.media_id === mediaId);
    const alternative = itemPage.items.find(
      (candidate) => candidate.media_id === alternativeMediaId,
    );
    expect(historical).toMatchObject({
      current_item: { id: liveItemId },
      original_item: { id: duplicateItemId },
      relationship: {
        selection_state: 'historical',
        suitability_state: 'stale',
        publication_state: 'stale',
        currently_public: false,
      },
    });
    expect(alternative).toMatchObject({
      current_item: { id: liveItemId },
      technical_state: 'approved',
      relationship: {
        selection_state: 'unselected',
        publication_state: 'never',
        currently_public: false,
      },
    });
    expect(alternative?.preview.state).toBe('available');
    expect(alternative?.preview.url).toContain(
      `/api/v1/catalogue/review/items/${liveItemId}/timeline/previews/${alternativeMediaId}`,
    );
    const preview = await owner.request.get(
      new URL(alternative?.preview.url ?? 'about:blank', gatewayOrigin).href,
    );
    expect(preview.status()).toBe(200);
    expect(preview.headers()['cache-control']).toBe('private, no-store');

    const exact = await audit(owner, { media_id: alternativeMediaId });
    expect(exact.items.map((candidate) => candidate.media_id)).toEqual([alternativeMediaId]);
    const failed = await audit(owner, {
      view: 'attention',
      attention_reason: 'processing_failed',
      item_id: emptyItemId,
    });
    expect(failed.items.map((candidate) => candidate.media_id)).toContain(failedMediaId);
    expect(
      failed.items.find((candidate) => candidate.media_id === failedMediaId)?.attention_reasons,
    ).toContain('processing_failed');

    const history = await auditHistory(owner, { media_id: mediaId, limit: '50' });
    expect(history.items.map((event) => event.event_type)).toEqual(
      expect.arrayContaining([
        'media.submitted',
        'media.approved',
        'media.selected',
        'publication.item_published',
      ]),
    );
    expect(
      history.items.find((event) => event.event_type === 'automation.quick_step')
        ?.actor_relationship,
    ).toBe('authorized_by');
    const serialized = JSON.stringify([itemPage, exact, failed, history]);
    expect(serialized).not.toContain(privateSentinel);
    expect(serialized).not.toContain('storage_key');
    expect(serialized).not.toContain('rights_evidence');
    expect(serialized).not.toContain(ownerEmail);

    const unrelated = await owner.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/items/${emptyItemId}/timeline/previews/${alternativeMediaId}`,
    );
    expect(unrelated.status()).toBe(404);
  } finally {
    await owner.close();
  }

  const reviewer = await browser.newContext();
  try {
    await login(reviewer, reviewerEmail);
    const response = await auditResponse(reviewer, { media_id: alternativeMediaId });
    expect(response.status()).toBe(200);
    const reviewerPage = (await response.json()) as AuditPage;
    const reviewerPreview = reviewerPage.items[0]?.preview.url;
    expect(reviewerPreview).toBeTruthy();
    expect(
      (
        await reviewer.request.get(new URL(reviewerPreview ?? 'about:blank', gatewayOrigin).href)
      ).status(),
    ).toBe(200);
    const mutation = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${alternativeMediaId}/approve`,
      {
        headers: await unsafeHeaders(reviewer),
        data: { review_fingerprint: '0'.repeat(64), reason: 'Must remain Owner-only.' },
      },
    );
    expect(mutation.status()).toBe(403);
  } finally {
    await reviewer.close();
  }

  const ordinary = await browser.newContext();
  try {
    await login(ordinary, ordinaryEmail);
    expect((await auditResponse(ordinary)).status()).toBe(403);
    expect((await historyResponse(ordinary)).status()).toBe(403);
  } finally {
    await ordinary.close();
  }

  const guest = await browser.newContext();
  try {
    expect((await auditResponse(guest)).status()).toBe(401);
    expect((await historyResponse(guest)).status()).toBe(401);
  } finally {
    await guest.close();
  }
});

test('Owner navigates the three views and returns to an exact candidate without mutations', async ({
  browser,
}) => {
  test.setTimeout(240_000);
  const owner = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  try {
    await login(owner, ownerEmail);
    const page = await owner.newPage();
    const writes: string[] = [];
    page.on('request', (request) => {
      if (['POST', 'PATCH', 'PUT', 'DELETE'].includes(request.method())) {
        writes.push(`${request.method()} ${request.url()}`);
      }
    });

    await page.goto(`${englishOrigin}/catalogue/media-review?view=images`);
    await expect(page.getByRole('heading', { level: 1, name: 'Catalogue images' })).toBeVisible();
    const search = page.getByRole('searchbox', { name: 'Search models and images' });
    await search.fill('Moskvich');
    const initialFilteredResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('view') === 'images' &&
        url.searchParams.get('q') === 'Moskvich'
      );
    });
    await page.getByRole('button', { name: 'Apply filters' }).click();
    expect((await initialFilteredResponse).status()).toBe(200);
    await expect(page).toHaveURL(/view=images.*q=Moskvich|q=Moskvich.*view=images/u);
    const historicalCard = page.locator(`#media-audit-media-${mediaId}`);
    const alternativeCard = page.locator(`#media-audit-media-${alternativeMediaId}`);
    await expect(historicalCard).toContainText('Publication needs update');
    await expect(historicalCard).toContainText('Selected previously');
    await expect(alternativeCard).toContainText('Never published');
    await expect(alternativeCard).toContainText('Never selected');
    await expectLoadedImage(alternativeCard);
    await expectNoOverflow(page);
    await capture(page, '01-images-exact-facts-en-light-1440.png');

    const openAlternative = alternativeCard.getByRole('link', { name: 'Open this image' });
    await openAlternative.focus();
    await expect(openAlternative).toBeFocused();
    await openAlternative.press('Enter');
    await expect(page).toHaveURL(
      new RegExp(`/catalogue/manage/items/${liveItemId}.*candidate=${alternativeMediaId}`, 'u'),
    );
    await expect(page.getByRole('heading', { level: 1, name: /Moskvich 408/u })).toBeVisible();
    await page.getByRole('button', { name: 'Back to Catalogue records' }).click();
    await expect(page).toHaveURL(/catalogue\/media-review.*audit_focus=/u);
    await expect(alternativeCard).toBeFocused();

    await search.fill('Модель для проверки страниц');
    const changedFilterResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('q') === 'Модель для проверки страниц'
      );
    });
    await page.getByRole('button', { name: 'Apply filters' }).click();
    expect((await changedFilterResponse).status()).toBe(200);
    await expect(page.locator('.candidate-card')).toHaveCount(25);
    await expect(page.getByLabel('Active filters')).toContainText('Модель для проверки страниц');

    const clearedFilterResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return url.pathname === '/api/v1/catalogue/review/media/audit' && !url.searchParams.has('q');
    });
    await page.getByRole('button', { name: 'Clear filters' }).click();
    expect((await clearedFilterResponse).status()).toBe(200);
    await expect(page).not.toHaveURL(/(?:\?|&)q=/u);
    await expect(page.getByLabel('Active filters')).toHaveCount(0);

    const backToChangedResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('q') === 'Модель для проверки страниц'
      );
    });
    await page.goBack();
    expect((await backToChangedResponse).status()).toBe(200);
    await expect(page.getByLabel('Active filters')).toContainText('Модель для проверки страниц');
    await expect(page.locator('.candidate-card')).toHaveCount(25);

    const backToInitialResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('q') === 'Moskvich'
      );
    });
    await page.goBack();
    expect((await backToInitialResponse).status()).toBe(200);
    await expect(page.getByLabel('Active filters')).toContainText('Moskvich');
    await expect(page.locator(`#media-audit-media-${alternativeMediaId}`)).toBeVisible();

    const forwardToChangedResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('q') === 'Модель для проверки страниц'
      );
    });
    await page.goForward();
    expect((await forwardToChangedResponse).status()).toBe(200);
    await expect(page.getByLabel('Active filters')).toContainText('Модель для проверки страниц');

    await page.goto(
      `${englishOrigin}/catalogue/media-review?view=images&q=${encodeURIComponent('Модель для проверки страниц')}`,
    );
    await expect(page.locator('.candidate-card')).toHaveCount(25);
    await page.getByRole('button', { name: 'Next' }).click();
    await expect(page).toHaveURL(/audit_page=2/u);
    await expect(page.getByText('Page 2')).toBeVisible();
    const pageTwoCard = page.locator('.candidate-card').first();
    const pageTwoCardId = await pageTwoCard.getAttribute('id');
    expect(pageTwoCardId).toMatch(/^media-audit-media-/u);
    await pageTwoCard.getByRole('link', { name: 'Open this image' }).click();
    await expect(page).toHaveURL(/catalogue\/manage\/items\/72d2d000-0000-4000-8000-000000000011/u);
    await page.getByRole('button', { name: 'Back to Catalogue records' }).click();
    await expect(page).toHaveURL(/audit_page=2/u);
    await page.reload();
    await expect(page).toHaveURL(/audit_page=2/u);
    await expect(page.getByText('Page 2')).toBeVisible();
    const returnedPageTwoCard = page.locator(`#${pageTwoCardId}`);
    await expect(returnedPageTwoCard).toBeFocused();
    await page.setViewportSize({ width: 390, height: 844 });
    await setTheme(page, 'dark');
    await expectNoOverflow(page);
    await captureAt(page, returnedPageTwoCard, '02-unicode-pagination-return-en-dark-390.png');
    await page.getByRole('button', { name: 'Previous' }).click();
    await expect(page).not.toHaveURL(/audit_page=/u);
    await expect(page.getByText('Page 1')).toBeVisible();

    await page.goto(
      `${englishOrigin}/catalogue/media-review?q=${encodeURIComponent('Москвич')}` +
        `&maker=manufacturer:${manufacturerId}&series=${seriesId}` +
        '&status=published&source=manual_upload&technical=approved&publication=stale',
    );
    await page.getByRole('button', { name: 'Images' }).click();
    await expect(page).toHaveURL(/view=images/u);
    const imagesUrl = new URL(page.url());
    expect(imagesUrl.searchParams.get('q')).toBe('Москвич');
    expect(imagesUrl.searchParams.get('maker')).toBe(manufacturerId);
    expect(imagesUrl.searchParams.get('series')).toBe(seriesId);
    expect(imagesUrl.searchParams.get('source')).toBe('manual_upload');
    expect(imagesUrl.searchParams.get('technical')).toBe('approved');
    expect(imagesUrl.searchParams.get('publication')).toBe('stale');
    expect(imagesUrl.searchParams.has('status')).toBe(false);

    await page.getByRole('button', { name: 'Needs attention' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Review queue' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Needs attention' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    const attentionUrl = new URL(page.url());
    expect(attentionUrl.searchParams.get('q')).toBe('Москвич');
    expect(attentionUrl.searchParams.get('maker')).toBe(manufacturerId);
    expect(attentionUrl.searchParams.get('technical')).toBe('approved');
    expect(attentionUrl.searchParams.get('publication')).toBe('stale');
    await expect(page.getByLabel('Active filters')).toContainText('Technically approved');
    await expect(page.getByLabel('Active filters')).toContainText('Publication needs update');
    await expect(page.getByText('Loading Catalogue image audit…')).toHaveCount(0);
    await expectNoOverflow(page);
    await page.goBack();
    await expect(page.getByRole('heading', { level: 1, name: 'Catalogue images' })).toBeVisible();
    await page.goForward();
    await expect(page.getByRole('heading', { level: 1, name: 'Review queue' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Needs attention' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await page.getByRole('button', { name: 'History' }).click();
    await expect(page.getByRole('heading', { level: 1, name: 'Image history' })).toBeVisible();
    const historyTransitionUrl = new URL(page.url());
    expect(historyTransitionUrl.searchParams.get('q')).toBe('Москвич');
    expect(historyTransitionUrl.searchParams.get('maker')).toBe(manufacturerId);
    expect(historyTransitionUrl.searchParams.get('source')).toBe('manual_upload');
    expect(historyTransitionUrl.searchParams.has('technical')).toBe(false);
    expect(historyTransitionUrl.searchParams.has('publication')).toBe(false);
    await page.goBack();
    await expect(page.getByRole('heading', { level: 1, name: 'Review queue' })).toBeVisible();
    await page.goForward();
    await expect(page.getByRole('heading', { level: 1, name: 'Image history' })).toBeVisible();
    await page.getByRole('button', { name: 'Review queue' }).click();
    const modelsUrl = new URL(page.url());
    expect(modelsUrl.searchParams.get('maker')).toBe(`manufacturer:${manufacturerId}`);
    expect(modelsUrl.searchParams.get('q')).toBe('Москвич');
    expect(modelsUrl.searchParams.get('source')).toBe('manual_upload');

    await page.goto(
      `${englishOrigin}/catalogue/media-review?q=Саратов&maker=group:saratov-lineage&source=migration`,
    );
    await page.getByRole('button', { name: 'Images' }).click();
    expect(new URL(page.url()).searchParams.has('maker')).toBe(false);

    await page.goto(
      `${russianOrigin}/catalogue/media-review?view=attention&reason=processing_failed`,
    );
    await expect(page.getByRole('heading', { level: 1, name: 'Очередь проверки' })).toBeVisible();
    await expect(page.locator('.attention-list').first()).toContainText('Ошибка обработки');
    await expectNoOverflow(page);
    await capture(page, '03-attention-reason-ru-dark-390.png');

    const imagesFromAttentionResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('view') === 'images' &&
        !url.searchParams.has('attention_reason')
      );
    });
    const imagesView = page.getByRole('button', { name: 'Изображения' });
    await imagesView.focus();
    await expect(imagesView).toBeFocused();
    await imagesView.press('Enter');
    expect((await imagesFromAttentionResponse).status()).toBe(200);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Изображения каталога' }),
    ).toBeVisible();
    expect(new URL(page.url()).searchParams.has('reason')).toBe(false);

    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto(
      `${englishOrigin}/catalogue/media-review?view=history&event=media.approved&audit_media=${mediaId}`,
    );
    await expect(page.locator('.history-card').first()).toBeVisible();
    const imagesFromHistoryResponse = page.waitForResponse((response) => {
      const url = new URL(response.url());
      return (
        url.pathname === '/api/v1/catalogue/review/media/audit' &&
        url.searchParams.get('view') === 'images' &&
        !url.searchParams.has('event_type')
      );
    });
    await page.getByRole('button', { name: 'Images' }).click();
    expect((await imagesFromHistoryResponse).status()).toBe(200);
    await expect(page.locator(`#media-audit-media-${mediaId}`)).toBeVisible();
    expect(new URL(page.url()).searchParams.has('event')).toBe(false);

    await page.goto(`${englishOrigin}/catalogue/media-review?view=history&audit_media=${mediaId}`);
    await expect(page.getByRole('heading', { level: 1, name: 'Image history' })).toBeVisible();
    await expect(page.locator('.history-card').nth(1)).toBeVisible();
    const secondHistoryEvent = page.locator('.history-card').nth(1);
    const secondHistoryId = await secondHistoryEvent.getAttribute('id');
    expect(secondHistoryId).toMatch(/^media-audit-event-/u);
    await secondHistoryEvent.getByRole('link', { name: 'Open model history' }).click();
    await expect(page).toHaveURL(/catalogue\/manage\/items\/72d2c000-/u);
    await page.getByRole('button', { name: 'Back to Catalogue records' }).click();
    await expect(page).toHaveURL(/audit_focus=event/u);
    const returnedHistoryEvent = page.locator(`[id="${secondHistoryId}"]`);
    await expect(returnedHistoryEvent).toBeFocused();
    await expectNoOverflow(page);
    await captureAt(page, returnedHistoryEvent, '04-same-media-history-return-en-dark-768.png');
    const accessibility = await new AxeBuilder({ page }).analyze();
    expect(
      accessibility.violations.filter((violation) =>
        ['serious', 'critical'].includes(violation.impact ?? ''),
      ),
    ).toEqual([]);

    await page.setViewportSize({ width: 320, height: 760 });
    await setTheme(page, 'light');
    await page.goto(
      `${russianOrigin}/catalogue/media-review?view=images&audit_media=${failedMediaId}`,
    );
    const unavailable = page.locator(`#media-audit-media-${failedMediaId}`);
    await expect(unavailable.getByText('Предпросмотр недоступен')).toBeVisible();
    await expectNoOverflow(page);
    await captureAt(page, unavailable, '05-unavailable-preview-ru-light-320.png');

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${englishOrigin}/catalogue/media-review?q=Lada%20Niva&status=no_image`);
    await expect(page.getByRole('heading', { level: 1, name: 'Review queue' })).toBeVisible();
    const noImageCard = page.locator('app-catalogue-media-review-grid .review-card').filter({
      hasText: 'Lada Niva — no image fixture',
    });
    await expect(noImageCard).toContainText('No image');
    await expect(noImageCard.getByRole('checkbox')).not.toBeChecked();
    await noImageCard.getByRole('checkbox').check();
    await expect(page).toHaveURL(new RegExp(`selected=${noMediaItemId}`, 'u'));
    await expect(page.getByText('Loading Catalogue image review…')).toHaveCount(0);
    const selectedNoImageCard = page
      .locator('app-catalogue-media-review-grid .review-card')
      .filter({ hasText: 'Lada Niva — no image fixture' });
    await expect(selectedNoImageCard.getByRole('checkbox')).toBeChecked();
    await expect(page.locator('app-catalogue-media-review-grid .review-card.selected')).toHaveCount(
      1,
    );
    await expect(selectedNoImageCard).toBeVisible();
    await expectNoOverflow(page);
    expect(writes).toEqual([]);
  } finally {
    await owner.close();
  }
});

test('Reviewer gets a compact read-only audit and filter/empty states remain truthful', async ({
  browser,
}) => {
  test.setTimeout(180_000);
  const reviewer = await browser.newContext({ viewport: { width: 320, height: 760 } });
  try {
    await reviewer.addInitScript(() => localStorage.setItem('oma-verstas.theme', 'dark'));
    await login(reviewer, reviewerEmail);
    const page = await reviewer.newPage();
    await page.goto(`${russianOrigin}/catalogue/media-review?view=images&q=Moskvich`);
    await expect(page.getByText(/Режим просмотра/u)).toBeVisible();
    await expect(page.locator('.candidate-card').first()).toBeVisible();
    expect(await page.locator('.decision-actions, .batch-confirmation, .upload-form').count()).toBe(
      0,
    );
    await expectNoOverflow(page);
    await capture(page, '06-reviewer-readonly-ru-dark-320.png');

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(
      `${englishOrigin}/catalogue/media-review?view=images&q=definitely-no-such-model`,
    );
    await setTheme(page, 'light');
    await expect(
      page.getByRole('heading', { level: 2, name: 'No images match these filters' }),
    ).toBeVisible();
    await expect(page.getByLabel('Active filters')).toContainText('definitely-no-such-model');
    await expectNoOverflow(page);

    await page.goto(`${englishOrigin}/catalogue/media-review?view=history&event=media.approved`);
    await setTheme(page, 'light');
    await expect(page.locator('.history-card').first()).toBeVisible();
    await expect(page.getByLabel('Active filters')).toContainText('Image approved');
    await expectNoOverflow(page);
  } finally {
    await reviewer.close();
  }
});

async function audit(
  context: BrowserContext,
  params: Record<string, string> = {},
): Promise<AuditPage> {
  const response = await auditResponse(context, params);
  expect(response.status()).toBe(200);
  return (await response.json()) as AuditPage;
}

async function auditResponse(context: BrowserContext, params: Record<string, string> = {}) {
  const query = new URLSearchParams(params).toString();
  return context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/media/audit${query ? `?${query}` : ''}`,
    { headers: { 'X-OMA-Locale': 'en' } },
  );
}

async function auditHistory(
  context: BrowserContext,
  params: Record<string, string> = {},
): Promise<HistoryPage> {
  const response = await historyResponse(context, params);
  expect(response.status()).toBe(200);
  return (await response.json()) as HistoryPage;
}

async function historyResponse(context: BrowserContext, params: Record<string, string> = {}) {
  const query = new URLSearchParams(params).toString();
  return context.request.get(
    `${gatewayOrigin}/api/v1/catalogue/review/media/audit/history${query ? `?${query}` : ''}`,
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

async function expectLoadedImage(scope: Locator): Promise<void> {
  const image = scope.locator('img').first();
  await expect(image).toBeVisible();
  await expect
    .poll(() =>
      image.evaluate(
        (node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0,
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
  if (!evidenceDirectory || !captureScreenshots) return;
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
  }));
  expect(result.scroll).toBeLessThanOrEqual(result.client + 1);
}
