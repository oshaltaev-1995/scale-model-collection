import type { Page } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

const evidenceDirectory = resolve(
  '..',
  'artifacts',
  'renovation-2026',
  'R1C-20261027-01',
  'browser',
);

export async function captureR1CEvidence(page: Page, name: string): Promise<void> {
  if (process.env['SMC_CAPTURE_R1C'] !== '1') return;
  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    window.scrollTo(0, 0);

    const restorers: (() => void)[] = [];
    const privateEvidenceElements = document.querySelectorAll<HTMLElement>(
      '.network-status.offline, .account-copy small',
    );
    for (const element of privateEvidenceElements) {
      const originalStyle = element.getAttribute('style');
      element.style.setProperty('display', 'none', 'important');
      restorers.push(() => {
        if (originalStyle === null) element.removeAttribute('style');
        else element.setAttribute('style', originalStyle);
      });
    }

    const redact = (value: string): string =>
      value
        .replace(
          /\b[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/giu,
          '[redacted-id]',
        )
        .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/giu, '[redacted-email]');

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let textNode = walker.nextNode();
    while (textNode) {
      const original = textNode.nodeValue ?? '';
      const redacted = redact(original);
      if (redacted !== original) {
        const node = textNode;
        node.nodeValue = redacted;
        restorers.push(() => (node.nodeValue = original));
      }
      textNode = walker.nextNode();
    }

    for (const field of document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>(
      'input, textarea',
    )) {
      const original = field.value;
      const redacted = redact(original);
      if (redacted !== original) {
        field.value = redacted;
        restorers.push(() => (field.value = original));
      }
    }

    const evidenceWindow = window as Window & { __r1cEvidenceRestore?: () => void };
    evidenceWindow.__r1cEvidenceRestore = () => {
      for (const restore of restorers.reverse()) restore();
      delete evidenceWindow.__r1cEvidenceRestore;
    };
  });
  try {
    await page.screenshot({ path: resolve(evidenceDirectory, name), fullPage: true });
  } finally {
    await page.evaluate(() => {
      const evidenceWindow = window as Window & { __r1cEvidenceRestore?: () => void };
      evidenceWindow.__r1cEvidenceRestore?.();
    });
  }
}
