import { Component, computed, inject, input, output } from '@angular/core';
import { Router, RouterLink, UrlTree } from '@angular/router';

type CatalogueMediaTopView = 'models' | 'images' | 'history';
export type CatalogueMediaDestination = CatalogueMediaTopView | 'attention';
type CatalogueMediaView = CatalogueMediaDestination | 'r7' | 'submissions';

@Component({
  imports: [RouterLink],
  selector: 'app-catalogue-media-workspace-nav',
  styleUrl: './catalogue-media-workspace-nav.scss',
  template: `
    <nav
      class="workspace-views"
      aria-label="Catalogue media workspace views"
      i18n-aria-label="@@catalogueMediaAuditViews"
    >
      <button
        class="admin-action"
        type="button"
        [attr.aria-current]="topView() === 'models' ? 'page' : null"
        (click)="viewChange.emit('models')"
        i18n="@@catalogueIllustrationReviewTitle"
      >
        Review queue
      </button>
      <button
        class="admin-action"
        type="button"
        [attr.aria-current]="topView() === 'images' ? 'page' : null"
        (click)="viewChange.emit('images')"
        i18n="@@catalogueMediaAuditImagesView"
      >
        Images
      </button>
      <button
        class="admin-action"
        type="button"
        [attr.aria-current]="topView() === 'history' ? 'page' : null"
        (click)="viewChange.emit('history')"
        i18n="@@catalogueMediaAuditHistoryView"
      >
        History
      </button>
    </nav>

    @if (topView() === 'images') {
      <div class="library-workspace-row">
        @if (canViewSubmissions()) {
          <nav
            class="library-scope"
            aria-label="Image library scope"
            i18n-aria-label="@@catalogueMediaLibraryScope"
          >
            <a
              class="admin-action"
              [routerLink]="imagesTarget()"
              [attr.aria-current]="view() === 'images' ? 'page' : null"
              i18n="@@catalogueMediaAvailableLibrary"
              >All available images</a
            >
            <a
              class="admin-action"
              routerLink="/catalogue/media"
              [queryParams]="view() === 'images' ? { return: router.url } : null"
              [queryParamsHandling]="view() === 'submissions' ? 'preserve' : 'replace'"
              [attr.aria-current]="view() === 'submissions' ? 'page' : null"
              i18n="@@catalogueMediaHistoryTitle"
              >My submissions</a
            >
          </nav>
        }
        <button
          class="admin-action"
          type="button"
          class="library-attention"
          (click)="viewChange.emit('attention')"
          i18n="@@catalogueMediaAuditAttentionView"
        >
          Needs attention
        </button>
      </div>
    }
  `,
})
export class CatalogueMediaWorkspaceNav {
  protected readonly router = inject(Router);
  readonly view = input.required<CatalogueMediaView>();
  readonly canViewSubmissions = input(false);
  readonly imagesReturn = input<UrlTree>();
  readonly viewChange = output<CatalogueMediaDestination>();

  protected readonly topView = computed<CatalogueMediaTopView>(() => {
    const view = this.view();
    if (view === 'images' || view === 'submissions') return 'images';
    return view === 'history' ? 'history' : 'models';
  });

  protected imagesTarget(): UrlTree {
    if (this.view() === 'images') return this.router.parseUrl(this.router.url);
    return (
      this.imagesReturn() ??
      this.router.createUrlTree(['/catalogue/media-review'], { queryParams: { view: 'images' } })
    );
  }
}
