import type { Page } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

interface EvidenceOptions {
  preserveInteraction?: boolean;
  viewportOnly?: boolean;
}

export async function captureR2AEvidence(
  page: Page,
  name: string,
  options: EvidenceOptions = {},
): Promise<void> {
  if (process.env['SMC_CAPTURE_R2A'] !== '1') return;
  if (!/^[a-z0-9][a-z0-9._-]*\.png$/u.test(name)) {
    throw new Error(`Unsafe R2A evidence filename: ${name}`);
  }
  const phase = process.env['SMC_R2A_EVIDENCE_PHASE'];
  if (phase !== 'before' && phase !== 'after') {
    throw new Error('SMC_R2A_EVIDENCE_PHASE must be before or after when capture is enabled');
  }
  const evidenceDirectory = resolve(
    '..',
    'artifacts',
    'renovation-2026',
    'R2A-20261027-01',
    'browser',
    phase,
  );

  await mkdir(evidenceDirectory, { recursive: true });
  await page.evaluate(async (preserveInteraction) => {
    await document.fonts.ready;
    if (!preserveInteraction) {
      (document.activeElement as HTMLElement | null)?.blur();
      window.scrollTo(0, 0);
    }

    const restorers: (() => void)[] = [];
    for (const element of document.querySelectorAll<HTMLElement>(
      '.network-status.offline, .account-copy small',
    )) {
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

    const evidenceWindow = window as Window & { __r2aEvidenceRestore?: () => void };
    evidenceWindow.__r2aEvidenceRestore = () => {
      for (const restore of restorers.reverse()) restore();
      delete evidenceWindow.__r2aEvidenceRestore;
    };
  }, Boolean(options.preserveInteraction));

  try {
    await page.screenshot({
      path: resolve(evidenceDirectory, name),
      fullPage: !options.viewportOnly,
      animations: 'disabled',
      caret: 'hide',
      scale: 'css',
      style:
        '*, *::before, *::after { transition-duration: 0s !important; } ' +
        '.mobile-header { position: relative !important; left: 0; right: 0; } ' +
        '.skip-link:not(:focus-visible) { visibility: hidden !important; }',
    });
  } finally {
    await page.evaluate(() => {
      const evidenceWindow = window as Window & { __r2aEvidenceRestore?: () => void };
      evidenceWindow.__r2aEvidenceRestore?.();
    });
  }
}
