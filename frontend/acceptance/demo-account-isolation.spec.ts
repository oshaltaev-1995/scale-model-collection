import { expect, test } from '@playwright/test';
import { englishOrigin } from '../e2e/environment';

test('retired demo links leave the active server collection intact', async ({ context, page }) => {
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

  await page.goto(englishOrigin + '/demo');
  await expect(page).toHaveURL(englishOrigin + '/');
  await expect(page.locator('app-demo-shell')).toHaveCount(0);
  expect(await getServerCollections()).toEqual(serverBefore);
});
