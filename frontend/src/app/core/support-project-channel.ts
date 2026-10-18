import { InjectionToken } from '@angular/core';

export interface SupportProjectChannel {
  paymentUrl: string;
  providerLabel: string;
  qrImageUrl: string;
  recipientDisclosure: string;
}

/**
 * Production intentionally defaults to no payment channel. A channel may be
 * supplied only after its legal and provider contract has been approved and
 * the real payment URL and QR asset have been reviewed.
 */
export const SUPPORT_PROJECT_CHANNEL = new InjectionToken<SupportProjectChannel | null>(
  'SUPPORT_PROJECT_CHANNEL',
  { factory: () => null },
);
