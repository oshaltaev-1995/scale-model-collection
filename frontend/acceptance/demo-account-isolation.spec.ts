import { expect, test } from '@playwright/test';
import { englishOrigin } from '../e2e/environment';

test('active server account and normal device collection survive demo changes and reset', async ({
  context,
  page,
}) => {
  test.setTimeout(45_000);
  const origin = new URL(englishOrigin).origin;
  const password = process.env['UX_PASS1_TEST_PASSWORD'];
  if (origin !== 'http://127.0.0.1:24301' || !password) {
    throw new Error('Set the synthetic stand password for isolated acceptance on port 24301');
  }

  const auth = await context.request.get(origin + '/api/v1/auth/csrf');
  expect(auth.status()).toBe(200);
  const csrf = (await context.cookies(origin)).find(({ name }) => name === 'XSRF-TOKEN');
  expect(csrf?.value).toBeTruthy();
  const login = await context.request.post(origin + '/api/v1/auth/login', {
    headers: { Origin: origin, 'X-XSRF-TOKEN': csrf!.value },
    data: { email: 'r2b2c-ordinary@example.com', password },
  });
  expect(login.status()).toBe(200);
  await page.goto(englishOrigin + '/collections');
  await expect(page.locator('aside.app-sidebar')).toHaveCount(1);
  const getServerCollections = async () => {
    const reply = await context.request.get(origin + '/api/v1/collections');
    expect(reply.status()).toBe(200);
    const result = await reply.json();
    return (Array.isArray(result) ? result : result['items']).map(
      (collection: { id: string; name: string; description: string | null }) => ({
        id: collection.id,
        name: collection.name,
        description: collection.description,
      }),
    );
  };
  const serverBefore = await getServerCollections();
  expect(serverBefore.length).toBeGreaterThan(0);

  const localTab = await context.newPage();
  await localTab.goto(englishOrigin + '/collections/local');
  const localSentinel = 'Local acceptance isolation sentinel';
  await localTab.locator('#local-collection-name').fill(localSentinel);
  await localTab.getByRole('button', { name: 'Create collection', exact: true }).click();
  const localValue = localTab.locator('#local-collection-selector option:checked');
  await expect(localValue).toHaveText(localSentinel);

  const demoTab = await context.newPage();
  const requests: string[] = [];
  demoTab.on('request', (request) => {
    const target = new URL(request.url());
    if (target.pathname.startsWith('/api/'))
      requests.push(request.method() + ' ' + target.pathname);
  });
  await demoTab.goto(englishOrigin + '/demo');
  await expect(demoTab.locator('app-demo-shell')).toBeVisible();
  await expect(demoTab.locator('aside.app-sidebar')).toHaveCount(0);
  await expect(demoTab.getByText(localSentinel, { exact: true })).toHaveCount(0);
  for (const collection of serverBefore) {
    await expect(demoTab.getByText(collection.name, { exact: true })).toHaveCount(0);
  }

  const name = 'Demo acceptance isolation sentinel';
  await demoTab.getByRole('button', { name: 'Quick Add', exact: true }).click();
  const quickAdd = demoTab.getByRole('dialog', { name: 'Add an item' });
  await quickAdd.locator('#quick-name').fill(name);
  await quickAdd.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(demoTab.getByRole('heading', { name, exact: true })).toBeVisible();
  await demoTab.getByRole('button', { name: 'More item actions', exact: true }).click();
  await demoTab.getByRole('button', { name: 'Remove', exact: true }).click();
  await demoTab.getByRole('button', { name: 'I added it by mistake' }).click();
  await demoTab.getByRole('button', { name: 'Move to Recently Deleted' }).click();
  await expect(demoTab).toHaveURL(/\/en\/demo\/collections.*section=deleted/u);
  const deletedRow = demoTab
    .locator('tr:visible, article.mobile-item-row:visible, article.item-card:visible')
    .filter({ hasText: name });
  await expect(deletedRow).toBeVisible();
  await demoTab.getByRole('button', { name: 'Start over', exact: true }).click();
  await demoTab
    .getByRole('alertdialog')
    .getByRole('button', { name: 'Start over', exact: true })
    .click();
  await expect(demoTab).toHaveURL(/\/en\/demo\/collections(?:\?|$)/u);
  await expect(demoTab).not.toHaveURL(/section=deleted/u);
  await expect(demoTab.getByText(name, { exact: true })).toHaveCount(0);
  expect(requests).toEqual([]);
  expect(await getServerCollections()).toEqual(serverBefore);
  await localTab.reload();
  await expect(localValue).toHaveText(localSentinel);
  await expect(page.locator('aside.app-sidebar')).toHaveCount(1);
  await demoTab.locator('app-demo-shell a[href="/en/login"]').click();
  await expect(demoTab).toHaveURL(/\/en\/home(?:\?|$)/u);
  await expect(demoTab.locator('aside.app-sidebar')).toHaveCount(1);
});

test('blocked browser storage uses truthful volatile demo state', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, 'indexedDB', {
      get: () => {
        throw new DOMException('Controlled storage denial', 'SecurityError');
      },
    });
  });
  const requests: string[] = [];
  page.on('request', (request) => {
    const target = new URL(request.url());
    if (target.pathname.startsWith('/api/')) requests.push(target.pathname);
  });
  await page.goto(englishOrigin + '/demo');
  await expect(
    page.getByText('Changes last until you close this page.', { exact: true }),
  ).toBeVisible();
  const name = 'Volatile demo miniature';
  await page.getByRole('button', { name: 'Quick Add', exact: true }).click();
  const quickAdd = page.getByRole('dialog', { name: 'Add an item' });
  await quickAdd.locator('#quick-name').fill(name);
  await quickAdd.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByText('Could not load the item.', { exact: true })).toBeVisible();
  expect(requests).toEqual([]);
});

test('reset fence rejects a stale open write without BroadcastChannel', async ({
  context,
  page,
}) => {
  await context.addInitScript(() => {
    Object.defineProperty(window, 'BroadcastChannel', { value: undefined });
  });
  await page.goto(englishOrigin + '/demo');
  await expect(
    page.getByText('Changes are saved only in this browser.', { exact: true }),
  ).toBeVisible();
  const name = 'Stale demo miniature';
  await page.getByRole('button', { name: 'Quick Add', exact: true }).click();
  const quickAdd = page.getByRole('dialog', { name: 'Add an item' });
  await quickAdd.locator('#quick-name').fill(name);
  const peer = await context.newPage();
  await peer.goto(englishOrigin + '/demo');
  await peer.getByRole('button', { name: 'Start over', exact: true }).click();
  await Promise.all([
    peer.waitForEvent('load'),
    peer.getByRole('alertdialog').getByRole('button', { name: 'Start over', exact: true }).click(),
  ]);
  await expect(quickAdd).toBeVisible();
  // Submit the still-open form in its current background document, without a focus or visibility
  // transition triggering the normal opportunistic refresh first.
  await Promise.all([
    page.waitForEvent('load'),
    quickAdd.locator('form').evaluate((form: HTMLFormElement) => form.requestSubmit()),
  ]);
  await expect(page).toHaveURL(/\/en\/demo\/collections(?:\?|$)/u);
  await expect(page.getByText(name, { exact: true })).toHaveCount(0);
  await expect(page.locator('[data-collection-item-link]:visible').first()).toBeVisible();
  await peer.reload();
  await expect(peer.getByText(name, { exact: true })).toHaveCount(0);
});
