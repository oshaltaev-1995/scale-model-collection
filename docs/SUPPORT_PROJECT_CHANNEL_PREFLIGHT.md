# Support OMA VERSTAS — Ozon channel activation

**Checked:** 2026-10-19
**Release state:** channel active in production since release `995ac899903a0107ae74e4e2aff42ae89a51e0fd`

## Product boundary

`/support-project` is a public RU/EN page about voluntary support for hosting, media storage,
independent backups and development. Support does not unlock a paid function, priority,
moderation influence, transaction protection or any other consideration.

`SUPPORT_PROJECT_CHANNEL` is the single fail-closed switch. `null` keeps the information page and
footer link online but renders an explicit unavailable state with no bank URL or QR. A complete
reviewed value renders the external payment block. OMA VERSTAS does not process transfers, receive
card credentials, store payer payment data or infer success from a click.

## Reviewed Ozon input

On 2026-10-19 the owner supplied one Ozon Bank URL and its QR image. A local Apple Vision barcode
decode produced the exact supplied HTTPS URL byte-for-byte. The source image is square (482×482)
and its release SHA-256 is
`b98445045a41c1ac6e06fe6ef893d1dbd223a1c5cd5c707b15367e68c159a204`.

Opening the URL read-only showed the Ozon Bank transfer surface, recipient disclosure `Олег Ш.`,
the phrase `Получит вашу благодарность`, a non-commercial-transfer warning and an allowed amount
of RUB 10–15,000 per transfer. No amount was entered and no transfer was initiated.

Official Ozon Bank materials reviewed for the channel are:

- [QR code for online tips](https://finance.ozon.ru/promo/payments/qr-tips), which explicitly
  describes tips, collections and donations, QR creation in the bank application, immediate
  crediting and the advertised fee model;
- [Ozon Card product summary](https://finance.ozon.ru/promo/cards), which describes account tiers
  and transfer limits;
- [current product documents](https://finance.ozon.ru/products), which lists the document
  `Условия использования сервиса «QR для переводов»`.

The official promo material directly supports donation use. Automated access to the linked terms
document was blocked by Ozon's anti-bot page, so the promo page is not represented as the complete
account contract. The exact remaining provider clarification is: **which current version of the
QR-transfer terms governs this generated link, and what fee applies to receipts from other banks
for the operator's exact account/subscription tier?** This question is informational rather than a
technical activation blocker. An optional request, not sent automatically, is:

> Подтвердите, пожалуйста: относится ли ссылка QR для пополнений с экраном «Получит вашу
> благодарность» к действующим условиям сервиса «QR для переводов», можно ли публиковать её для
> повторяющихся добровольных пожертвований личному некоммерческому проекту и какая комиссия за
> входящий перевод из другого банка действует для моего текущего тарифа?

The owner reports qualified Russian-law advice that this voluntary, no-consideration channel may
be opened and that the temporary Finland location is not a blocker in the owner's circumstances.
That report is the operator's activation decision, not an independent legal opinion or a general
statement about commercial payments. There is no date-based automation.

## Activation and smoke

The production activation followed this small immutable frontend procedure and did not add a
database or payment-backend change:

1. Decode the final QR and compare the string exactly with the configured HTTPS bank URL.
2. Open the URL without entering an amount; confirm the expected Ozon host, recipient disclosure,
   voluntary/non-commercial wording and current amount/fee presentation.
3. Verify the QR binary and SHA above at `frontend/public/support/ozon-bank-support-qr.jpg`.
4. Provide `SUPPORT_PROJECT_CHANNEL` in `frontend/src/app/app.config.ts` with the reviewed channel.
5. Run unit, i18n, lint/build and the bounded `/support-project` Playwright checks, then the normal
   Selectel release gate and immutable edge deployment.
6. Smoke `/ru/support-project` and `/en/support-project` as a guest on phone and desktop. Verify the
   URL opens in a new window with `noopener noreferrer nofollow`, the QR decodes to the same URL,
   and OMA VERSTAS sends no payment data to its own API.

Both localized routes are public in production. The current frontend package keeps the verified
channel and adds the same route to the authenticated desktop sidebar and mobile drawer; it does not
change the payment URL, QR, recipient or transfer semantics.

## Disable / rollback

Replace the `SUPPORT_PROJECT_CHANNEL` provider value with `null`, remove the QR from public assets
in that same release, rebuild and deploy the edge image. The information route and footer link stay
online, while the URL/QR disappear and the unavailable state returns. A normal previous-edge
rollback is also valid if that image contains no public payment asset.

Activation/deactivation changes neither PostgreSQL nor user data, Community or Messaging/Exchange.
