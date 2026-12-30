import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { CollectionService } from '../core/collection.service';
import {
  PrivacyCollectionSummary,
  PrivacyItemSummary,
  PrivacyOverview,
  PrivacyOverviewService,
  PrivacyReason,
  PrivacyShareLinkSummary,
} from '../core/privacy-overview.service';
import { communityPreview } from '../core/community-preview';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { AccountNav } from '../ui/account-nav';
import type { ShareLinkCreated, ShareTarget } from '../core/share-link.service';

import { ModerationDecisions } from '../ui/moderation-decisions';

import { InfoDisclosure } from '../ui/info-disclosure';
import { BlockedCollectors } from './blocked-collectors';

@Component({
  imports: [
    AccountNav,
    BlockedCollectors,
    NgTemplateOutlet,
    InfoDisclosure,
    ModerationDecisions,
    DatePipe,
    RouterLink,
  ],
  selector: 'app-privacy-page',
  styleUrl: './privacy-page.scss',
  templateUrl: './privacy-page.html',
})
export class PrivacyPage implements OnInit {
  private readonly overviewApi = inject(PrivacyOverviewService);
  private readonly collectionApi = inject(CollectionService);

  protected readonly messagingEnabled = inject(RuntimeCapabilityService).messagingExchangeEnabled;
  protected readonly showReviews = communityPreview;
  protected readonly collectionPages = $localize`:@@privacyCollectionsPagination:Public Collections pages`;
  protected readonly itemPages = $localize`:@@privacyItemsPagination:Public Items pages`;
  protected readonly linkPages = $localize`:@@privacyShareLinksPagination:Share-link pages`;
  protected readonly overview = signal<PrivacyOverview | null>(null);
  protected readonly loading = signal(true);
  protected readonly pendingKey = signal('');
  protected readonly notice = signal('');
  protected readonly error = signal('');
  protected readonly generatedShareUrl = signal('');
  protected readonly generatedShareTarget = signal('');
  protected readonly collectionsPage = signal(1);
  protected readonly itemsPage = signal(1);
  protected readonly shareLinksPage = signal(1);

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.overviewApi
      .getOverview(this.collectionsPage(), this.itemsPage(), this.shareLinksPage())
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (overview) => this.overview.set(overview),
        error: () =>
          this.error.set(
            $localize`:@@privacyOverviewLoadError:Could not load privacy and sharing settings.`,
          ),
      });
  }

  protected effectiveLabel(reason: PrivacyReason): string {
    const labels: Record<PrivacyReason, string> = {
      public_eligible: $localize`:@@privacyVisibleNow:Visible now`,
      profile_missing: $localize`:@@privacyProfileMissingState:Public setting saved — create a public profile to make it visible`,
      profile_inactive: $localize`:@@privacyProfileInactiveState:Public setting saved — your public profile is inactive`,
      account_inactive: $localize`:@@privacyAccountInactiveState:Not currently visible — account is inactive`,
      resource_archived: $localize`:@@privacyArchivedState:Public setting saved — archived content is not visible`,
      resource_deleted: $localize`:@@privacyDeletedState:Public setting saved — deleted content is not visible`,
      resource_private: $localize`:@@visibilityPrivate:Private`,
    };
    return labels[reason];
  }

  protected shareAccessLabel(link: PrivacyShareLinkSummary): string {
    if (link.access_reason === 'available')
      return $localize`:@@privacyShareAccessible:Accessible to anyone with the link`;
    if (link.access_reason === 'target_archived')
      return $localize`:@@privacyShareArchived:Unavailable — target is archived`;
    if (link.access_reason === 'target_deleted')
      return $localize`:@@privacyShareDeleted:Unavailable — target is deleted`;
    return $localize`:@@privacyShareAccountInactive:Unavailable — account is inactive`;
  }

  protected makeCollectionPrivate(collection: PrivacyCollectionSummary): void {
    const details = [
      $localize`:@@privacyCollectionPrivateWarning:This will hide the collection page. Public items inside it will remain public individually.`,
    ];
    if (collection.active_share_link)
      details.push(
        $localize`:@@privacyPrivateKeepsShareWarning:Its active share link will keep working until you revoke it.`,
      );
    if (!globalThis.confirm(details.join('\n\n'))) return;
    const key = `collection:${collection.id}`;
    this.pendingKey.set(key);
    this.collectionApi
      .setCollectionVisibility(collection.id, 'private', collection.updated_at)
      .pipe(finalize(() => this.pendingKey.set('')))
      .subscribe({
        next: () => {
          this.notice.set($localize`:@@privacyCollectionMadePrivate:Collection is now private.`);
          this.load();
        },
        error: () => this.mutationError(),
      });
  }

  protected makeItemPrivate(item: PrivacyItemSummary): void {
    const message = item.active_share_link
      ? $localize`:@@privacyItemPrivateLinkWarning:Making this item private removes its public page, but its active share link will keep working until you revoke it.`
      : $localize`:@@privacyItemPrivateWarning:Make this item private? Its public page will stop working.`;
    if (!globalThis.confirm(message)) return;
    const key = `item:${item.id}`;
    this.pendingKey.set(key);
    this.collectionApi
      .setItemVisibility(item.id, 'private', item.updated_at)
      .pipe(finalize(() => this.pendingKey.set('')))
      .subscribe({
        next: () => {
          this.notice.set($localize`:@@privacyItemMadePrivate:Item is now private.`);
          this.load();
        },
        error: () => this.mutationError(),
      });
  }

  protected revoke(link: PrivacyShareLinkSummary): void {
    if (
      !globalThis.confirm(
        $localize`:@@revokeShareConfirm:Revoke this share link? The old address will stop working immediately.`,
      )
    )
      return;
    const target = this.targetPath(link);
    const key = `share:${link.target_type}:${link.target_id}`;
    this.pendingKey.set(key);
    this.collectionApi
      .revokeShareLink(target, link.target_id, link.updated_at)
      .pipe(finalize(() => this.pendingKey.set('')))
      .subscribe({
        next: () => {
          this.clearGeneratedLink(link);
          this.notice.set($localize`:@@shareRevoked:Link revoked.`);
          this.load();
        },
        error: () => this.mutationError(),
      });
  }

  protected regenerate(link: PrivacyShareLinkSummary): void {
    if (
      !globalThis.confirm(
        $localize`:@@regenerateShareConfirm:Create a new share link? The old address will stop working immediately.`,
      )
    )
      return;
    const target = this.targetPath(link);
    const key = `share:${link.target_type}:${link.target_id}`;
    this.pendingKey.set(key);
    this.collectionApi
      .regenerateShareLink(target, link.target_id, link.updated_at)
      .pipe(finalize(() => this.pendingKey.set('')))
      .subscribe({
        next: (created) => {
          this.receiveShareLink(link, created);
          this.notice.set(
            $localize`:@@shareCreated:Share link created. Copy it now; it is not stored in recoverable form.`,
          );
          this.load();
        },
        error: () => this.mutationError(),
      });
  }

  protected async copyGeneratedLink(): Promise<void> {
    const value = this.generatedShareUrl();
    if (!value || !globalThis.navigator?.clipboard) {
      this.error.set(
        $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
      );
      return;
    }
    try {
      await globalThis.navigator.clipboard.writeText(value);
      this.notice.set($localize`:@@shareCopied:Link copied.`);
    } catch {
      this.error.set(
        $localize`:@@shareCopyUnavailable:Copy is unavailable. Select the address manually.`,
      );
    }
  }

  protected shareTargetKey(link: PrivacyShareLinkSummary): string {
    return `${link.target_type}:${link.target_id}`;
  }

  protected changePage(kind: 'collections' | 'items' | 'links', page: number): void {
    const pages = {
      collections: this.collectionsPage,
      items: this.itemsPage,
      links: this.shareLinksPage,
    };
    pages[kind].set(page);
    this.load();
  }

  protected hasPublicItemsInPrivateCollections(overview: PrivacyOverview): boolean {
    return overview.public_items.some((item) => item.collection_visibility === 'private');
  }

  protected manageTargetRoute(link: PrivacyShareLinkSummary): string[] {
    return link.target_type === 'collection'
      ? ['/collections']
      : ['/collections/models', link.target_id];
  }

  private targetPath(link: PrivacyShareLinkSummary): ShareTarget {
    return link.target_type === 'collection' ? 'collections' : 'items';
  }

  private receiveShareLink(link: PrivacyShareLinkSummary, created: ShareLinkCreated): void {
    const locale = globalThis.location.pathname.match(/^\/(en|ru)(?:\/|$)/u)?.[1];
    const localizedPath = locale ? `/${locale}${created.share_path}` : created.share_path;
    this.generatedShareTarget.set(this.shareTargetKey(link));
    this.generatedShareUrl.set(new URL(localizedPath, globalThis.location.origin).toString());
  }

  private clearGeneratedLink(link: PrivacyShareLinkSummary): void {
    if (this.generatedShareTarget() !== this.shareTargetKey(link)) return;
    this.generatedShareTarget.set('');
    this.generatedShareUrl.set('');
  }

  private mutationError(): void {
    this.notice.set('');
    this.load();
    this.error.set(
      $localize`:@@privacyMutationError:Privacy state changed or could not be saved. Reload and try again.`,
    );
  }
}
