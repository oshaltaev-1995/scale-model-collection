# 16 December meeting: local frontend corrections

Implemented on `http://localhost:24300/ru/` and `/en/`. This change updates the
website presentation and shared controls. It does not publish to production,
change catalogue records or illustrations, or enable collections.

## Result

- Header and footer use the OMA red `#A8393C` for hover states. Main navigation is
  uppercase; footer information links have more compact spacing. The support
  button uses a red background and cream text on hover.
- Language selection moved to the header. Route, query and fragment are retained,
  including the existing unsaved-account-draft guard. The utility order is search,
  favourites, account, then EN/RU. On narrow screens the account link remains in
  the navigation drawer. DOM and keyboard order follow the visible order.
- Home and catalogue banners use uniform navy shading instead of gradients. Home
  copy and the support action sit above the fold at the tested sizes. Descriptions
  use consistent widths and justification; automatic hyphenation avoids excessive
  word spacing in the mobile home description.
- Popular models show a compact vehicle title in one line. The full name remains
  available to assistive technology and in the title attribute; normal catalogue
  cards and persisted names retain their full text.
- Unselected favourites use an outlined SVG heart and selected favourites a filled
  heart. Ordinary detail cards use navy for the selected heart.
- Catalogue navigation says Manufacturers, removes the two redundant root
  shortcuts and links to All series or All manufacturers as appropriate. The
  destinations retain the correct manufacturer/group and section anchor.
- Manufacturer and series headings are cream, with consistent description widths.
  Search/filter panels start collapsed while existing URL filters remain applied;
  explicit search-focus navigation still opens the panel. Inputs use one navy
  focus outline. Reset filters uses cream by default and red on enabled hover.
- Ordinary model detail pages restore the existing blue Moskvich-403 banner,
  reduce long context headings and use a red manufacturer link with a grey model
  heading. These detail-specific changes are scoped away from the extended
  Saratov presentation.
- Account save/password actions and device logout use navy/cream; cancellation
  uses cream/navy, favourites navigation turns red on hover, and destructive
  account actions retain red. Disabled controls remain disabled. Shared admin
  controls follow the same palette, focus treatment and modest shadows.
- Search Close changes only its text and icon on hover. Guest sign-in invitations
  now have matching pill-shaped buttons: navy primary and cream secondary,
  replacing the inconsistent two-red-button presentation. Auth forms use the
  same button treatment.

The existing authorised Figma design was inspected in Chrome (home `26:295`,
catalogue `72:666`, model detail `104:1496`, file
`cgS6fD0GW6z9ld7Rc9auFH`). The connector could not open a session without its
missing connection identifier; no design writes or asset regeneration were used.

## Browser verification

The public catalogue was read through the existing local bridge. Account/admin
checks used the isolated account UI test environment, without replacing the
ordinary user's Chrome session.

| Area                     | Observed result                                                                                                                                                                                                                                                                    |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Home and header          | RU/EN, desktop, 768 px and 390 px: no horizontal overflow; support action visible; header language control works; mobile drawer account entry preserved.                                                                                                                           |
| Guest versus user banner | At matching 1440 × 900 and 390 × 844 sizes, the image, fit, position, overlay and measured hero/copy/action bounds match. Earlier previews were 1280 × 720 versus 1440 × 900, accounting for the framing difference.                                                               |
| Catalogue and detail     | DeAgostini navigation, Sport series filters and ordinary GAZ-21 detail checked; manufacturer destinations, cream banner heading, red manufacturer, grey model name and navy selected heart confirmed.                                                                              |
| Account                  | Temporary name draft prompted before a language change; Stay retained it and Cancel restored the original. No save, password, deletion or device-revocation form was submitted. Button colours and input focus verified.                                                           |
| Admin                    | Local owner portal, Bauer manufacturer editor, Autobahn series editor and a model editor checked at selected 1280, 768 and 390 px sizes in RU/EN. No catalogue edit, image replacement, archival or invitation was submitted. The temporary owner session was normally logged out. |
| Guest invitations        | RU and EN dialogs checked at 1440, 768 and 390 px. Visible homepage and detail hearts open the invitation. Cancel/Escape restore focus; Shift+Tab remains in the dialog. No horizontal overflow.                                                                                   |
| Guest auth navigation    | Sign-in, registration and language links retain the model return URL. Header favourites redirects to sign-in with `/wishlist` as the return destination. No account was created and no legal consent was accepted.                                                                 |
| Access boundaries        | No admin or collection entrance in the checked guest surfaces. Existing release gates remain closed. No observed JavaScript console errors in the reviewed flows.                                                                                                                  |

These are browser viewport checks, not tests on physical phones or tablets.
Saratov-specific executions, colours, illustration bindings and deferred work
were not changed.

## Automated validation

- Full frontend suite: **137 files, 1497 tests passed**.
- After the final header/auth presentation changes: shell **16/16** and focused
  auth/release-gates/wishlist **74/74** passed.
- Lint, translation completeness (**4368 EN / 4368 RU**), formatting of changed
  supported source files and `git diff --check`: passed.
- Final localised production build: passed for both languages. Configured bundle
  and component warning thresholds still emit advisories, including the guest
  controls stylesheet at 4.14 kB. No hard budget is exceeded and no budget was
  increased. The detail component remains below its 8 kB hard limit at 7.89 kB.

The machine-readable summary is
[verification.json](../evidence/UI-MEETING-20261216/verification.json).
Public-page screenshots remain locally in the ignored
`work/frontend-meeting-20261216/` directory: `home-desktop.jpg`, `home-mobile.jpg`,
`home-mobile-en.jpg`, `detail-mobile.jpg`, `guest-invitation-desktop.jpg` and
`guest-invitation-mobile.jpg`. Private credentials and account screenshots are
not included in this report or the commit.
