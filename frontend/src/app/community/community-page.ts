import { DraftAlert } from '../ui/draft-alert';
import { quickEmoji } from '../ui/quick-emoji';
import { InfoDisclosure } from '../ui/info-disclosure';
import { PostDraft } from '../core/post-draft';
import { ReleaseFeatures } from '../core/release-features';
import type { ItemMedia } from '../core/collection.service';
import { HttpErrorResponse } from '@angular/common/http';
import { Location, NgTemplateOutlet } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  distinctUntilChanged,
  catchError,
  firstValueFrom,
  finalize,
  forkJoin,
  from,
  map,
  mergeMap,
  of,
  Subscription,
  switchMap,
  toArray,
  tap,
} from 'rxjs';

import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import {
  CommunityPost,
  CommunityFeedSource,
  CommunityFeedPage,
  CommunityPostLinkInput,
  CommunityService,
  PostAudience,
  RecommendationPostPreferenceKind,
} from '../core/community.service';
import { PublicProfileService } from '../core/public-profile.service';
import {
  CommunityReturnContext,
  SocialJourneyContextService,
} from '../core/social-journey-context.service';
import { CommunityPostCard } from './community-post-card';

interface RemovedPost {
  id: string;
  index: number;
}

type RecommendationUndo = { removed: RemovedPost[] } & (
  | { kind: 'post'; postId: string; message: string }
  | { kind: 'author'; handle: string; message: string }
);

@Component({
  imports: [
    DraftAlert,
    InfoDisclosure,
    CommunityPostCard,
    FormsModule,
    NgTemplateOutlet,
    RouterLink,
  ],
  selector: 'app-community-page',
  styleUrl: './community-page.scss',
  templateUrl: './community-page.html',
})
export class CommunityPage implements OnInit {
  private readonly community = inject(CommunityService);
  private readonly profiles = inject(PublicProfileService);
  private readonly catalogue = inject(CatalogueService);
  private readonly collections = inject(CollectionService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly returnContexts = inject(SocialJourneyContextService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly preview = inject(ReleaseFeatures).socialEnabled;
  protected readonly expanded = signal(false);
  protected readonly photos = signal<ItemMedia[]>([]);
  protected readonly selected = signal<ItemMedia[]>([]);
  protected readonly previews = signal<string[]>([]);
  private readonly draft = inject(PostDraft);
  protected photoSource(media: ItemMedia) {
    return (
      media.derivatives.find((d) => d.kind === 'gallery') ??
      media.derivatives.find((d) => d.kind === 'detail')
    )?.url;
  }
  protected pick(media: ItemMedia) {
    if (this.publishing()) return;
    if (this.selected().includes(media))
      this.selected.update((rows) => rows.filter((r) => r !== media));
    else if (this.selected().length + this.selectedFiles.length < 4)
      this.selected.update((rows) => [...rows, media]);
  }
  private clearFiles() {
    this.previews().forEach((src) => URL.revokeObjectURL(src));
    this.previews.set([]);
    this.selectedFiles = [];
  }
  protected discardFile(index: number) {
    URL.revokeObjectURL(this.previews()[index]);
    this.previews.update((rows) => rows.filter((_, i) => i !== index));
    this.selectedFiles.splice(index, 1);
  }
  private async prepareShare(id: string) {
    try {
      const item = await firstValueFrom(this.collections.getItem(id));
      const [reference, media] = await Promise.all([
        item.catalogue_item_id && !item.catalogue_link_state
          ? firstValueFrom(this.catalogue.getItem(item.catalogue_item_id))
          : null,
        firstValueFrom(this.collections.listMedia(id)),
      ]);
      if (this.destroyRef.destroyed || this.auth.user()?.id !== this.accountId) return;
      if (reference) this.linkCatalogue(reference);
      this.photos.set(
        media.filter(
          (m) =>
            m.collection_item_id === id && m.processing_status === 'ready' && !!this.photoSource(m),
        ),
      );
    } catch {
      this.composeError.set(
        $localize`:@@circleAttachmentsError:Could not load the model or photos. Reopen the model to try again.`,
      );
    } finally {
      this.preparing.set(false);
    }
  }
  protected readonly preparing = signal(false);
  protected readonly posts = signal<CommunityPost[]>([]);
  protected readonly impressionTokens = signal<Record<string, string>>({});
  protected readonly interactionPending = signal<string | null>(null);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly activeFeed = signal<CommunityFeedSource>('for_you');
  protected readonly profileMissing = signal(false);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly publishing = signal(false);
  protected readonly error = signal('');
  protected readonly composeError = signal('');
  protected readonly postingRestricted = signal(false);
  protected readonly notice = signal('');
  protected readonly recommendationUndo = signal<RecommendationUndo | null>(null);
  protected readonly recommendationPending = signal(false);
  protected readonly catalogueResults = signal<CatalogueItemReference[]>([]);
  protected readonly publicCollections = signal<CollectionSummary[]>([]);
  protected readonly linkedObjects = signal<CommunityPostLinkInput[]>([]);
  protected readonly linkedLabels = signal<Record<string, string>>({});
  protected readonly emoji = quickEmoji;
  protected readonly editorPanel = signal<'link' | 'emoji' | null>(null);
  protected togglePanel(name: 'link' | 'emoji'): void {
    this.editorPanel.update((value) => (value === name ? null : name));
  }
  protected insertSymbol(field: HTMLTextAreaElement, symbol: string): void {
    if (
      this.publishing() ||
      field.value.length + symbol.length - field.selectionEnd + field.selectionStart >
        field.maxLength
    )
      return;
    field.setRangeText(symbol, field.selectionStart, field.selectionEnd, 'end');
    this.body = field.value;
    this.editorPanel.set(null);
    field.focus();
  }
  protected body = '';
  protected audience: PostAudience = 'public';
  protected catalogueQuery = '';
  protected selectedCollectionId = '';
  protected selectedFiles: File[] = [];
  private feedRequest?: Subscription;
  private feedGeneration = 0;
  private readonly impressionQueue = new Set<string>();
  private impressionFlushTimer?: ReturnType<typeof setTimeout>;
  private recommendationUndoTimer?: ReturnType<typeof setTimeout>;
  private readonly returnKeys = new Map<string, string>();
  private loadedPageCursors: string[] = [];
  private pendingReturn: CommunityReturnContext | null = null;
  private prerequisitesReady = false;
  private routeLoadPending = true;
  private routeVisit = 0;
  private accountId = '';
  private pendingFeedNavigation: CommunityFeedSource | null = null;

  ngOnInit(): void {
    this.accountId = this.auth.user()?.id ?? '';
    this.destroyRef.onDestroy(() => this.clearFiles());
    this.destroyRef.onDestroy(() => {
      this.routeVisit += 1;
      this.feedGeneration += 1;
      this.feedRequest?.unsubscribe();
      if (this.impressionFlushTimer) clearTimeout(this.impressionFlushTimer);
      if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
    });
    const feedParams = this.route.queryParamMap.pipe(
      tap((query) => {
        if (query.get('compose') !== '1') return;
        this.expanded.set(true);
        const id = this.draft.take(this.accountId);
        if (id) {
          this.preparing.set(true);
          void this.prepareShare(id);
        }
      }),
      // Opening or collapsing a draft must not discard loaded pages or impressions.
      distinctUntilChanged(
        (previous, next) =>
          previous.get('feed') === next.get('feed') &&
          previous.get('socialReturn') === next.get('socialReturn'),
      ),
    );
    feedParams.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((query) => {
      const requestedFeed =
        this.preview && query.get('feed') === 'latest' ? 'for_you' : query.get('feed');
      const feed = this.isFeed(requestedFeed) ? requestedFeed : 'for_you';
      if (requestedFeed !== null && !this.isFeed(requestedFeed)) {
        void this.router.navigate([], {
          relativeTo: this.route,
          replaceUrl: true,
          queryParams: { feed: 'for_you', socialReturn: null },
          queryParamsHandling: 'merge',
        });
        return;
      }
      if (this.pendingFeedNavigation === feed && !query.get('socialReturn')) {
        this.pendingFeedNavigation = null;
        return;
      }
      this.routeVisit += 1;
      this.feedGeneration += 1;
      this.feedRequest?.unsubscribe();
      this.activeFeed.set(feed);
      this.resetFeedView();
      const key = query.get('socialReturn');
      const context =
        key && this.accountId && this.returnContexts.validKey(key)
          ? this.returnContexts.read(key, this.accountId)
          : null;
      this.pendingReturn =
        context?.source === 'community' && context.feed === feed ? context : null;
      this.routeLoadPending = true;
      if (this.prerequisitesReady) this.loadRouteFeed();
    });
    // Reading the feed never requires publishing a profile.
    const profile = this.profiles.getOwn().pipe(
      catchError((reason) => {
        if (this.profiles.isNotFound(reason)) return of(null);
        throw reason;
      }),
    );
    forkJoin({ profile, collections: this.collections.listCollections() })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ collections, profile }) => {
          this.profileMissing.set(!profile || profile.status === 'inactive');
          this.publicCollections.set(
            collections.filter((row) => row.visibility === 'public' && !row.archived_at),
          );
          this.prerequisitesReady = true;
          if (this.routeLoadPending) this.loadRouteFeed();
        },
        error: (reason) => {
          this.loading.set(false);
          this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected toggleComposer(): void {
    this.editorPanel.set(null);
    this.expanded.update((open) => !open);
    // A profile or collection link can open the form even on the current feed.
    // Remove its one-shot flag when the user collapses the draft.
    if (!this.expanded() && this.route.snapshot.queryParamMap.get('compose') === '1') {
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: { compose: null },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    }
  }

  protected searchCatalogue(): void {
    const query = this.catalogueQuery.trim();
    if (!query) {
      this.catalogueResults.set([]);
      return;
    }
    this.catalogue
      .listItems({ q: query, pageSize: 6 })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => this.catalogueResults.set(page.items),
        error: (reason) => this.composeError.set(this.catalogue.errorMessage(reason)),
      });
  }

  protected linkCatalogue(item: CatalogueItemReference): void {
    this.addLink(
      { kind: 'catalogue_item', target_id: item.id, role: 'subject' },
      `${item.manufacturer.name} · ${item.name}`,
    );
    this.catalogueResults.set([]);
    this.catalogueQuery = '';
  }

  protected linkCollection(): void {
    const row = this.publicCollections().find((item) => item.id === this.selectedCollectionId);
    if (!row) return;
    this.addLink({ kind: 'collection', target_id: row.id, role: 'reference' }, row.name);
    this.selectedCollectionId = '';
  }

  protected removeLink(link: CommunityPostLinkInput): void {
    this.linkedObjects.update((rows) =>
      rows.filter((row) => !(row.kind === link.kind && row.target_id === link.target_id)),
    );
  }

  protected selectFiles(event: Event): void {
    const input = event.target as HTMLInputElement;
    const files = Array.from(input.files ?? []).slice(
      0,
      4 - this.selected().length - this.selectedFiles.length,
    );
    input.value = '';
    this.selectedFiles.push(...files);
    this.previews.update((rows) => [...rows, ...files.map((file) => URL.createObjectURL(file))]);
    this.composeError.set('');
  }

  protected async publish(): Promise<void> {
    const body = this.body.trim();
    if (!body || this.publishing() || this.preparing() || this.accountId !== this.auth.user()?.id)
      return;
    this.editorPanel.set(null);
    this.publishing.set(true);
    this.postingRestricted.set(false);
    this.composeError.set('');
    this.notice.set('');
    try {
      const files = [...this.selectedFiles];
      for (const row of this.selected()) {
        const url = this.photoSource(row);
        if (!url) throw new Error('MEDIA_UNAVAILABLE');
        const result = await fetch(url, { credentials: 'omit' });
        if (!result.ok) throw new Error('MEDIA_UNAVAILABLE');
        const image = await result.blob();
        if (image.type !== 'image/webp') throw new Error('INVALID_DERIVATIVE');
        files.push(
          new File([image], 'model-' + (files.length + 1) + '.webp', { type: image.type }),
        );
      }
      if (this.destroyRef.destroyed || this.auth.user()?.id !== this.accountId) return;
      const post = await firstValueFrom(
        this.community.create({
          body,
          audience: this.audience,
          links: this.linkedObjects(),
        }),
      );
      let uploadFailed = false;
      for (const file of files) {
        try {
          const mediaType = this.uploadMediaType(file);
          const intent = await firstValueFrom(
            this.community.createMediaIntent(post.id, file.name, mediaType),
          );
          const form = new FormData();
          for (const [key, value] of Object.entries(intent.upload.fields)) form.append(key, value);
          form.append('file', file, file.name);
          const result = await fetch(intent.upload.url, {
            method: 'POST',
            body: form,
            credentials: 'omit',
          });
          if (!result.ok) throw new Error('POST_MEDIA_DIRECT_UPLOAD_FAILED');
          await firstValueFrom(this.community.finalizeMedia(intent.media_id));
        } catch {
          uploadFailed = true;
        }
      }
      this.body = '';
      this.audience = 'public';
      this.clearFiles();
      this.selected.set([]);
      this.photos.set([]);
      this.linkedObjects.set([]);
      this.linkedLabels.set({});
      this.notice.set(
        uploadFailed
          ? $localize`:@@communityPublishedMediaWarning:Post published. One or more images could not be attached.`
          : $localize`:@@communityPublished:Your post was shared.`,
      );
      if (this.preview && !uploadFailed) {
        await this.router.navigate(['/community/posts', post.id]);
      } else {
        this.loadPosts(null, false);
      }
    } catch (reason) {
      this.postingRestricted.set(
        reason instanceof HttpErrorResponse &&
          reason.error?.detail?.code === 'COMMUNITY_POSTING_RESTRICTED',
      );
      this.composeError.set(this.community.errorMessage(reason));
    } finally {
      this.publishing.set(false);
    }
  }

  protected loadMore(): void {
    const cursor = this.nextCursor();
    if (!cursor || this.loadingMore()) return;
    this.loadingMore.set(true);
    this.loadPosts(cursor, true);
  }

  protected selectFeed(source: CommunityFeedSource): void {
    if (source === this.activeFeed()) {
      if (this.error()) {
        this.resetFeedView();
        this.loadPosts(null, false);
      }
      return;
    }
    this.pendingFeedNavigation = source;
    this.routeVisit += 1;
    this.pendingReturn = null;
    this.activeFeed.set(source);
    this.loadedPageCursors = [];
    this.resetFeedView();
    this.loadPosts(null, false);
    void this.router
      .navigate([], {
        relativeTo: this.route,
        queryParams: { feed: source, socialReturn: null },
        queryParamsHandling: 'merge',
      })
      .catch(() => false);
  }

  protected postReturnQuery(post: CommunityPost): Record<string, string> | null {
    if (!this.accountId) return null;
    let key = this.returnKeys.get(post.id);
    if (!key) {
      key = this.returnContexts.createKey();
      this.returnKeys.set(post.id, key);
    }
    return { socialReturn: key };
  }

  protected rememberPostReturn(post: CommunityPost): void {
    const key = this.returnKeys.get(post.id);
    if (!key || !this.accountId) return;
    this.returnContexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      source: 'community',
      feed: this.activeFeed(),
      pageCursors: this.loadedPageCursors.slice(0, 5),
      scrollY: window.scrollY,
      focusId: post.id,
    });
    const origin = this.router.createUrlTree([], {
      relativeTo: this.route,
      queryParams: { feed: this.activeFeed(), socialReturn: key },
      queryParamsHandling: 'merge',
    });
    this.location.replaceState(this.router.serializeUrl(origin));
  }

  protected toggleReaction(post: CommunityPost): void {
    if (this.interactionPending()) return;
    const visit = this.routeVisit;
    this.interactionPending.set(post.id);
    const request = post.viewer_reacted
      ? this.community.unreact(post.id)
      : this.community.react(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (visit === this.routeVisit) this.interactionPending.set(null);
        }),
      )
      .subscribe({
        next: (state) => {
          if (visit === this.routeVisit) this.patchPost(post.id, state);
        },
        error: (reason) => {
          if (visit === this.routeVisit) this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected toggleSave(post: CommunityPost): void {
    if (this.interactionPending()) return;
    const visit = this.routeVisit;
    this.interactionPending.set(post.id);
    const request = post.viewer_saved
      ? this.community.unsave(post.id)
      : this.community.save(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (visit === this.routeVisit) this.interactionPending.set(null);
        }),
      )
      .subscribe({
        next: (state) => {
          if (visit === this.routeVisit) {
            this.patchPost(post.id, { viewer_saved: state.viewer_saved });
          }
        },
        error: (reason) => {
          if (visit === this.routeVisit) this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected observeRecommendation(token: string): void {
    if (this.activeFeed() !== 'for_you' || !token) return;
    this.impressionQueue.add(token);
    if (this.impressionQueue.size >= 48) {
      this.flushImpressions();
      return;
    }
    if (!this.impressionFlushTimer) {
      this.impressionFlushTimer = setTimeout(() => this.flushImpressions(), 600);
    }
  }

  protected setPostRecommendation(
    post: CommunityPost,
    kind: RecommendationPostPreferenceKind,
  ): void {
    if (this.recommendationPending() || this.activeFeed() !== 'for_you') return;
    const visit = this.routeVisit;
    this.recommendationPending.set(true);
    this.community
      .setPostRecommendationPreference(post.id, kind)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.recommendationPending.set(false)),
      )
      .subscribe({
        next: () => {
          if (!this.currentRecommendation(visit)) return;
          this.setRecommendationUndo({
            removed: this.removeRecommendedPosts((row) => row.id === post.id),
            kind: 'post',
            postId: post.id,
            message:
              kind === 'hide'
                ? $localize`:@@communityPostHidden:Post hidden from For You.`
                : $localize`:@@communityInterestAdjusted:Your recommendations have been adjusted.`,
          });
        },
        error: (reason) => {
          if (this.currentRecommendation(visit))
            this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected suppressRecommendationAuthor(post: CommunityPost): void {
    const handle = post.author.handle;
    if (!handle || this.recommendationPending() || this.activeFeed() !== 'for_you') return;
    const visit = this.routeVisit;
    this.recommendationPending.set(true);
    this.community
      .suppressRecommendationAuthor(handle)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.recommendationPending.set(false)),
      )
      .subscribe({
        next: () => {
          if (!this.currentRecommendation(visit)) return;
          this.setRecommendationUndo({
            removed: this.removeRecommendedPosts((row) => row.author.handle === handle),
            kind: 'author',
            handle,
            message: $localize`:@@communityAuthorSuppressed:This collector will no longer be recommended in For You.`,
          });
        },
        error: (reason) => {
          if (this.currentRecommendation(visit))
            this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected undoRecommendation(): void {
    const undo = this.recommendationUndo();
    if (!undo || this.recommendationPending() || this.activeFeed() !== 'for_you') return;
    const visit = this.routeVisit;
    this.recommendationPending.set(true);
    const request =
      undo.kind === 'post'
        ? this.community.clearPostRecommendationPreference(undo.postId)
        : this.community.clearRecommendationAuthor(undo.handle);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.recommendationPending.set(false)),
      )
      .subscribe({
        next: () => {
          if (!this.currentRecommendation(visit)) return;
          if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
          this.recommendationUndo.set(null);
          this.loading.set(true);
          this.loadedPageCursors = [];
          this.loadPosts(null, false, [], undo.removed);
        },
        error: (reason) => {
          if (this.currentRecommendation(visit))
            this.error.set(this.community.errorMessage(reason));
        },
      });
  }

  protected labelFor(link: CommunityPostLinkInput): string {
    return this.linkedLabels()[`${link.kind}:${link.target_id}`] ?? link.kind;
  }

  private addLink(link: CommunityPostLinkInput, label: string): void {
    const exists = this.linkedObjects().some(
      (row) => row.kind === link.kind && row.target_id === link.target_id,
    );
    if (exists) return;
    this.linkedObjects.update((rows) => [...rows, link]);
    this.linkedLabels.update((labels) => ({
      ...labels,
      [`${link.kind}:${link.target_id}`]: label,
    }));
  }

  private loadPosts(
    cursor: string | null,
    append: boolean,
    restoreCursors: readonly string[] = [],
    removed: RemovedPost[] = [],
  ): void {
    const source = this.activeFeed();
    const generation = append ? this.feedGeneration : ++this.feedGeneration;
    const visit = this.routeVisit;
    const accountId = this.accountId;
    if (!append) this.feedRequest?.unsubscribe();
    this.feedRequest = this.community
      .listFeed(source, cursor)
      .pipe(
        switchMap((page) =>
          removed.length ? this.restoreRecommendations(page, removed) : of(page),
        ),
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (generation === this.feedGeneration && source === this.activeFeed()) {
            this.loading.set(false);
            this.loadingMore.set(false);
          }
        }),
      )
      .subscribe({
        next: (page) => {
          if (
            generation !== this.feedGeneration ||
            source !== this.activeFeed() ||
            visit !== this.routeVisit ||
            accountId !== this.accountId ||
            (removed.length > 0 && !this.currentRecommendation(visit))
          )
            return;
          this.posts.update((rows) => {
            if (!append) return page.items;
            const loaded = new Set(rows.map((row) => row.id));
            return [...rows, ...page.items.filter((row) => !loaded.has(row.id))];
          });
          this.impressionTokens.update((tokens) =>
            append ? { ...tokens, ...page.impression_tokens } : page.impression_tokens,
          );
          this.nextCursor.set(page.next_cursor);
          if (append && cursor && !this.loadedPageCursors.includes(cursor)) {
            this.loadedPageCursors.push(cursor);
          }
          const nextRestore = restoreCursors[0];
          if (nextRestore && page.next_cursor === nextRestore) {
            this.loadPosts(nextRestore, true, restoreCursors.slice(1));
          } else {
            this.finishReturnRestore(generation, visit, accountId);
          }
        },
        error: (reason) => {
          if (generation === this.feedGeneration && source === this.activeFeed()) {
            this.error.set(this.community.errorMessage(reason));
          }
        },
      });
  }

  private loadRouteFeed(): void {
    this.routeLoadPending = false;
    this.loadedPageCursors = [];
    const restoreCursors = this.pendingReturn?.pageCursors ?? [];
    this.loading.set(true);
    this.loadPosts(null, false, restoreCursors);
  }

  private resetFeedView(): void {
    this.recommendationUndo.set(null);
    if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
    this.posts.set([]);
    this.impressionTokens.set({});
    this.impressionQueue.clear();
    if (this.impressionFlushTimer) clearTimeout(this.impressionFlushTimer);
    this.impressionFlushTimer = undefined;
    this.nextCursor.set(null);
    this.interactionPending.set(null);
    this.error.set('');
    this.loading.set(true);
    this.loadingMore.set(false);
  }

  private finishReturnRestore(generation: number, visit: number, accountId: string): void {
    const context = this.pendingReturn;
    this.pendingReturn = null;
    if (!context) return;
    requestAnimationFrame(() => {
      if (
        generation !== this.feedGeneration ||
        visit !== this.routeVisit ||
        accountId !== this.accountId
      )
        return;
      const card = document.querySelector<HTMLElement>(
        `[data-community-post="${CSS.escape(context.focusId)}"] .post-open-link`,
      );
      if (card) {
        card.focus({ preventScroll: true });
        window.scrollTo({ top: context.scrollY, behavior: 'auto' });
      } else {
        document.querySelector<HTMLElement>('#community-posts-heading')?.focus();
      }
    });
  }

  private isFeed(value: string | null): value is CommunityFeedSource {
    return value === 'for_you' || value === 'latest' || value === 'following';
  }

  private patchPost(postId: string, patch: Partial<CommunityPost>): void {
    this.posts.update((rows) =>
      rows.map((row) => (row.id === postId ? { ...row, ...patch } : row)),
    );
  }

  private currentRecommendation(visit: number): boolean {
    return (
      visit === this.routeVisit &&
      this.activeFeed() === 'for_you' &&
      this.auth.user()?.id === this.accountId
    );
  }

  private removeRecommendedPosts(predicate: (post: CommunityPost) => boolean): RemovedPost[] {
    const removed = this.posts().flatMap((row, index) =>
      predicate(row) ? [{ id: row.id, index }] : [],
    );
    const removedIds = new Set(removed.map((row) => row.id));
    const currentTokens = this.impressionTokens();
    for (const postId of removedIds) {
      const token = currentTokens[postId];
      if (token) this.impressionQueue.delete(token);
    }
    this.posts.update((rows) => rows.filter((post) => !removedIds.has(post.id)));
    this.impressionTokens.update((tokens) =>
      Object.fromEntries(Object.entries(tokens).filter(([postId]) => !removedIds.has(postId))),
    );
    return removed;
  }

  // A recorded impression can exclude a post from the refreshed ranking for seven days.
  // Undo restores this view only, using fresh, still-public projections and no cached content.
  private restoreRecommendations(page: CommunityFeedPage, removed: RemovedPost[]) {
    const missing = removed.filter(({ id }) => !page.items.some((post) => post.id === id));
    if (!missing.length) return of(page);
    return from(missing).pipe(
      mergeMap(
        ({ id, index }) =>
          this.community.get(id).pipe(
            map((post) => ({ index, post })),
            catchError(() => of(null)),
          ),
        4,
      ),
      toArray(),
      map((results) => {
        const items = [...page.items];
        const available = results.filter((result) => result !== null);
        for (const { index, post } of available.sort((a, b) => a.index - b.index)) {
          if (post.audience === 'public' && post.author.state === 'active' && !post.is_owner) {
            items.splice(index, 0, post);
          }
        }
        return { ...page, items };
      }),
    );
  }

  private setRecommendationUndo(undo: RecommendationUndo): void {
    if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
    this.recommendationUndo.set(undo);
    this.recommendationUndoTimer = setTimeout(() => {
      this.recommendationUndo.set(null);
      this.recommendationUndoTimer = undefined;
    }, 8_000);
  }

  private flushImpressions(): void {
    if (this.impressionFlushTimer) clearTimeout(this.impressionFlushTimer);
    this.impressionFlushTimer = undefined;
    const tokens = Array.from(this.impressionQueue).slice(0, 48);
    for (const token of tokens) this.impressionQueue.delete(token);
    if (!tokens.length) return;
    this.community
      .acknowledgeImpressions(tokens)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({ error: () => undefined });
    if (this.impressionQueue.size) {
      this.impressionFlushTimer = setTimeout(() => this.flushImpressions(), 600);
    }
  }

  private uploadMediaType(file: File): string {
    if (file.type) return file.type;
    const extension = file.name.split('.').pop()?.toLowerCase();
    const fallback: Record<string, string> = {
      jpg: 'image/jpeg',
      jpeg: 'image/jpeg',
      png: 'image/png',
      webp: 'image/webp',
      heic: 'image/heic',
      heif: 'image/heif',
    };
    return fallback[extension ?? ''] ?? 'application/octet-stream';
  }
}
