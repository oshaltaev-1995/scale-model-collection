import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { DatePipe } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  CommunityComment,
  CommunityPost,
  CommunityReportReason,
  CommunityService,
} from '../core/community.service';
import { CommunityPostCard } from './community-post-card';

@Component({
  imports: [CommunityPostCard, DatePipe, FormsModule, RouterLink],
  selector: 'app-community-detail-page',
  styleUrl: './community-detail-page.scss',
  templateUrl: './community-detail-page.html',
})
export class CommunityDetailPage implements OnInit {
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
  protected readonly notice = signal('');
  protected commentBody = '';
  protected editBody = '';
  protected reportReason: CommunityReportReason = 'spam';
  protected reportDetails = '';

  ngOnInit(): void {
    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const postId = params.get('postId');
      this.post.set(null);
      this.error.set('');
      this.loading.set(true);
      if (!postId) {
        this.loading.set(false);
        this.error.set($localize`:@@communityPostUnavailable:This post is unavailable.`);
        return;
      }
      this.community
        .get(postId)
        .pipe(
          takeUntilDestroyed(this.destroyRef),
          finalize(() => this.loading.set(false)),
        )
        .subscribe({
          next: (post) => {
            this.post.set(post);
            this.loadComments(post.id, null, false);
          },
          error: (reason) => this.error.set(this.community.errorMessage(reason)),
        });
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
    this.interactionError.set('');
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
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected startEdit(comment: CommunityComment): void {
    this.editing.set(comment);
    this.editBody = comment.body ?? '';
  }

  protected submitEdit(): void {
    const comment = this.editing();
    const body = this.editBody.trim();
    if (!comment || !body || this.commentPending()) return;
    this.commentPending.set(true);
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
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
  }

  protected removeComment(comment: CommunityComment): void {
    if (!comment.is_owner || this.commentPending()) return;
    this.commentPending.set(true);
    this.community
      .removeComment(comment.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.commentPending.set(false)),
      )
      .subscribe({
        next: () => {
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
        finalize(() => this.commentsLoading.set(false)),
      )
      .subscribe({
        next: (page) => {
          this.comments.update((rows) => (append ? [...rows, ...page.items] : page.items));
          this.commentsCursor.set(page.next_cursor);
        },
        error: (reason) => this.interactionError.set(this.community.errorMessage(reason)),
      });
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
