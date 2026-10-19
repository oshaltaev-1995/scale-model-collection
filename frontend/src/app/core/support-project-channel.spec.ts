import { OZON_SUPPORT_PROJECT_CHANNEL } from './support-project-channel';

describe('OZON_SUPPORT_PROJECT_CHANNEL', () => {
  it('binds the reviewed HTTPS channel and localized recipient disclosure', () => {
    const channel = OZON_SUPPORT_PROJECT_CHANNEL;
    const url = new URL(channel.paymentUrl);

    expect(url.protocol).toBe('https:');
    expect(url.hostname).toBe('finance.ozon.ru');
    expect(url.pathname).toBe('/apps/sbp/ozonbankpay/fab14e8f-28e3-441c-a2af-c5bc5915bd7c');
    expect(channel.qrImageUrl).toBe('support/ozon-bank-support-qr.jpg');
    expect(channel.recipientDisclosure.en).toContain('Oleg Sh.');
    expect(channel.recipientDisclosure.ru).toContain('Олег Ш.');
  });
});
