import AxeBuilder from '@axe-core/playwright';
import { Browser, BrowserContext, expect, Locator, Page, test } from '@playwright/test';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

import { englishOrigin, russianOrigin } from './environment';

interface CandidateFixture {
  owner_email: string;
  owner_id: string;
  item_id: string;
  job_id: string;
  registration_id: string;
  media_id: string;
  public_media_id: string;
}

interface R7FFixture {
  password: string;
  reviewer: { id: string; email: string };
  ordinary: { id: string; email: string };
  candidates: Record<'approve' | 'reject' | 'tampered', CandidateFixture>;
}

const gatewayOrigin = new URL(englishOrigin).origin;
const fixturePath = process.env['SMC_R7F_FIXTURE_MANIFEST'];
const evidenceDirectory = process.env['SMC_R7F_SCREENSHOTS'];
const axeDirectory = process.env['SMC_R7F_AXE_REPORTS'];

test.describe.configure({ mode: 'serial' });
test.skip(
  process.env['SMC_R7F_REAL_REVIEW'] !== '1' || !fixturePath,
  'requires the guarded R7F PostgreSQL/Garage/worker fixture',
);

let fixture: R7FFixture;

test.beforeAll(async () => {
  fixture = JSON.parse(await readFile(fixturePath ?? '', 'utf8')) as R7FFixture;
});

test('protected queue is cross-browser, keyboard accessible and has zero axe violations', async ({
  browser,
  browserName,
}) => {
  test.skip(
    test.info().project.name === 'chromium-stateful',
    'covered by the read-only browser projects',
  );
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  try {
    await setTheme(context, 'light');
    await login(context, fixture.reviewer.email);
    const page = await context.newPage();
    await page.goto(`${englishOrigin}/catalogue/media-review?view=r7&r7_state=all`);
    await expect(
      page.getByRole('heading', { level: 1, name: 'Prepared candidates' }),
    ).toBeVisible();
    await expect(page.locator('.candidate-card')).toHaveCount(3);
    await expect(page.getByRole('button', { name: 'Approve candidate' })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Reject candidate' })).toHaveCount(0);
    await expectNoOverflow(page);

    const open = page.locator(`#r7-review-row-${fixture.candidates.approve.registration_id}`);
    await open.focus();
    await expect(open).toBeFocused();
    await open.press('Enter');
    await expect(page.locator('#r7-review-detail-heading')).toBeFocused();
    await expect(
      page.getByRole('heading', { level: 3, name: 'Reviewer recommendation' }),
    ).toBeVisible();
    await expect(
      page.getByText('This does not approve, select or publish the image.'),
    ).toBeVisible();
    await expectLoadedImage(page);
    await expectNoOverflow(page);

    const accessibility = await new AxeBuilder({ page }).analyze();
    expect(accessibility.violations).toEqual([]);
    await retainAxeResult(browserName, accessibility);
    test.info().annotations.push({
      type: 'axe-incomplete',
      description: `${browserName}:${accessibility.incomplete.map((rule) => rule.id).join(',') || 'none'}`,
    });

    await page.keyboard.press('Escape');
    await expect(open).toBeFocused();
    if (browserName === 'chromium') {
      await expect
        .poll(() =>
          page
            .locator('.candidate-card img')
            .evaluateAll((images) =>
              images.every(
                (image) =>
                  image instanceof HTMLImageElement && image.complete && image.naturalWidth > 0,
              ),
            ),
        )
        .toBe(true);
      await capture(page, '01-reviewer-queue-en-light-1440.png');
    }
  } finally {
    await context.close();
  }
});

test('role matrix denies Guest, ordinary collector and Reviewer Owner-mutations', async ({
  browser,
}) => {
  test.skip(
    test.info().project.name !== 'chromium-stateful',
    'one real role-matrix run is sufficient',
  );
  const candidate = fixture.candidates.approve;
  const guest = await browser.newContext();
  const ordinary = await browser.newContext();
  const reviewer = await browser.newContext();
  try {
    const guestCard = await guest.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items/${candidate.item_id}`,
    );
    expect(guestCard.status()).toBe(200);
    expect(
      (await guest.request.get(`${gatewayOrigin}/api/v1/catalogue/review/r7-candidates`)).status(),
    ).toBe(401);
    await login(ordinary, fixture.ordinary.email);
    const ordinaryCard = await ordinary.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items/${candidate.item_id}`,
    );
    expect(ordinaryCard.status()).toBe(200);
    expect(
      (
        await ordinary.request.get(`${gatewayOrigin}/api/v1/catalogue/review/r7-candidates`)
      ).status(),
    ).toBe(403);
    const guestProjection = (await guestCard.json()) as Record<string, unknown>;
    const ordinaryProjection = (await ordinaryCard.json()) as Record<string, unknown>;
    expect(Object.keys(guestProjection).sort()).toEqual(
      [
        'aliases',
        'article_number',
        'brand',
        'catalogue_section',
        'colour_name',
        'created_at',
        'id',
        'issue_number',
        'manufacturer',
        'merged_at',
        'merged_into_id',
        'name',
        'owned',
        'primary_image',
        'prototype_model',
        'prototype_production_years',
        'release_date',
        'scale',
        'series',
        'updated_at',
        'wishlist_item_id',
        'wishlist_state',
      ].sort(),
    );
    expect(guestProjection).toMatchObject({
      primary_image: { media_id: candidate.public_media_id },
    });
    expect(normalizePublicCard(ordinaryProjection)).toEqual(normalizePublicCard(guestProjection));
    const publicBytes = JSON.stringify(guestProjection);
    for (const privateIdentifier of [
      candidate.job_id,
      candidate.registration_id,
      candidate.media_id,
    ]) {
      expect(publicBytes).not.toContain(privateIdentifier);
    }
    await login(reviewer, fixture.reviewer.email);
    const detail = await reviewer.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/r7-candidates/${candidate.registration_id}`,
    );
    expect(detail.status()).toBe(200);
    const fingerprint = ((await detail.json()) as { review_fingerprint: string })
      .review_fingerprint;
    const denied = await reviewer.request.post(
      `${gatewayOrigin}/api/v1/catalogue/review/media/${candidate.media_id}/approve`,
      {
        headers: await unsafeHeaders(reviewer),
        data: {
          review_fingerprint: fingerprint,
          reason: 'Reviewer authority must remain advisory.',
        },
      },
    );
    expect(denied.status()).toBe(403);
    const reviewerPage = await reviewer.newPage();
    await reviewerPage.goto(englishOrigin + '/catalogue/media-review?view=images');
    await expect(reviewerPage.getByRole('heading', { name: 'Catalogue images' })).toBeVisible();
    await expect(reviewerPage.getByRole('link', { name: 'My submissions' })).toHaveCount(0);
    await reviewerPage.goto(englishOrigin + '/catalogue/media');
    await expect(reviewerPage.locator('.catalogue-media-page')).toHaveCount(0);
    await expect(reviewerPage).not.toHaveURL(englishOrigin + '/catalogue/media');
  } finally {
    await Promise.all([guest.close(), ordinary.close(), reviewer.close()]);
  }
});

function normalizePublicCard(projection: Record<string, unknown>): Record<string, unknown> {
  const normalized = structuredClone(projection);
  const image = normalized['primary_image'];
  if (image && typeof image === 'object' && !Array.isArray(image)) {
    const fields = image as Record<string, unknown>;
    fields['url'] = '[authorized-public-derivative]';
    fields['url_expires_at'] = '[bounded-expiry]';
  }
  return normalized;
}

test('Owner inspects a staged candidate while the existing public image stays unchanged', async ({
  browser,
}) => {
  test.skip(test.info().project.name !== 'chromium-stateful', 'stateful acceptance executes once');
  const candidate = fixture.candidates.approve;
  const context = await browser.newContext({ viewport: { width: 768, height: 900 } });
  try {
    await setTheme(context, 'dark');
    await login(context, candidate.owner_email);
    const before = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items/${candidate.item_id}`,
    );
    expect(before.status()).toBe(200);
    expect((await before.json()) as object).toMatchObject({
      primary_image: { media_id: candidate.public_media_id },
    });

    const page = await context.newPage();
    await page.goto(
      `${englishOrigin}/catalogue/media-review?view=r7&r7_candidate=${candidate.registration_id}`,
    );
    await expect(page.locator('.owner-panel')).toBeVisible();
    await expect(page.locator('.recommendation-panel')).toHaveCount(0);
    await expectLoadedImage(page);
    await expectNoOverflow(page);
    await capture(page, '02-owner-staged-candidate-en-dark-768.png');

    await page.getByRole('link', { name: 'Open in editor' }).click();
    await expect(page.getByRole('heading', { name: 'Choose without re-uploading' })).toBeVisible();
    expect(new URL(page.url()).searchParams.get('candidate')).toBe(candidate.media_id);
    await expect(page.locator('.candidate-strip button[aria-pressed="true"]')).toContainText(
      'Pending review',
    );
    await page.goBack();
    await expect(page.locator('.owner-panel')).toBeVisible();
    expect(new URL(page.url()).searchParams.get('r7_candidate')).toBe(candidate.registration_id);

    await page.goto(`${russianOrigin}/catalogue/items/${candidate.item_id}`);
    const publicImage = page.locator('.detail-image-frame img');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(publicImage).toBeVisible();
    await expectNoOverflow(page);
    await capture(page, '03-existing-public-image-ru-dark-768.png');

    const after = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/items/${candidate.item_id}`,
    );
    expect(after.status()).toBe(200);
    expect((await after.json()) as object).toMatchObject({
      primary_image: { media_id: candidate.public_media_id },
    });
  } finally {
    await context.close();
  }
});

test('Reviewer recommendations remain advisory and Owner explicitly approves or rejects', async ({
  browser,
}) => {
  test.skip(test.info().project.name !== 'chromium-stateful', 'stateful acceptance executes once');
  const reviewer = await browser.newContext({ viewport: { width: 768, height: 900 } });
  try {
    await setTheme(reviewer, 'dark');
    await login(reviewer, fixture.reviewer.email);
    const page = await reviewer.newPage();
    await recommend(
      page,
      fixture.candidates.approve,
      'recommend_approve',
      'Exact candidate and model details checked.',
    );
    await expect(
      page.getByText('Recommendation saved. The Owner still makes the decision.'),
    ).toBeVisible();
    await page.locator('details.history summary').click();
    await expect(page.getByText('Exact candidate and model details checked.')).toBeVisible();
    await page.goto(
      `${russianOrigin}/catalogue/media-review?view=r7&r7_candidate=${fixture.candidates.reject.registration_id}`,
    );
    await page
      .locator('textarea[name="r7ReviewReason"]')
      .fill('Кандидат требует отклонения владельцем.');
    await page.locator('select[name="r7RecommendationOutcome"]').selectOption('recommend_reject');
    await page.getByRole('button', { name: 'Сохранить рекомендацию' }).click();
    await expect(page.getByText(/Рекомендация сохранена/u)).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expectNoOverflow(page);
    await captureAt(page, page.locator('.message.success'), '04-reviewer-result-ru-dark-390.png');
  } finally {
    await reviewer.close();
  }

  await ownerDecision(
    browser,
    fixture.candidates.approve,
    'approve',
    russianOrigin,
    'light',
    { width: 320, height: 760 },
    '05-owner-approved-ru-light-320.png',
  );
  await ownerDecision(
    browser,
    fixture.candidates.reject,
    'reject',
    englishOrigin,
    'light',
    { width: 390, height: 844 },
    undefined,
  );
});

test('tampered actual object fails closed with a visible changed-evidence blocker', async ({
  browser,
}) => {
  test.skip(test.info().project.name !== 'chromium-stateful', 'stateful acceptance executes once');
  const candidate = fixture.candidates.tampered;
  const context = await browser.newContext({ viewport: { width: 320, height: 760 } });
  try {
    await setTheme(context, 'dark');
    await login(context, fixture.reviewer.email);
    const detail = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/r7-candidates/${candidate.registration_id}`,
    );
    expect(detail.status()).toBe(200);
    expect((await detail.json()) as object).toMatchObject({
      actionable: false,
      blocker: 'evidence_changed',
      review_fingerprint: null,
      recommendation_allowed: false,
      owner_decision_allowed: false,
    });

    const page = await context.newPage();
    await page.goto(
      `${russianOrigin}/catalogue/media-review?view=r7&r7_candidate=${candidate.registration_id}`,
    );
    const blocker = page.locator('.review-detail .message.warning');
    await expect(blocker).toBeVisible();
    await expect(blocker).toContainText('Вариант или подтверждающие данные изменились');
    await expect(page.locator('.owner-panel, .recommendation-panel')).toHaveCount(0);
    await expectNoOverflow(page);
    await captureAt(page, blocker, '06-tampered-fail-closed-ru-dark-320.png');
  } finally {
    await context.close();
  }
});

test('rejected candidate remains readable after terminal parent and ordinary worker drain', async ({
  browser,
}) => {
  test.skip(
    process.env['SMC_R7F_TERMINAL_HISTORY'] !== '1' ||
      test.info().project.name !== 'chromium-stateful',
    'runs after the guarded terminalize-and-drain fixture step',
  );
  const candidate = fixture.candidates.reject;
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  try {
    await setTheme(context, 'dark');
    await login(context, candidate.owner_email);
    const detail = await context.request.get(
      `${gatewayOrigin}/api/v1/catalogue/review/r7-candidates/${candidate.registration_id}`,
    );
    expect(detail.status()).toBe(200);
    expect((await detail.json()) as object).toMatchObject({
      media_status: 'rejected',
      actionable: false,
      review_fingerprint: null,
      recommendation_allowed: false,
      owner_decision_allowed: false,
      owner_decision: {
        outcome: 'rejected',
        reason: 'Owner explicitly rejects this exact candidate.',
      },
    });

    const page = await context.newPage();
    await page.goto(
      `${englishOrigin}/catalogue/media-review?view=r7&r7_candidate=${candidate.registration_id}`,
    );
    await expect(page.getByRole('heading', { level: 3, name: 'Owner decision' })).toBeVisible();
    await expect(page.getByText('Rejected by Owner')).toBeVisible();
    await expect(page.getByText('Owner explicitly rejects this exact candidate.')).toBeVisible();
    await page.locator('details.history summary').click();
    await expect(
      page.locator('li').getByText('Recommend rejection', { exact: true }),
    ).toBeVisible();
    await expect(page.locator('.owner-panel, .recommendation-panel')).toHaveCount(0);
    await expectNoOverflow(page);
    await captureAt(
      page,
      page.locator('.owner-decision-history'),
      '07-rejected-terminal-history-en-dark-390.png',
    );
    await page.getByRole('button', { name: 'Back to candidates' }).click();
    await expect(page.getByRole('button', { name: 'To review' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await expect(page.locator('.candidate-card')).toHaveCount(1);
    const rejectedRow = page.locator('#r7-review-row-' + candidate.registration_id);
    await expect(rejectedRow).toHaveCount(0);
    await page.getByRole('button', { name: 'Decided' }).click();
    await expect(page.getByRole('button', { name: 'Decided' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await expect(page.locator('.candidate-card')).toHaveCount(2);
    await rejectedRow.click();
    await expect(page.getByText('Rejected by Owner')).toBeVisible();
  } finally {
    await context.close();
  }
});

async function retainAxeResult(
  browserName: string,
  accessibility: Awaited<ReturnType<AxeBuilder['analyze']>>,
): Promise<void> {
  if (!axeDirectory) return;
  await mkdir(axeDirectory, { recursive: true });
  const report = {
    browser: browserName,
    engine: accessibility.testEngine,
    environment: accessibility.testEnvironment,
    violations: accessibility.violations.map((rule) => ({
      id: rule.id,
      impact: rule.impact,
      targets: rule.nodes.map((node) => node.target),
    })),
    incomplete: accessibility.incomplete.map((rule) => ({
      id: rule.id,
      impact: rule.impact,
      help: rule.help,
      helpUrl: rule.helpUrl,
      nodes: rule.nodes.map((node) => ({
        target: node.target,
        html: node.html,
        failureSummary: node.failureSummary,
      })),
    })),
  };
  await writeFile(
    join(axeDirectory, `${browserName}.json`),
    `${JSON.stringify(report, null, 2)}\n`,
    'utf8',
  );
}

async function recommend(
  page: Page,
  candidate: CandidateFixture,
  outcome: 'recommend_approve' | 'recommend_reject' | 'needs_owner_review',
  reason: string,
): Promise<void> {
  await page.goto(
    `${englishOrigin}/catalogue/media-review?view=r7&r7_candidate=${candidate.registration_id}`,
  );
  await expect(page.locator('#r7-review-detail-heading')).toBeVisible();
  await page.locator('textarea[name="r7ReviewReason"]').fill(reason);
  await page.locator('select[name="r7RecommendationOutcome"]').selectOption(outcome);
  await page.getByRole('button', { name: 'Save recommendation' }).click();
}

async function ownerDecision(
  browser: Browser,
  candidate: CandidateFixture,
  decision: 'approve' | 'reject',
  origin: string,
  theme: 'light' | 'dark',
  viewport: { width: number; height: number },
  screenshot: string | undefined,
): Promise<void> {
  const context = await browser.newContext({ viewport });
  try {
    await setTheme(context, theme);
    await login(context, candidate.owner_email);
    const page = await context.newPage();
    await page.goto(
      `${origin}/catalogue/media-review?view=r7&r7_candidate=${candidate.registration_id}`,
    );
    await expect(page.locator('.owner-panel')).toBeVisible();
    await expect(page.locator('.recommendation-panel')).toHaveCount(0);
    await page
      .locator('textarea[name="r7ReviewReason"]')
      .fill(
        decision === 'approve'
          ? 'Owner explicitly approves this exact candidate.'
          : 'Owner explicitly rejects this exact candidate.',
      );
    await page
      .locator(
        decision === 'approve' ? '.owner-panel button.primary' : '.owner-panel button.danger',
      )
      .click();
    await expect(page.locator('.message.success')).toBeVisible();
    await expectNoOverflow(page);
    if (screenshot) {
      await captureAt(page, page.locator('.message.success'), screenshot);
    }
  } finally {
    await context.close();
  }
}

async function login(context: BrowserContext, email: string): Promise<void> {
  const csrf = await context.request.get(`${gatewayOrigin}/api/v1/auth/csrf`);
  expect(csrf.status()).toBe(200);
  const response = await context.request.post(`${gatewayOrigin}/api/v1/auth/login`, {
    headers: await unsafeHeaders(context),
    data: { email, password: fixture.password },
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

async function setTheme(context: BrowserContext, theme: 'light' | 'dark'): Promise<void> {
  await context.addInitScript((value) => localStorage.setItem('oma-verstas.theme', value), theme);
}

async function expectLoadedImage(page: Page): Promise<void> {
  const image = page.locator('.candidate-visual img');
  await expect(image).toBeVisible();
  await expect
    .poll(() =>
      image.evaluate(
        (node) => node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0,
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

async function capture(page: Page, filename: string): Promise<void> {
  if (!evidenceDirectory) return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.screenshot({ path: join(evidenceDirectory, filename), fullPage: false });
}

async function captureAt(page: Page, target: Locator, filename: string): Promise<void> {
  await target.evaluate((element) => {
    const top = element.getBoundingClientRect().top + window.scrollY - 96;
    window.scrollTo({ top: Math.max(0, top), behavior: 'instant' });
  });
  await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => resolve())));
  await capture(page, filename);
}
