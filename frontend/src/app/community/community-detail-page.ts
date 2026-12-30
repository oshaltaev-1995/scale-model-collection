import { DraftAlert } from '../ui/draft-alert';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { DatePipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  catchError,
  distinctUntilChanged,
  finalize,
  map,
  of,
  switchMap,
  tap,
  timer,
  Subscription,
} from 'rxjs';

import {
  CommunityComment,
  CommunityPost,
  CommunityReportReason,
  CommunityService,
} from '../core/community.service';
import { CommunityPostCard } from './community-post-card';
import { ReleaseFeatures } from '../core/release-features';
import { SavedReturnLink } from '../ui/saved-return-link';
import { SocialReturnLink } from '../ui/social-return-link';
import { ReportAction } from '../ui/report-action';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';

type DetailLoad = { post: CommunityPost; error: null } | { post: null; error: string };

@Component({
  imports: [
    DraftAlert,
    ReportAction,
    CommunityPostCard,
    DatePipe,
    FormsModule,
    RouterLink,
    SavedReturnLink,
    SocialReturnLink,
    DialogFocusDirective,
  ],
  selector: 'app-community-detail-page',
  styleUrl: './community-detail-page.scss',
  templateUrl: './community-detail-page.html',
})
export class CommunityDetailPage implements OnInit {
  protected readonly preview = inject(ReleaseFeatures).socialEnabled;
  private readonly community = inject(CommunityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly post = signal<CommunityPost | null>(null);
  protected readonly loading = signal(true);
  protected readonly deleting = signal(false);
  protected readonly interactionPending = signal(false);
  protected readonly comments = signal<CommunityComment[]>([]);
  protected readonly commentsCursor = signal<string | null>(null);
  protected readonly commentsLoading = signal(false);
  protected readonly commentPending = signal(false);
  protected readonly replyTo = signal<CommunityComment | null>(null);
  protected readonly editing = signal<CommunityComment | null>(null);
  protected readonly reportTarget = signal<{ kind: 'post' | 'comment'; id: string } | null>(null);
  protected readonly error = signal('');
  protected readonly interactionError = signal('');
  protected readonly commentError = signal('');
  protected readonly editError = signal('');
  protected readonly notice = signal('');
  protected commentBody = '';
  protected editBody = '';
  protected reportReason: CommunityReportReason = 'spam';
  protected reportDetails = '';
  private activePostId: string | null = null;

  ngOnInit(): void {
    this.route.paramMap
      .pipe(
        map((params) => params.get('postId')),
        distinctUntilChanged(),
        tap((postId) => this.beginPostLoad(postId)),
        switchMap((postId) => {
          if (!postId) {
            return of<DetailLoad>({
              post: null,
              error: $localize`:@@communityPostUnavailable:This post is unavailable.`,
            });
          }
          return this.community.get(postId).pipe(
            map((post): DetailLoad => ({ post, error: null })),
            catchError((reason: unknown) =>
              of<DetailLoad>({ post: null, error: this.community.errorMessage(reason) }),
            ),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((result) => {
        this.loading.set(false);
        if (result.post === null) {
          this.error.set(result.error);
          return;
        }
        this.post.set(result.post);
        this.watchImages(result.post);
        if (
          result.post &&
          !result.post.is_owner &&
          result.post.can_report !== false &&
          this.route.snapshot?.queryParamMap?.get('report') === '1'
        ) {
          this.openReport('post', result.post.id);
        }
        this.loadComments(result.post.id, null, false);
      });
  }

  protected toggleReaction(): void {
    const post = this.post();
    if (!post || this.interactionPending()) return;
    this.interactionPending.set(true);
    this.interactionError.set('');
    const request = post.viewer_reacted
      ? this.community.unreact(post.id)
      : this.community.react(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(false)),
      )
      .subscribe({
        next: (state) => this.post.update((current) => (current ? { ...current, ...state } : null)),
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected toggleSave(): void {
    const post = this.post();
    if (!post || this.interactionPending()) return;
    this.interactionPending.set(true);
    this.interactionError.set('');
    const request = post.viewer_saved
      ? this.community.unsave(post.id)
      : this.community.save(post.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(false)),
      )
      .subscribe({
        next: (state) =>
          this.post.update((current) =>
            current ? { ...current, viewer_saved: state.viewer_saved } : null,
          ),
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected submitComment(): void {
    const post = this.post();
    const body = this.commentBody.trim();
    if (!post || !body || this.commentPending()) return;
    this.commentPending.set(true);
    this.commentError.set('');
    this.community
      .createComment(post.id, body, this.replyTo()?.id ?? null)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.commentPending.set(false)),
      )
      .subscribe({
        next: (comment) => {
          this.comments.update((rows) => [comment, ...rows]);
          this.post.update((current) =>
            current ? { ...current, comment_count: current.comment_count + 1 } : null,
          );
          this.commentBody = '';
          this.replyTo.set(null);
        },
        error: (reason) => this.commentError.set(this.community.errorMessage(reason)),
      });
  }

  protected startEdit(comment: CommunityComment): void {
    this.editError.set('');
    this.editing.set(comment);
    this.editBody = comment.body ?? '';
  }

  protected submitEdit(): void {
    const comment = this.editing();
    const body = this.editBody.trim();
    if (!comment || !body || this.commentPending()) return;
    this.commentPending.set(true);
    this.editError.set('');
    this.community
      .updateComment(comment, body)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.commentPending.set(false)),
      )
      .subscribe({
        next: (updated) => {
          this.comments.update((rows) =>
            rows.map((row) => (row.id === updated.id ? updated : row)),
          );
          this.editing.set(null);
        },
        error: (reason) => this.editError.set(this.community.errorMessage(reason)),
      });
  }

  protected removeComment(comment: CommunityComment): void {
    if (!comment.is_owner || comment.state !== 'available' || this.commentPending()) return;
    this.commentPending.set(true);
    this.community
      .removeComment(comment.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.commentPending.set(false)),
      )
      .subscribe({
        next: () => {
          if (this.post()?.id !== comment.post_id) return;
          this.post.update((current) =>
            current ? { ...current, comment_count: Math.max(0, current.comment_count - 1) } : null,
          );
          if (this.editing()?.id === comment.id) this.editing.set(null);
          this.comments.update((rows) =>
            rows.map((row) =>
              row.id === comment.id ? { ...row, state: 'deleted', body: null } : row,
            ),
          );
        },
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected openReport(kind: 'post' | 'comment', id: string): void {
    this.reportTarget.set({ kind, id });
    this.reportReason = 'spam';
    this.reportDetails = '';
  }

  protected submitReport(): void {
    const target = this.reportTarget();
    if (!target || this.interactionPending()) return;
    this.interactionPending.set(true);
    const details = this.reportDetails.trim() || null;
    const request =
      target.kind === 'post'
        ? this.community.reportPost(target.id, this.reportReason, details)
        : this.community.reportComment(target.id, this.reportReason, details);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.interactionPending.set(false)),
      )
      .subscribe({
        next: () => {
          this.reportTarget.set(null);
          this.notice.set($localize`:@@communityReportReceived:Report received. Thank you.`);
        },
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected topLevelComments(): CommunityComment[] {
    return this.comments().filter((row) => row.parent_comment_id === null);
  }

  protected replies(parentId: string): CommunityComment[] {
    return this.comments().filter((row) => row.parent_comment_id === parentId);
  }

  protected commentAuthor(comment: CommunityComment): string {
    return comment.author.state === 'erased'
      ? $localize`:@@communityDeletedCollector:Deleted collector`
      : (comment.author.display_name ?? '');
  }

  protected commentState(comment: CommunityComment): string {
    return comment.state === 'moderation_removed'
      ? $localize`:@@communityCommentRemoved:Comment removed by moderation`
      : $localize`:@@communityCommentDeleted:Comment deleted`;
  }

  protected loadMoreComments(): void {
    const post = this.post();
    const cursor = this.commentsCursor();
    if (post && cursor) this.loadComments(post.id, cursor, true);
  }

  private loadComments(postId: string, cursor: string | null, append: boolean): void {
    this.commentsLoading.set(true);
    this.community
      .listComments(postId, cursor)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (this.activePostId === postId) this.commentsLoading.set(false);
        }),
      )
      .subscribe({
        next: (page) => {
          if (this.activePostId !== postId) return;
          this.comments.update((rows) => (append ? [...rows, ...page.items] : page.items));
          this.commentsCursor.set(page.next_cursor);
        },
        error: (reason) => {
          if (this.activePostId === postId) {
            this.interactionError.set(this.community.errorMessage(reason));
          }
        },
      });
  }

  private imageRefresh?: Subscription;

  private watchImages(post: CommunityPost, attempt = 0): void {
    if (attempt >= 8 || !post.media.some((m) => m.state === 'processing')) return;
    this.imageRefresh = timer(Math.min(1500 * 2 ** attempt, 12000))
      .pipe(
        switchMap(() => this.community.get(post.id)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (updated) => {
          if (this.post()?.id !== updated.id) return;
          // Don't undo a concurrent save, reaction or comment while waiting for the photos.
          this.post.update((current) => (current ? { ...current, media: updated.media } : null));
          this.watchImages(updated, attempt + 1);
        },
        error: () => {
          /* A new visit can retry after a transient failure. */
        },
      });
  }

  private beginPostLoad(postId: string | null): void {
    this.imageRefresh?.unsubscribe();
    this.activePostId = postId;
    this.post.set(null);
    this.comments.set([]);
    this.commentsCursor.set(null);
    this.commentsLoading.set(false);
    this.replyTo.set(null);
    this.editing.set(null);
    this.reportTarget.set(null);
    this.error.set('');
    this.interactionError.set('');
    this.notice.set('');
    this.commentError.set('');
    this.editError.set('');
    this.loading.set(true);
  }

  protected remove(): void {
    const post = this.post();
    if (!post?.is_owner || this.deleting()) return;
    if (
      !globalThis.confirm(
        $localize`:@@communityDeleteConfirm:Delete this post? Its text and images will be removed.`,
      )
    )
      return;
    this.deleting.set(true);
    this.community
      .remove(post.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.deleting.set(false)),
      )
      .subscribe({
        next: () => void this.router.navigate(['/community']),
        error: (reason) => this.error.set(this.community.errorMessage(reason)),
      });
  }
}
