import { Title } from '@angular/platform-browser';
import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, finalize, map, Observable, of, switchMap } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { DiscussionService, PublicItemComment } from '../core/discussion.service';
import { PublicCollectionService, PublicItem } from '../core/public-collection.service';
import { OwnerPublicProfile, PublicProfileService } from '../core/public-profile.service';
import { SavedContentService, SavedState } from '../core/saved-content.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-public-item-page',
  styleUrl: './public-item-page.scss',
  templateUrl: './public-item-page.html',
})
export class PublicItemPage implements OnInit {
  private readonly api = inject(PublicCollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);
  private readonly auth = inject(AuthService);
  private readonly saved = inject(SavedContentService);
  private readonly discussion = inject(DiscussionService);
  private readonly profiles = inject(PublicProfileService);
  private readonly destroyRef = inject(DestroyRef);
  private handle = '';
  private publicId = '';
  private commentsPage = 0;

  protected readonly item = signal<PublicItem | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly savedState = signal<SavedState | null>(null);
  protected readonly savePending = signal(false);
  protected readonly saveMessage = signal('');
  protected readonly comments = signal<PublicItemComment[]>([]);
  protected readonly commentsTotal = signal(0);
  protected readonly commentsLoading = signal(false);
  protected readonly commentsLoadingMore = signal(false);
  protected readonly commentsError = signal('');
  protected readonly commentsPageError = signal('');
  protected readonly viewerAuthenticated = signal(false);
  protected readonly ownProfile = signal<OwnerPublicProfile | null>(null);
  protected readonly profileStateReady = signal(false);
  protected readonly commentBody = signal('');
  protected readonly commentPending = signal(false);
  protected readonly deletingCommentId = signal<string | null>(null);
  protected readonly commentMessage = signal('');
  protected readonly commentError = signal('');

  ngOnInit(): void {
    this.handle = this.route.snapshot.paramMap.get('handle') ?? '';
    this.publicId = this.route.snapshot.paramMap.get('publicItemId') ?? '';
    this.api
      .getItem(this.handle, this.publicId)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (item) => {
          this.item.set(item);
          this.title.setTitle(`${item.name} — ${item.owner.display_name}`);
          this.loadSavedState(item);
          this.loadCommentCapability();
          this.loadComments(true);
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set($localize`:@@publicItemLoadError:This public item could not be loaded.`);
        },
      });
  }

  protected canComment(): boolean {
    return this.ownProfile()?.status === 'active';
  }

  protected canDelete(comment: PublicItemComment): boolean {
    return this.ownProfile()?.handle === comment.author.handle;
  }

  protected hasMoreComments(): boolean {
    return this.comments().length < this.commentsTotal();
  }

  protected updateCommentBody(event: Event): void {
    this.commentBody.set((event.target as HTMLTextAreaElement).value);
  }

  protected loadMoreComments(): void {
    if (this.commentsLoadingMore() || !this.hasMoreComments()) return;
    this.loadComments(false);
  }

  protected retryComments(): void {
    this.loadComments(true);
  }

  protected postComment(event: Event): void {
    event.preventDefault();
    const body = this.commentBody().trim();
    if (!body || !this.canComment() || this.commentPending()) return;
    this.commentPending.set(true);
    this.commentError.set('');
    this.commentMessage.set('');
    this.discussion
      .create(this.handle, this.publicId, body)
      .pipe(
        finalize(() => this.commentPending.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (comment) => {
          this.mergeComments([comment]);
          this.commentsTotal.update((total) => total + 1);
          this.commentBody.set('');
          this.commentMessage.set($localize`:@@commentPosted:Comment posted.`);
        },
        error: (reason: unknown) => this.commentError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected deleteComment(comment: PublicItemComment): void {
    if (!this.canDelete(comment) || this.deletingCommentId()) return;
    this.deletingCommentId.set(comment.id);
    this.commentError.set('');
    this.commentMessage.set('');
    this.discussion
      .remove(comment.id)
      .pipe(
        finalize(() => this.deletingCommentId.set(null)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          this.comments.update((comments) => comments.filter((entry) => entry.id !== comment.id));
          this.commentsTotal.update((total) => Math.max(0, total - 1));
          this.commentMessage.set($localize`:@@commentDeleted:Comment deleted.`);
        },
        error: (reason: unknown) => this.commentError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected toggleSaved(): void {
    const current = this.item();
    const state = this.savedState();
    if (!current || !state?.can_save || this.savePending()) return;
    this.savePending.set(true);
    this.saveMessage.set('');
    const request: Observable<string | null> =
      state.viewer_saved && state.saved_id
        ? this.saved.remove(state.saved_id).pipe(map(() => null))
        : this.saved
            .saveItem(current.owner.handle, current.public_id)
            .pipe(map((result) => result.saved_id));
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (savedId) => {
        this.savedState.set({
          can_save: true,
          viewer_saved: !state.viewer_saved,
          saved_id: savedId,
          reason: 'available',
        });
        this.savePending.set(false);
      },
      error: (reason: unknown) => {
        this.saveMessage.set(this.saved.errorMessage(reason));
        this.savePending.set(false);
      },
    });
  }

  private loadSavedState(item: PublicItem): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) =>
          user ? this.saved.itemState(item.owner.handle, item.public_id) : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (state) => this.savedState.set(state),
        error: () => this.savedState.set(null),
      });
  }

  private loadCommentCapability(): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) => {
          this.viewerAuthenticated.set(user !== null);
          return user
            ? this.profiles.getOwn().pipe(catchError(() => of(null)))
            : of<OwnerPublicProfile | null>(null);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((profile) => {
        this.ownProfile.set(profile);
        this.profileStateReady.set(true);
      });
  }

  private loadComments(reset: boolean): void {
    const page = reset ? 1 : this.commentsPage + 1;
    if (reset) {
      this.commentsLoading.set(true);
      this.commentsError.set('');
      this.commentsPageError.set('');
    } else {
      this.commentsLoadingMore.set(true);
      this.commentsPageError.set('');
    }
    this.discussion
      .list(this.handle, this.publicId, page)
      .pipe(
        finalize(() => {
          this.commentsLoading.set(false);
          this.commentsLoadingMore.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (result) => {
          if (reset) this.comments.set([]);
          this.mergeComments(result.comments);
          this.commentsTotal.set(result.total);
          this.commentsPage = result.page;
        },
        error: () => {
          const message = $localize`:@@commentsLoadError:Unable to load comments.`;
          if (reset) this.commentsError.set(message);
          else this.commentsPageError.set(message);
        },
      });
  }

  private mergeComments(incoming: PublicItemComment[]): void {
    this.comments.update((current) => {
      const byId = new Map(current.map((comment) => [comment.id, comment]));
      for (const comment of incoming) byId.set(comment.id, comment);
      return [...byId.values()].sort(
        (left, right) =>
          Date.parse(left.created_at) - Date.parse(right.created_at) ||
          left.id.localeCompare(right.id),
      );
    });
  }

  protected granularity(item: PublicItem): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }
}
