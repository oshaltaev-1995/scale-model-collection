import AxeBuilder from '@axe-core/playwright';
import { expect, Page } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

const reviewDirectory = resolve('..', 'artifacts', 'ui-review', 'redesign-phase4');

export async function expectPhase4Accessible(page: Page): Promise<void> {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze();
  expect(
    result.violations
      .filter(({ impact }) => impact === 'serious' || impact === 'critical')
      .map(({ id, nodes }) => ({ id, targets: nodes.map((node) => node.target) })),
  ).toEqual([]);
}

export async function capturePhase4(
  page: Page,
  name: string,
  options: { preserveInteraction?: boolean; viewportOnly?: boolean } = {},
): Promise<void> {
  if (process.env['SMC_CAPTURE_PHASE4'] !== '1') return;
  await mkdir(reviewDirectory, { recursive: true });
  if (!options.preserveInteraction) {
    await page.evaluate(() => {
      (document.activeElement as HTMLElement | null)?.blur();
      window.scrollTo(0, 0);
    });
  }
  await page.screenshot({
    path: resolve(reviewDirectory, name),
    fullPage: !options.viewportOnly,
    style:
      '.mobile-header { position: relative !important; left: 0; right: 0; } ' +
      '.skip-link:not(:focus-visible) { visibility: hidden !important; }',
  });
}
