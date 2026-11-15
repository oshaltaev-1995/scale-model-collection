import { Component, input } from '@angular/core';

import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  selector: 'app-catalogue-section-header',
  imports: [InfoDisclosure],
  templateUrl: './catalogue-section-header.html',
  styleUrl: './catalogue-section-header.scss',
})
export class CatalogueSectionHeader {
  readonly title = input.required<string>();
  readonly compact = input(false);
  readonly logo = input<{
    logo_url?: string | null;
    logo_source_url?: string | null;
    logo_attribution?: string | null;
  }>();
  readonly details = input<string | null>();
  readonly detailsLabel = input($localize`:@@moreInformation:More information`);
  protected readonly logoSourceLabel = $localize`:@@catalogueLogoPublicSource:Logo source`;
}
