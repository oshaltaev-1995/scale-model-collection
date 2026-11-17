import { BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

const gatewayOrigin = new URL(englishOrigin).origin;
const ownerEmail = 'r3b-owner@example.com';
const password = 'bounded R3B browser passphrase';
const evidenceDirectory = process.env['SMC_R3C_EVIDENCE_DIR'];
const recoveryEvidenceOnly = process.env['SMC_R3C1_RECOVERY_EVIDENCE_ONLY'] === '1';

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R3C_REAL_WORKSPACE'] !== '1',
  'requires the guarded R3C isolated real-API fixture',
);

test('first-item status stays in flow beside save feedback and editable details', async ({
  context,
  page,
}) => {
  await login(context);
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(`${englishOrigin}/collections?gettingStarted=1`);
  await setTheme(page, 'light');
  await page.getByRole('button', { name: /^(Quick Add|Add manually)$/u }).click();
  await page.getByLabel('Item name').fill('UAT first-item banner regression');
  await page.getByRole('button', { name: 'Save', exact: true }).click();

  const firstItemStatus = page.getByRole('status').filter({
    hasText: /^Model added to “.+”\.$/u,
  });
  await expect(firstItemStatus).toBeVisible();
  await expect
    .poll(() => firstItemStatus.evaluate((element) => getComputedStyle(element).position))
    .toBe('static');
  const createdItemId = new URL(page.url()).pathname.split('/').at(-1) ?? '';
  expect(createdItemId).toMatch(/^[0-9a-f-]{36}$/u);

  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'dark');
  const editButton = page.getByRole('button', { name: /^(Edit details|Fill in details)$/u });
  await expect(editButton).toBeVisible();
  await expect(page.getByText('Loading item editor data…', { exact: true })).toBeHidden();
  await expect(page.getByText('Loading photos…', { exact: true })).toBeHidden();
  await firstItemStatus.scrollIntoViewIfNeeded();
  await expect(firstItemStatus).toBeInViewport();
  await capture(page, '00-first-item-banner-en-dark-390.png');
  await editButton.click();
  const acquisition = page.locator('details.edit-disclosure').filter({
    has: page.getByText('Acquisition', { exact: true }),
  });
  await acquisition.locator('summary').click();
  await acquisition.getByLabel('Seller').fill('Synthetic UAT seller');
  await acquisition.getByRole('button', { name: 'Save acquisition' }).click();
  const savedStatus = page.getByText('Acquisition saved.', { exact: true });
  await expect(savedStatus).toBeVisible();
  await expect(firstItemStatus).toBeVisible();
  await expectNoOverlap(firstItemStatus, savedStatus);
  await capture(page, '00a-acquisition-save-en-dark-390.png');
  await acquisition.locator('summary').scrollIntoViewIfNeeded();
  await expect(acquisition.locator('summary')).toBeVisible();
  await expectNoOverflow(page);

  await page.evaluate(() => document.documentElement.style.setProperty('font-size', '200%'));
  await expect(page.getByRole('button', { name: 'Save acquisition' })).toBeVisible();
  await expectNoOverflow(page);
  await page.evaluate(() => document.documentElement.style.removeProperty('font-size'));

  await page.goto(`${russianOrigin}/items/${createdItemId}?firstSuccess=1`);
  await expect(page.getByText('Ваша коллекция началась.', { exact: true })).toBeVisible();
  await expectNoOverflow(page);
});

test('ordinary collector keeps item, draft, return context, and exact photo state coherent', async ({
  context,
  page,
}) => {
  test.setTimeout(300_000);
  page.setDefaultTimeout(15_000);
  await login(context);

  await page.setViewportSize({ width: 1440, height: 950 });
  await page.goto(`${englishOrigin}/collections?section=duplicate`);
  await setTheme(page, 'light');
  await page.getByRole('tab', { name: /Collection/u }).click();
  await expect(page.getByRole('tab', { name: /Collection/u })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await page.getByLabel('Search items').fill('R3B physical model');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByRole('button', { name: 'Gallery', exact: true }).click();
  const originalLink = page.getByRole('link', { name: 'My R3B physical model', exact: true });
  await expect(originalLink).toBeVisible();
  await expect(originalLink).toHaveAttribute('href', /returnContext=/u);
  await expectNoOverflow(page);
  await capture(page, '01-list-context-en-light-1440.png');

  await originalLink.click();
  await expect(page).toHaveURL(/\/en\/items\/73b00000-0000-4000-8000-00000000000c/u);
  expect(new URL(page.url()).searchParams.get('returnContext')).toMatch(/^[0-9a-f-]{36}$/u);
  await page.goBack();
  await expect(page.getByLabel('Search items')).toHaveValue('R3B physical model');
  await expect(page.getByRole('tab', { name: /Collection/u })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await page.goForward();
  await expect(page.getByRole('heading', { name: 'My R3B physical model' })).toBeVisible();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Edit details', exact: true }).click();
  const name = page.getByLabel('Name', { exact: true });
  await expect(name).toBeFocused();
  await name.fill('My R3B physical model — R3C checked');
  await page.getByRole('button', { name: 'Unlink', exact: true }).click();
  await expect(page.getByText('Not linked', { exact: true })).toBeVisible();
  await expect(name).toHaveValue('My R3B physical model — R3C checked');

  await page.setViewportSize({ width: 390, height: 844 });
  await setTheme(page, 'dark');
  await page
    .getByRole('link', { name: /Collections/u })
    .first()
    .click();
  const leaveDialog = page.getByRole('alertdialog');
  await expect(leaveDialog).toBeVisible();
  await expect(
    leaveDialog.getByRole('button', { name: 'Stay and continue editing' }),
  ).toBeFocused();
  await expectNoOverflow(page);
  await capture(page, '02-unsaved-stay-en-dark-390.png');
  await leaveDialog.getByRole('button', { name: 'Stay and continue editing' }).click();
  await expect(name).toHaveValue('My R3B physical model — R3C checked');

  await page.getByRole('button', { name: 'Save item information' }).click();
  await expect(page.getByText('Overview saved.', { exact: true })).toBeVisible();
  const itemActions = page.getByRole('button', { name: 'More item actions' });
  await expect(itemActions).toBeFocused();

  await itemActions.click();
  await page.getByRole('button', { name: 'Move to duplicates', exact: true }).click();
  await expect(page.getByText('Holding role updated.', { exact: true })).toBeVisible();
  await expect(page.getByText('Duplicates', { exact: true })).toBeVisible();
  const explicitCollectionLink = page.getByRole('link', {
    name: 'R3B ordinary collection',
    exact: true,
  });
  const explicitCollectionHref = new URL(
    await explicitCollectionLink.getAttribute('href')!,
    page.url(),
  );
  expect(explicitCollectionHref.searchParams.get('section')).toBe('duplicate');
  expect(explicitCollectionHref.searchParams.get('collectionId')).toBe(
    '73b00000-0000-4000-8000-000000000002',
  );
  expect(explicitCollectionHref.searchParams.has('returnContext')).toBe(false);
  await explicitCollectionLink.click();
  await expect(page.getByRole('tab', { name: /Duplicates/u })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(page.getByLabel('Search items')).toHaveValue('');
  await expect(
    page.getByRole('link', { name: 'My R3B physical model — R3C checked', exact: true }),
  ).toBeVisible();

  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'My R3B physical model — R3C checked' }),
  ).toBeVisible();
  await page
    .getByRole('link', { name: /Collections/u })
    .first()
    .click();
  await expect(page.getByLabel('Search items')).toHaveValue('R3B physical model');
  await expect(page.getByRole('tab', { name: /Collection/u })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(
    page.getByRole('link', { name: 'My R3B physical model — R3C checked', exact: true }),
  ).toHaveCount(0);

  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'My R3B physical model — R3C checked' }),
  ).toBeVisible();
  await page.getByRole('button', { name: 'More item actions' }).click();
  await page.getByRole('button', { name: 'Move to collection', exact: true }).click();
  await expect(page.getByText('Holding role updated.', { exact: true })).toBeVisible();
  await page
    .getByRole('link', { name: /Collections/u })
    .first()
    .click();
  await expect(page.getByLabel('Search items')).toHaveValue('R3B physical model');
  const renamedLink = page.getByRole('link', {
    name: 'My R3B physical model — R3C checked',
    exact: true,
  });
  await expect(renamedLink).toBeFocused();
  await expect(page.getByRole('button', { name: 'Gallery', exact: true })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'My R3B physical model — R3C checked' }),
  ).toBeVisible();
  await page.goForward();
  await expect(page.getByLabel('Search items')).toHaveValue('R3B physical model');

  await page.getByLabel('Search items').fill('credited R3B model');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await page.getByRole('link', { name: 'My credited R3B model', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'My credited R3B model' })).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel('Search items')).toHaveValue('credited R3B model');
  await page.goBack();
  await expect(
    page.getByRole('heading', { name: 'My R3B physical model — R3C checked' }),
  ).toBeVisible();
  await page
    .getByRole('link', { name: /Collections/u })
    .first()
    .click();
  await expect(page.getByLabel('Search items')).toHaveValue('R3B physical model');

  await page.locator('.search-clear').click();
  await page.getByRole('button', { name: /^(Quick Add|Add manually)$/u }).click();
  await page.getByLabel('Item name').fill('R3C photo workspace model');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'R3C photo workspace model' })).toBeVisible();
  const createdItemId = new URL(page.url()).pathname.split('/').at(-1) ?? '';
  expect(createdItemId).toMatch(/^[0-9a-f-]{36}$/u);
  let failNextMediaList = false;
  await page.route(`**/api/v1/items/${createdItemId}/media`, async (route) => {
    if (route.request().method() === 'GET' && failNextMediaList) {
      failNextMediaList = false;
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'synthetic bounded refresh failure' }),
      });
      return;
    }
    await route.continue();
  });

  await page.setViewportSize({ width: 768, height: 900 });
  await setTheme(page, 'light');
  await page
    .getByRole('button', { name: /Add.*photo/u })
    .first()
    .click();
  await page.locator('.photo-management input[type="file"]').setInputFiles([
    {
      name: 'r3c-front.png',
      mimeType: 'image/png',
      buffer: await syntheticPng(page, 'R3C FRONT', '#384b2f', '#ce7a51'),
    },
    {
      name: 'r3c-rear.png',
      mimeType: 'image/png',
      buffer: await syntheticPng(page, 'R3C REAR', '#273f59', '#b86147'),
    },
  ]);
  await expect(page.locator('.manage-card')).toHaveCount(2, { timeout: 90_000 });
  await expectLoadedImages(page.locator('.manage-card'));
  await expectNoOverflow(page);
  await capture(page, '03-two-server-photos-en-light-768.png');

  const cards = page.locator('.manage-card');
  const firstMediaId = await cards.nth(0).getAttribute('data-media-id');
  const secondMediaId = await cards.nth(1).getAttribute('data-media-id');
  expect(firstMediaId).toBeTruthy();
  expect(secondMediaId).toBeTruthy();
  let secondDetailGrantRequests = 0;
  await page.route(`**/api/v1/media/${secondMediaId}/read-grant*`, async (route) => {
    secondDetailGrantRequests += 1;
    if (secondDetailGrantRequests === 1) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          media_id: secondMediaId,
          kind: 'detail',
          url: `http://127.0.0.1:1/expired-private-media/${secondMediaId}`,
          expires_at: '2026-01-01T00:00:00Z',
        }),
      });
      return;
    }
    await route.continue();
  });
  await page.getByRole('button', { name: 'Close', exact: true }).click();
  const viewerOpener = page.getByRole('button', { name: 'Open photo full screen' });
  await viewerOpener.click();
  const viewer = page.getByRole('dialog', { name: 'Photo viewer' });
  await expect(viewer).toContainText('1 / 2');
  await expectLoadedImages(viewer);
  await page.keyboard.press('ArrowRight');
  await expect(viewer).toContainText('2 / 2');
  await expect.poll(() => secondDetailGrantRequests).toBe(2);
  await expectLoadedImages(viewer);
  await capture(page, '03a-second-photo-recovered-en-light-768.png');
  await page.keyboard.press('ArrowLeft');
  await expect(viewer).toContainText('1 / 2');
  await expectLoadedImages(viewer);
  await page.keyboard.press('Escape');
  await expect(viewer).toBeHidden();
  await expect(viewerOpener).toBeFocused();
  await page
    .getByRole('button', { name: /Add.*photo/u })
    .first()
    .click();
  await expect(cards).toHaveCount(2);

  await cards
    .nth(1)
    .getByRole('button', { name: /Make photo 2 primary/u })
    .click();
  await expect(cards.nth(1).getByText('Primary', { exact: true })).toBeVisible();
  await cards
    .nth(1)
    .getByRole('button', { name: /Move photo 2 left/u })
    .click();
  await expect(cards.nth(0)).toHaveAttribute('data-media-id', secondMediaId!);

  await page.setViewportSize({ width: 320, height: 760 });
  await setTheme(page, 'dark');
  await cards.nth(0).scrollIntoViewIfNeeded();
  await expectNoOverflow(page);
  await capture(page, '04-primary-and-order-en-dark-320.png');
  failNextMediaList = true;
  page.once('dialog', (dialog) => dialog.accept());
  await cards
    .nth(0)
    .getByRole('button', { name: /Delete photo 1/u })
    .click();
  await expect(cards).toHaveCount(1);
  await expect(page.locator(`[data-media-id="${secondMediaId}"]`)).toHaveCount(0);
  const photoManager = page.getByLabel('Manage photos', { exact: true });
  await expect(
    photoManager.getByText('Could not load private photos.', { exact: true }),
  ).toBeVisible();
  await expect(photoManager.getByRole('button', { name: 'Retry', exact: true })).toBeVisible();
  await capture(page, '09-delete-refresh-failure-en-dark-320.png');
  await photoManager.getByRole('button', { name: 'Retry', exact: true }).click();
  await expect(
    photoManager.getByText('Could not load private photos.', { exact: true }),
  ).toHaveCount(0);
  await expect(cards.nth(0).getByText('Primary', { exact: true })).toBeVisible();
  await expect(cards.nth(0).getByRole('combobox')).toBeFocused();

  await page.getByRole('button', { name: 'Close', exact: true }).click();
  const returnQuery = new URL(page.url()).search;
  await page.goto(`${russianOrigin}/items/${createdItemId}${returnQuery}`);
  await page.getByRole('button', { name: 'Добавить фотографии или управлять ими' }).click();
  await expect(page.locator('.manage-card')).toHaveCount(1);
  await expectLoadedImages(page.locator('.manage-card'));
  await expectNoOverflow(page);
  await capture(page, '05-promoted-photo-ru-dark-320.png');

  page.once('dialog', (dialog) => dialog.accept());
  await page
    .locator('.manage-card')
    .getByRole('button', { name: /Удалить фотографию 1/u })
    .click();
  await expect(page.locator('.manage-card')).toHaveCount(0);
  await page.getByRole('button', { name: 'Закрыть', exact: true }).click();
  await expect(page.getByText('Покажите свою модель', { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoOverflow(page);
  await capture(page, '06-last-photo-removed-ru-dark-390.png');
});

async function login(context: BrowserContext): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email: ownerEmail, password },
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

async function syntheticPng(
  page: Page,
  label: string,
  startColour: string,
  endColour: string,
): Promise<Buffer> {
  const dataUrl = await page.evaluate(
    ({ imageLabel, start, end }) => {
      const canvas = document.createElement('canvas');
      canvas.width = 960;
      canvas.height = 720;
      const context = canvas.getContext('2d');
      if (!context) throw new Error('Canvas unavailable');
      const gradient = context.createLinearGradient(0, 0, canvas.width, canvas.height);
      gradient.addColorStop(0, start);
      gradient.addColorStop(1, end);
      context.fillStyle = gradient;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = '#fffaf0';
      context.font = 'bold 56px sans-serif';
      context.textAlign = 'center';
      context.fillText(imageLabel, canvas.width / 2, canvas.height / 2);
      context.font = '28px sans-serif';
      context.fillText('isolated R3C personal media', canvas.width / 2, canvas.height / 2 + 58);
      return canvas.toDataURL('image/png');
    },
    { imageLabel: label, start: startColour, end: endColour },
  );
  return Buffer.from(dataUrl.split(',')[1] ?? '', 'base64');
}

async function setTheme(page: Page, theme: 'light' | 'dark'): Promise<void> {
  await page.evaluate((value) => {
    localStorage.setItem('oma-verstas.theme', value);
    document.documentElement.setAttribute('data-theme', value);
  }, theme);
}

async function expectLoadedImages(scope: Locator): Promise<void> {
  const images = scope.locator('img');
  await expect(images.first()).toBeVisible();
  await expect
    .poll(async () =>
      images.evaluateAll((rows) =>
        rows.every(
          (row) => row instanceof HTMLImageElement && row.complete && row.naturalWidth > 0,
        ),
      ),
    )
    .toBe(true);
}

async function expectNoOverflow(page: Page): Promise<void> {
  const dimensions = await page.evaluate(() => ({
    client: document.documentElement.clientWidth,
    scroll: document.documentElement.scrollWidth,
  }));
  expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.client + 1);
}

async function expectNoOverlap(first: Locator, second: Locator): Promise<void> {
  const [firstBox, secondBox] = await Promise.all([first.boundingBox(), second.boundingBox()]);
  expect(firstBox).not.toBeNull();
  expect(secondBox).not.toBeNull();
  const overlaps = !(
    firstBox!.x + firstBox!.width <= secondBox!.x ||
    secondBox!.x + secondBox!.width <= firstBox!.x ||
    firstBox!.y + firstBox!.height <= secondBox!.y ||
    secondBox!.y + secondBox!.height <= firstBox!.y
  );
  expect(overlaps).toBe(false);
}

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  if (recoveryEvidenceOnly && !filename.startsWith('09-')) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}
