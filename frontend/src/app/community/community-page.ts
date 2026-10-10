import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom, finalize, forkJoin, Subscription } from 'rxjs';

import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import {
  CommunityPost,
  CommunityFeedSource,
  CommunityPostLinkInput,
  CommunityService,
  PostAudience,
  RecommendationPostPreferenceKind,
  SavedCommunityPost,
} from '../core/community.service';
import { PublicProfileService } from '../core/public-profile.service';
import { CommunityPostCard } from './community-post-card';

type RecommendationUndo =
  | { kind: 'post'; postId: string; message: string }
  | { kind: 'author'; handle: string; message: string };

@Component({
  imports: [CommunityPostCard, FormsModule, RouterLink],
  selector: 'app-community-page',
  styleUrl: './community-page.scss',
  templateUrl: './community-page.html',
})
export class CommunityPage implements OnInit {
  private readonly community = inject(CommunityService);
  private readonly profiles = inject(PublicProfileService);
  private readonly catalogue = inject(CatalogueService);
  private readonly collections = inject(CollectionService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly posts = signal<CommunityPost[]>([]);
  protected readonly impressionTokens = signal<Record<string, string>>({});
  protected readonly savedPosts = signal<SavedCommunityPost[]>([]);
  protected readonly savedCursor = signal<string | null>(null);
  protected readonly interactionPending = signal<string | null>(null);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly activeFeed = signal<CommunityFeedSource>('for_you');
  protected readonly profileMissing = signal(false);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly publishing = signal(false);
  protected readonly error = signal('');
  protected readonly composeError = signal('');
  protected readonly notice = signal('');
  protected readonly recommendationUndo = signal<RecommendationUndo | null>(null);
  protected readonly recommendationPending = signal(false);
  protected readonly catalogueResults = signal<CatalogueItemReference[]>([]);
  protected readonly publicCollections = signal<CollectionSummary[]>([]);
  protected readonly linkedObjects = signal<CommunityPostLinkInput[]>([]);
  protected readonly linkedLabels = signal<Record<string, string>>({});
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

  ngOnInit(): void {
    this.destroyRef.onDestroy(() => {
      if (this.impressionFlushTimer) clearTimeout(this.impressionFlushTimer);
      if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
    });
    forkJoin({ profile: this.profiles.getOwn(), collections: this.collections.listCollections() })
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ collections }) => {
          this.publicCollections.set(
            collections.filter((row) => row.visibility === 'public' && !row.archived_at),
          );
          this.loadPosts(null, false);
          this.loadSaved(null, false);
        },
        error: (reason) => {
          this.loading.set(false);
          if (this.profiles.isNotFound(reason)) this.profileMissing.set(true);
          else this.error.set(this.community.errorMessage(reason));
        },
      });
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
    const files = Array.from((event.target as HTMLInputElement).files ?? []).slice(0, 4);
    this.selectedFiles = files;
    this.composeError.set('');
  }

  protected async publish(): Promise<void> {
    const body = this.body.trim();
    if (!body || this.publishing()) return;
    this.publishing.set(true);
    this.composeError.set('');
    this.notice.set('');
    try {
      const post = await firstValueFrom(
        this.community.create({
          body,
          audience: this.audience,
          links: this.linkedObjects(),
        }),
      );
      let uploadFailed = false;
      for (const file of this.selectedFiles) {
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
      this.selectedFiles = [];
      this.linkedObjects.set([]);
      this.linkedLabels.set({});
      this.notice.set(
        uploadFailed
          ? $localize`:@@communityPublishedMediaWarning:Post published. One or more images could not be attached.`
          : $localize`:@@communityPublished:Your post was shared.`,
      );
      this.loadPosts(null, false);
    } catch (reason) {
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
    if (source === this.activeFeed() && !this.error()) return;
    this.activeFeed.set(source);
    this.posts.set([]);
    this.impressionTokens.set({});
    this.impressionQueue.clear();
    if (this.impressionFlushTimer) clearTimeout(this.impressionFlushTimer);
    this.impressionFlushTimer = undefined;
    this.nextCursor.set(null);
    this.error.set('');
    this.loading.set(true);
    this.loadPosts(null, false);
  }

  protected toggleReaction(post: CommunityPost): void {
    if (this.interactionPending()) return;
    this.interactionPending.set(post.id);
    const request = post.viewer_reacted
      ? this.community.unreact(post.id)
      : this.community.react(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(null)),
      )
      .subscribe({
        next: (state) => this.patchPost(post.id, state),
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  protected toggleSave(post: CommunityPost): void {
    if (this.interactionPending()) return;
    this.interactionPending.set(post.id);
    const request = post.viewer_saved
      ? this.community.unsave(post.id)
      : this.community.save(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(null)),
      )
      .subscribe({
        next: (state) => {
          this.patchPost(post.id, { viewer_saved: state.viewer_saved });
          this.loadSaved(null, false);
        },
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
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
    this.recommendationPending.set(true);
    this.community
      .setPostRecommendationPreference(post.id, kind)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.recommendationPending.set(false)),
      )
      .subscribe({
        next: () => {
          this.removeRecommendedPosts((row) => row.id === post.id);
          this.setRecommendationUndo({
            kind: 'post',
            postId: post.id,
            message:
              kind === 'hide'
                ? $localize`:@@communityPostHidden:Post hidden from For You.`
                : $localize`:@@communityInterestAdjusted:Your recommendations have been adjusted.`,
          });
        },
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  protected suppressRecommendationAuthor(post: CommunityPost): void {
    const handle = post.author.handle;
    if (!handle || this.recommendationPending() || this.activeFeed() !== 'for_you') return;
    this.recommendationPending.set(true);
    this.community
      .suppressRecommendationAuthor(handle)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.recommendationPending.set(false)),
      )
      .subscribe({
        next: () => {
          this.removeRecommendedPosts((row) => row.author.handle === handle);
          this.setRecommendationUndo({
            kind: 'author',
            handle,
            message: $localize`:@@communityAuthorSuppressed:This collector will no longer be recommended in For You.`,
          });
        },
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  protected undoRecommendation(): void {
    const undo = this.recommendationUndo();
    if (!undo || this.recommendationPending()) return;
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
          if (this.recommendationUndoTimer) clearTimeout(this.recommendationUndoTimer);
          this.recommendationUndo.set(null);
          this.loading.set(true);
          this.loadPosts(null, false);
        },
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  protected removeUnavailableSave(row: SavedCommunityPost): void {
    if (this.interactionPending()) return;
    this.interactionPending.set(row.saved_id);
    this.community
      .removeSaved(row.saved_id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(null)),
      )
      .subscribe({
        next: () =>
          this.savedPosts.update((rows) => rows.filter((item) => item.saved_id !== row.saved_id)),
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  protected loadMoreSaved(): void {
    const cursor = this.savedCursor();
    if (cursor) this.loadSaved(cursor, true);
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

  private loadPosts(cursor: string | null, append: boolean): void {
    const source = this.activeFeed();
    const generation = append ? this.feedGeneration : ++this.feedGeneration;
    if (!append) this.feedRequest?.unsubscribe();
    this.feedRequest = this.community
      .listFeed(source, cursor)
      .pipe(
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
          if (generation !== this.feedGeneration || source !== this.activeFeed()) return;
          this.posts.update((rows) => (append ? [...rows, ...page.items] : page.items));
          this.impressionTokens.update((tokens) =>
            append ? { ...tokens, ...page.impression_tokens } : page.impression_tokens,
          );
          this.nextCursor.set(page.next_cursor);
        },
        error: (reason) => {
          if (generation === this.feedGeneration && source === this.activeFeed()) {
            this.error.set(this.community.errorMessage(reason));
          }
        },
      });
  }

  private loadSaved(cursor: string | null, append: boolean): void {
    this.community
      .listSaved(cursor)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (page) => {
          this.savedPosts.update((rows) => (append ? [...rows, ...page.items] : page.items));
          this.savedCursor.set(page.next_cursor);
        },
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }

  private patchPost(postId: string, patch: Partial<CommunityPost>): void {
    this.posts.update((rows) =>
      rows.map((row) => (row.id === postId ? { ...row, ...patch } : row)),
    );
    this.savedPosts.update((rows) =>
      rows.map((row) =>
        row.post?.id === postId ? { ...row, post: { ...row.post, ...patch } } : row,
      ),
    );
  }

  private removeRecommendedPosts(predicate: (post: CommunityPost) => boolean): void {
    const removedIds = new Set(
      this.posts()
        .filter(predicate)
        .map((post) => post.id),
    );
    const currentTokens = this.impressionTokens();
    for (const postId of removedIds) {
      const token = currentTokens[postId];
      if (token) this.impressionQueue.delete(token);
    }
    this.posts.update((rows) => rows.filter((post) => !removedIds.has(post.id)));
    this.impressionTokens.update((tokens) =>
      Object.fromEntries(Object.entries(tokens).filter(([postId]) => !removedIds.has(postId))),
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
