# UI References

These images are visual references for the Scale Model Collection UI.

They are **not final designs** and must not be copied literally.

## Approved ideas

- persistent left-side desktop navigation;
- restrained, clean application layout;
- large primary item photo;
- several photo thumbnails near the primary image;
- compact item identity/summary block next to the gallery;
- information presented in small meaningful cards rather than one long form;
- clear separation between overview, characteristics, history, photos and notes;
- responsive adaptation for mobile.

## Elements to combine

The preferred future item-detail direction combines:

1. the left application navigation shown in the sidebar-oriented references;
2. the large photo gallery and right-side summary layout shown in the hero/gallery reference;
3. compact information cards below the hero area.

No single reference image represents the final approved page.

## Not approved

Do not infer product requirements from decorative fields visible in generated references.

In particular, do not add fields merely because they appear in an image, such as:

- physical length;
- physical width;
- physical weight;
- arbitrary cabinet-position widgets;
- decorative statistics without domain support.

The domain documentation remains authoritative.

## Functional rule

Every visible action in the implemented application must map to real domain behaviour.

Do not create decorative buttons or controls with no implemented workflow.

Examples:

- Add valuation -> creates a Valuation.
- Sell -> runs the Disposition workflow.
- Archive -> performs the explicit archive operation.
- Add photo -> must use the real private-media workflow once implemented.

## Privacy

Financial information, seller/provenance information, private notes and private photos remain private by default.

## Responsive behaviour

Desktop references establish visual direction only.

Mobile layouts must be designed responsively rather than shrinking the desktop page.

The mobile application must prioritise:

- viewing an item;
- searching;
- Quick Add;
- taking/uploading photos;
- editing important fields;
- recording collection activity.