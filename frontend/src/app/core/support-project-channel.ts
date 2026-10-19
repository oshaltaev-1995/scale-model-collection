import { InjectionToken } from '@angular/core';

export interface SupportProjectChannel {
  paymentUrl: string;
  providerLabel: string;
  qrImageUrl: string;
  recipientDisclosure: Readonly<Record<'en' | 'ru', string>>;
}

export const OZON_SUPPORT_PROJECT_CHANNEL: SupportProjectChannel = {
  paymentUrl: 'https://finance.ozon.ru/apps/sbp/ozonbankpay/fab14e8f-28e3-441c-a2af-c5bc5915bd7c',
  providerLabel: 'Ozon Bank',
  qrImageUrl: 'support/ozon-bank-support-qr.jpg',
  recipientDisclosure: {
    en: 'The bank displays the recipient as “Oleg Sh.” and describes this as a non-commercial transfer.',
    ru: 'Банк показывает получателя как «Олег Ш.» и обозначает перевод как некоммерческий.',
  },
};

/**
 * The token remains fail-closed by default. Production must opt in through the
 * root application provider after the exact URL and QR have been reviewed.
 */
export const SUPPORT_PROJECT_CHANNEL = new InjectionToken<SupportProjectChannel | null>(
  'SUPPORT_PROJECT_CHANNEL',
  { factory: () => null },
);
