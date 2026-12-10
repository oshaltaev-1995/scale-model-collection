import { Component, computed, input } from '@angular/core';

@Component({
  selector: 'app-catalogue-section-header',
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
  protected readonly description = computed(() => this.details()?.trim() || '');
  protected readonly logoSourceLabel = $localize`:@@catalogueLogoPublicSource:Logo source`;
}
