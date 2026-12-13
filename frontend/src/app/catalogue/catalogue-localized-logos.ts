import { Component, input, output, signal } from '@angular/core';

import { CatalogueLogoTarget } from '../core/catalogue-logo.service';
import { CatalogueLogoPage } from './catalogue-logo-page';

@Component({
  selector: 'app-catalogue-localized-logos',
  imports: [CatalogueLogoPage],
  templateUrl: './catalogue-localized-logos.html',
  styleUrl: './catalogue-localized-logos.scss',
})
export class CatalogueLocalizedLogos {
  readonly target = input.required<Pick<CatalogueLogoTarget, 'kind' | 'key'>>();
  readonly authorName = input('');
  readonly busyChange = output<boolean>();
  readonly dirtyChange = output<boolean>();
  private readonly languageBusy = signal({ ru: false, en: false });
  private readonly languageDirty = signal({ ru: false, en: false });

  protected setLanguageBusy(locale: 'ru' | 'en', busy: boolean): void {
    this.languageBusy.update((current) => ({ ...current, [locale]: busy }));
    const current = this.languageBusy();
    this.busyChange.emit(current.ru || current.en);
  }

  protected setLanguageDirty(locale: 'ru' | 'en', dirty: boolean): void {
    this.languageDirty.update((current) => ({ ...current, [locale]: dirty }));
    const current = this.languageDirty();
    this.dirtyChange.emit(current.ru || current.en);
  }
}
