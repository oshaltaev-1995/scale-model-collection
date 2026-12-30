import { DraftAlert } from '../ui/draft-alert';
import { DatePipe } from '@angular/common';
import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, ParamMap, RouterLink } from '@angular/router';
import {
  catchError,
  combineLatest,
  distinctUntilChanged,
  finalize,
  forkJoin,
  map,
  Observable,
  of,
  Subscription,
  switchMap,
} from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  CommunityAbuseService,
  CommunityPostingRestrictionState,
} from '../core/community-abuse.service';
import { DiscussionReportReason, DiscussionReportService } from '../core/discussion-report.service';
import { DiscussionService, PublicItemComment, PublicItemThread } from '../core/discussion.service';
import { ExchangeService, PublicExchangeOffer } from '../core/exchange.service';
import { PublicCollectionService, PublicItem } from '../core/public-collection.service';
import { OwnerPublicProfile, PublicProfileService } from '../core/public-profile.service';
import { SavedContentService, SavedState } from '../core/saved-content.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import type { HistoricalDate } from '../core/collection.service';
import { catalogueViewerUrl } from '../ui/catalogue-preview';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';
import { ReportAction } from '../ui/report-action';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';
import { BookmarkIcon } from '../ui/bookmark-icon';
import { SavedReturnLink } from '../ui/saved-return-link';
import { SocialReturnLink } from '../ui/social-return-link';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { MentionText } from './mention-text';
import { PublicShowcaseImage } from './public-showcase-image';
import { showcasePreview } from './showcase-preview';

import { ReportTarget, SubjectReport } from '../ui/subject-report';

@Component({
  imports: [
    DraftAlert,
    SubjectReport,
    ReportAction,
    DatePipe,
    PhotoViewer,
    PublicShowcaseImage,
    RouterLink,
    MentionText,
    DialogFocusDirective,
    ExchangeMessageDialog,
    InfoDisclosure,
    BookmarkIcon,
    SavedReturnLink,
    SocialReturnLink,
  ],
  selector: 'app-public-item-page',
  styleUrl: './public-item-page.scss',
  templateUrl: './public-item-page.html',
})
export class PublicItemPage implements OnInit {
  private readonly api = inject(PublicCollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);
  private readonly auth = inject(AuthService);
  private readonly communityAbuse = inject(CommunityAbuseService);
  private readonly saved = inject(SavedContentService);
  private readonly discussion = inject(DiscussionService);
  private readonly exchange = inject(ExchangeService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly reports = inject(DiscussionReportService);
  private readonly profiles = inject(PublicProfileService);
  private readonly destroyRef = inject(DestroyRef);
  private handle = '';
  private publicId = '';
  private commentsPage = 0;
  private readonly replyPages = new Map<string, number>();
  private itemGeneration = 0;
  private exchangeRequest?: Subscription;

  protected readonly item = signal<PublicItem | null>(null);
  protected readonly preview = signal<string | null>(null);
  protected readonly previewPage = signal(1);
  protected readonly activePhoto = signal<string | null>(null);
  protected readonly unavailablePhotos = signal(new Set<string>());
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly savedState = signal<SavedState | null>(null);
  protected readonly savePending = signal(false);
  protected readonly saveMessage = signal('');
  protected readonly comments = signal<PublicItemThread[]>([]);
  protected readonly rootTotal = signal(0);
  protected readonly commentsTotal = signal(0);
  protected readonly commentsLoading = signal(false);
  protected readonly commentsLoadingMore = signal(false);
  protected readonly commentsError = signal('');
  protected readonly commentsPageError = signal('');
  protected readonly viewerAuthenticated = signal(false);
  protected readonly ownProfile = signal<OwnerPublicProfile | null>(null);
  protected readonly profileStateReady = signal(false);
  protected readonly postingRestriction = signal<CommunityPostingRestrictionState | null>(null);
  protected readonly commentBody = signal('');
  protected readonly commentPending = signal(false);
  protected readonly deletingCommentId = signal<string | null>(null);
  protected readonly commentMessage = signal('');
  protected readonly commentError = signal('');
  protected readonly replyError = signal('');
  protected readonly editError = signal('');
  protected readonly replyRootId = signal<string | null>(null);
  protected readonly replyBody = signal('');
  protected readonly replyPending = signal(false);
  protected readonly repliesLoadingRootId = signal<string | null>(null);
  protected readonly editCommentId = signal<string | null>(null);
  protected readonly editBody = signal('');
  protected readonly editPending = signal(false);
  protected readonly reportedCommentIds = signal<Set<string>>(new Set());
  protected readonly reportComment = signal<PublicItemComment | null>(null);
  protected readonly reportReason = signal<DiscussionReportReason | ''>('');
  protected readonly reportDetails = signal('');
  protected readonly reportPending = signal(false);
  protected readonly reportError = signal('');
  protected readonly reportStatus = signal('');
  protected readonly exchangeOffer = signal<PublicExchangeOffer | null>(null);
  protected readonly exchangeLoading = signal(false);
  protected readonly exchangeError = signal('');
  protected readonly exchangeComposeOffer = signal<PublicExchangeOffer | null>(null);
  protected readonly saveHint = computed(() =>
    this.savedState()?.viewer_saved
      ? $localize`:@@savedRemoveAction:Remove from bookmarks`
      : $localize`:@@savedAddAction:Add to bookmarks`,
  );
  protected readonly reportTargets = computed<ReportTarget[]>(() => {
    const item = this.item();
    if (
      !item ||
      item.can_report === false ||
      this.preview() ||
      !this.profileStateReady() ||
      !this.viewerAuthenticated() ||
      !this.capabilities.communityNetworkEnabled() ||
      this.ownProfile()?.handle === item.owner.handle
    )
      return [];

    const targets: ReportTarget[] = [];
    const offer = this.exchangeOffer();
    if (this.capabilities.messagingExchangeEnabled() && !this.exchangeLoading() && offer) {
      if (offer.proposal_state === 'self') return [];
      targets.push({ kind: 'offer', identity: offer.offer_id });
    }
    for (const photo of this.gallery(item)) {
      if (this.selectedImage(item, photo.id)) {
        targets.push({ kind: 'showcase_photo', identity: photo.id });
      }
    }
    return targets;
  });

  ngOnInit(): void {
    const routeParams = (this.route as unknown as { paramMap?: Observable<ParamMap> }).paramMap;
    const queryParams = (this.route as unknown as { queryParamMap?: Observable<ParamMap> })
      .queryParamMap;
    if (routeParams) {
      combineLatest([routeParams, queryParams ?? of(this.route.snapshot.queryParamMap)])
        .pipe(
          map(([params, query]) => {
            const collection = showcasePreview(query?.get('preview'));
            const page = Number(query?.get('page'));
            this.previewPage.set(Number.isSafeInteger(page) && page > 0 ? page : 1);
            return {
              handle: params.get('handle') ?? '',
              id: params.get('publicItemId') ?? '',
              collection,
            };
          }),
          distinctUntilChanged(
            (a, b) => a.handle === b.handle && a.id === b.id && a.collection === b.collection,
          ),
          takeUntilDestroyed(this.destroyRef),
        )
        .subscribe(({ handle, id, collection }) => {
          this.preview.set(collection);
          this.loadItem(handle, id);
        });
      return;
    }
    this.preview.set(showcasePreview(this.route.snapshot.queryParamMap?.get('preview')));
    this.loadItem(
      this.route.snapshot.paramMap.get('handle') ?? '',
      this.route.snapshot.paramMap.get('publicItemId') ?? '',
    );
  }

  protected gallery(item: PublicItem): PhotoViewerImage[] {
    const unavailable = this.unavailablePhotos();
    const selected = this.selectedPhotos(item)
      .filter((photo) => !unavailable.has(photo.url))
      .map((photo) => ({ id: photo.url, src: photo.url, alt: item.name }));
    if (item.selected_photo && !unavailable.has(item.selected_photo.url)) return selected;
    const catalogue = item.catalogue?.primary_image;
    if (!catalogue || unavailable.has(catalogue.url)) return selected;
    return [
      {
        id: catalogue.url,
        src: catalogueViewerUrl(catalogue),
        alt: catalogue.alt_text || item.name,
        caption: catalogue.attribution_required
          ? (catalogue.public_attribution ?? undefined)
          : undefined,
      },
      ...selected,
    ];
  }

  private selectedPhotos(item: PublicItem) {
    return item.selected_photos?.length
      ? item.selected_photos
      : item.selected_photo
        ? [item.selected_photo]
        : [];
  }

  protected selectedImage(item: PublicItem, url: string) {
    return this.selectedPhotos(item).find((photo) => photo.url === url) ?? null;
  }

  protected noteImageUnavailable(url: string): void {
    this.unavailablePhotos.update((previous) => new Set(previous).add(url));
  }

  protected productionLabel(value: HistoricalDate): string {
    if (value.display_text) return value.display_text;
    if (!value.start) return '';
    if (value.precision === 'year') return value.start.slice(0, 4);
    if (value.precision === 'month') return value.start.slice(0, 7);
    return value.end && value.end !== value.start ? value.start + '–' + value.end : value.start;
  }

  protected retryExchange(): void {
    this.loadExchangeOffer(this.handle, this.publicId, this.itemGeneration);
  }

  protected mayProposeExchange(offer: PublicExchangeOffer): boolean {
    return (
      offer.proposal_state === 'available' &&
      this.viewerAuthenticated() &&
      this.ownProfile()?.status === 'active' &&
      this.ownProfile()?.handle !== offer.collector.handle
    );
  }

  protected openExchangeCompose(offer: PublicExchangeOffer): void {
    if (this.mayProposeExchange(offer)) this.exchangeComposeOffer.set(offer);
  }

  private loadItem(handle: string, publicId: string): void {
    const generation = ++this.itemGeneration;
    this.exchangeRequest?.unsubscribe();
    this.handle = handle;
    this.publicId = publicId;
    this.item.set(null);
    this.activePhoto.set(null);
    this.unavailablePhotos.set(new Set());
    this.savedState.set(null);
    this.savePending.set(false);
    this.saveMessage.set('');
    this.profileStateReady.set(false);
    this.exchangeComposeOffer.set(null);
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set('');
    this.exchangeOffer.set(null);
    this.exchangeLoading.set(false);
    this.exchangeError.set('');
    this.api
      .getItem(handle, publicId)
      .pipe(
        finalize(() => {
          if (generation === this.itemGeneration) this.loading.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (item) => {
          if (generation !== this.itemGeneration) return;
          this.item.set(item);
          this.title.setTitle(`${item.name} — ${item.owner.display_name}`);
          if (!this.preview()) {
            this.loadSavedState(item, generation);
            this.loadCommentCapability();
            this.loadComments(true);
            this.loadExchangeOffer(handle, publicId, generation);
          }
        },
        error: (reason) => {
          if (generation !== this.itemGeneration) return;
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set($localize`:@@publicItemLoadError:This public item could not be loaded.`);
        },
      });
  }

  private loadExchangeOffer(handle: string, publicId: string, generation: number): void {
    this.exchangeRequest?.unsubscribe();
    this.exchangeLoading.set(true);
    this.exchangeError.set('');
    this.exchangeRequest = this.exchange
      .getPublicItemOffer(handle, publicId)
      .pipe(
        finalize(() => {
          if (generation === this.itemGeneration) this.exchangeLoading.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (offer) => {
          if (
            generation === this.itemGeneration &&
            handle === this.handle &&
            publicId === this.publicId
          ) {
            this.exchangeOffer.set(offer);
          }
        },
        error: () => {
          if (
            generation === this.itemGeneration &&
            handle === this.handle &&
            publicId === this.publicId
          ) {
            this.exchangeOffer.set(null);
            this.exchangeError.set(this.exchange.publicErrorMessage());
          }
        },
      });
  }

  protected canComment(): boolean {
    return this.ownProfile()?.status === 'active' && !this.postingRestriction()?.restricted;
  }

  protected canEdit(comment: PublicItemComment): boolean {
    return this.canManage(comment) && !this.postingRestriction()?.restricted;
  }

  protected canManage(comment: PublicItemComment): boolean {
    return this.ownProfile()?.handle === comment.author.handle;
  }

  protected canReport(comment: PublicItemComment): boolean {
    return (
      this.viewerAuthenticated() &&
      comment.can_report !== false &&
      !this.canManage(comment) &&
      !this.reportedCommentIds().has(comment.id)
    );
  }

  protected isReported(commentId: string): boolean {
    return this.reportedCommentIds().has(commentId);
  }

  protected hasMoreComments(): boolean {
    return this.comments().length < this.rootTotal();
  }

  protected updateCommentBody(event: Event): void {
    this.commentBody.set((event.target as HTMLTextAreaElement).value);
  }

  protected updateReplyBody(event: Event): void {
    this.replyError.set('');
    this.replyBody.set((event.target as HTMLTextAreaElement).value);
  }

  protected updateEditBody(event: Event): void {
    this.editError.set('');
    this.editBody.set((event.target as HTMLTextAreaElement).value);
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
    this.clearCommentFeedback();
    this.discussion
      .create(this.handle, this.publicId, body)
      .pipe(
        finalize(() => this.commentPending.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (comment) => {
          this.mergeThreads([{ ...comment, replies: [], reply_count: 0, has_more_replies: false }]);
          this.rootTotal.update((total) => total + 1);
          this.commentsTotal.update((total) => total + 1);
          this.commentBody.set('');
          this.commentMessage.set($localize`:@@commentPosted:Comment posted.`);
        },
        error: (reason: unknown) => this.commentError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected openReply(thread: PublicItemThread): void {
    if (thread.kind !== 'comment' || !this.canComment()) return;
    this.replyError.set('');
    this.replyRootId.set(this.replyRootId() === thread.id ? null : thread.id);
    this.replyBody.set('');
    this.clearCommentFeedback();
  }

  protected cancelReply(): void {
    this.replyRootId.set(null);
    this.replyBody.set('');
  }

  protected postReply(event: Event, rootId: string): void {
    event.preventDefault();
    const body = this.replyBody().trim();
    if (!body || !this.canComment() || this.replyPending()) return;
    this.replyError.set('');
    this.replyPending.set(true);
    this.clearCommentFeedback();
    this.discussion
      .reply(rootId, body)
      .pipe(
        finalize(() => this.replyPending.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (reply) => {
          this.updateThread(rootId, (thread) => ({
            ...thread,
            replies: this.mergeReplies(thread.replies, [reply]),
            reply_count: thread.reply_count + 1,
            has_more_replies:
              thread.has_more_replies || thread.replies.length + 1 < thread.reply_count + 1,
          }));
          this.commentsTotal.update((total) => total + 1);
          this.replyRootId.set(null);
          this.replyBody.set('');
          this.commentMessage.set($localize`:@@replyPosted:Reply posted.`);
        },
        error: (reason: unknown) => this.replyError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected loadMoreReplies(thread: PublicItemThread): void {
    if (!thread.has_more_replies || this.repliesLoadingRootId()) return;
    const page = (this.replyPages.get(thread.id) ?? 0) + 1;
    this.repliesLoadingRootId.set(thread.id);
    this.clearCommentFeedback();
    this.discussion
      .listReplies(thread.id, page)
      .pipe(
        finalize(() => this.repliesLoadingRootId.set(null)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (result) => {
          this.replyPages.set(thread.id, result.page);
          this.updateThread(thread.id, (current) => {
            const replies = this.mergeReplies(current.replies, result.replies);
            return {
              ...current,
              replies,
              reply_count: result.total,
              has_more_replies: replies.length < result.total,
            };
          });
          this.loadReportState();
        },
        error: () => this.commentError.set($localize`:@@repliesLoadError:Unable to load replies.`),
      });
  }

  protected startEdit(comment: PublicItemComment): void {
    if (!this.canEdit(comment)) return;
    this.editError.set('');
    this.editCommentId.set(comment.id);
    this.editBody.set(comment.body);
    this.cancelReply();
    this.clearCommentFeedback();
  }

  protected cancelEdit(): void {
    this.editCommentId.set(null);
    this.editBody.set('');
  }

  protected saveEdit(event: Event, comment: PublicItemComment): void {
    event.preventDefault();
    const body = this.editBody().trim();
    if (!body || !this.canEdit(comment) || this.editPending()) return;
    this.editError.set('');
    this.editPending.set(true);
    this.clearCommentFeedback();
    this.discussion
      .edit(comment.id, body)
      .pipe(
        finalize(() => this.editPending.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (updated) => {
          this.replaceComment(updated);
          this.cancelEdit();
          this.commentMessage.set($localize`:@@commentEdited:Comment updated.`);
        },
        error: (reason: unknown) => this.editError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected deleteComment(comment: PublicItemComment, rootId: string): void {
    if (!this.canManage(comment) || this.deletingCommentId()) return;
    this.deletingCommentId.set(comment.id);
    this.clearCommentFeedback();
    this.discussion
      .remove(comment.id)
      .pipe(
        finalize(() => this.deletingCommentId.set(null)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          this.removeProjectedComment(comment.id, rootId);
          this.commentsTotal.update((total) => Math.max(0, total - 1));
          this.commentMessage.set($localize`:@@commentDeleted:Comment deleted.`);
        },
        error: (reason: unknown) => this.commentError.set(this.discussion.errorMessage(reason)),
      });
  }

  protected openReport(comment: PublicItemComment): void {
    if (!this.canReport(comment)) return;
    this.reportComment.set(comment);
    this.reportReason.set('');
    this.reportDetails.set('');
    this.reportError.set('');
  }

  protected closeReport(): void {
    if (this.reportPending()) return;
    this.reportComment.set(null);
    this.reportError.set('');
  }

  protected updateReportReason(event: Event): void {
    this.reportReason.set((event.target as HTMLSelectElement).value as DiscussionReportReason | '');
    this.reportError.set('');
  }

  protected updateReportDetails(event: Event): void {
    this.reportDetails.set((event.target as HTMLTextAreaElement).value);
    this.reportError.set('');
  }

  protected submitReport(event: Event): void {
    event.preventDefault();
    const comment = this.reportComment();
    const reason = this.reportReason();
    const details = this.reportDetails().trim();
    if (!comment || !reason || this.reportPending()) return;
    if (reason === 'other' && !details) {
      this.reportError.set($localize`:@@reportOtherRequired:Tell us what the issue is.`);
      return;
    }
    this.reportPending.set(true);
    this.reportError.set('');
    this.reports
      .create(comment.id, reason, details || null)
      .pipe(
        finalize(() => this.reportPending.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          this.reportedCommentIds.update((current) => new Set([...current, comment.id]));
          this.reportComment.set(null);
          this.reportStatus.set($localize`:@@reportSubmitted:Report submitted.`);
        },
        error: (reason: unknown) => this.reportError.set(this.reports.errorMessage(reason)),
      });
  }

  protected toggleSaved(): void {
    const current = this.item();
    const state = this.savedState();
    if (!current || !state?.can_save || this.savePending()) return;
    this.savePending.set(true);
    this.saveMessage.set('');
    const generation = this.itemGeneration;
    const request: Observable<string | null> =
      state.viewer_saved && state.saved_id
        ? this.saved.remove(state.saved_id).pipe(map(() => null))
        : this.saved
            .saveItem(current.owner.handle, current.public_id)
            .pipe(map((result) => result.saved_id));
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (savedId) => {
        if (generation !== this.itemGeneration) return;
        this.savedState.set({
          can_save: true,
          viewer_saved: !state.viewer_saved,
          saved_id: savedId,
          reason: 'available',
        });
        this.savePending.set(false);
      },
      error: (reason: unknown) => {
        if (generation !== this.itemGeneration) return;
        this.saveMessage.set(this.saved.errorMessage(reason));
        this.savePending.set(false);
      },
    });
  }

  private loadSavedState(item: PublicItem, generation: number): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) =>
          user ? this.saved.itemState(item.owner.handle, item.public_id) : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (state) => {
          if (this.itemGeneration === generation) this.savedState.set(state);
        },
        error: () => {
          if (this.itemGeneration === generation) this.savedState.set(null);
        },
      });
  }

  private loadCommentCapability(): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) => {
          this.viewerAuthenticated.set(user !== null);
          return user
            ? forkJoin({
                profile: this.profiles.getOwn().pipe(catchError(() => of(null))),
                restriction: this.communityAbuse
                  .currentPostingRestriction()
                  .pipe(catchError(() => of({ restricted: false, expires_at: null }))),
              })
            : of({ profile: null, restriction: null });
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ profile, restriction }) => {
        this.ownProfile.set(profile);
        this.postingRestriction.set(restriction);
        this.profileStateReady.set(true);
        this.loadReportState();
      });
  }

  private loadComments(reset: boolean): void {
    const page = reset ? 1 : this.commentsPage + 1;
    if (reset) {
      this.commentsLoading.set(true);
      this.commentsError.set('');
      this.commentsPageError.set('');
      this.replyPages.clear();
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
          this.mergeThreads(result.comments);
          this.rootTotal.set(result.total);
          this.commentsTotal.set(result.comment_count);
          this.commentsPage = result.page;
          this.loadReportState();
        },
        error: () => {
          const message = $localize`:@@commentsLoadError:Unable to load comments.`;
          if (reset) this.commentsError.set(message);
          else this.commentsPageError.set(message);
        },
      });
  }

  private clearCommentFeedback(): void {
    this.commentError.set('');
    this.commentMessage.set('');
  }

  private loadReportState(): void {
    if (!this.viewerAuthenticated()) return;
    const commentIds = [
      ...new Set(
        this.comments().flatMap((thread) => [
          ...(thread.kind === 'comment' ? [thread.id] : []),
          ...thread.replies.map((reply) => reply.id),
        ]),
      ),
    ];
    if (!commentIds.length) return;
    const chunks: string[][] = [];
    for (let index = 0; index < commentIds.length; index += 50) {
      chunks.push(commentIds.slice(index, index + 50));
    }
    forkJoin(chunks.map((ids) => this.reports.state(ids)))
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (states) =>
          this.reportedCommentIds.set(
            new Set(states.flatMap((state) => state.reported_comment_ids)),
          ),
      });
  }

  private mergeThreads(incoming: PublicItemThread[]): void {
    this.comments.update((current) => {
      const byId = new Map(current.map((thread) => [thread.id, thread]));
      for (const thread of incoming) byId.set(thread.id, thread);
      return [...byId.values()];
    });
  }

  private mergeReplies(
    current: PublicItemComment[],
    incoming: PublicItemComment[],
  ): PublicItemComment[] {
    const byId = new Map(current.map((reply) => [reply.id, reply]));
    for (const reply of incoming) byId.set(reply.id, reply);
    return [...byId.values()].sort(
      (left, right) =>
        Date.parse(left.created_at) - Date.parse(right.created_at) ||
        left.id.localeCompare(right.id),
    );
  }

  private updateThread(
    rootId: string,
    transform: (thread: PublicItemThread) => PublicItemThread,
  ): void {
    this.comments.update((threads) =>
      threads.map((thread) => (thread.id === rootId ? transform(thread) : thread)),
    );
  }

  private replaceComment(updated: PublicItemComment): void {
    this.comments.update((threads) =>
      threads.map((thread) => {
        if (thread.id === updated.id && thread.kind === 'comment') {
          return { ...thread, ...updated };
        }
        return {
          ...thread,
          replies: thread.replies.map((reply) => (reply.id === updated.id ? updated : reply)),
        };
      }),
    );
  }

  private removeProjectedComment(commentId: string, rootId: string): void {
    this.comments.update((threads) => {
      const thread = threads.find((entry) => entry.id === rootId);
      if (!thread) return threads;
      if (commentId === rootId) {
        if (thread.reply_count === 0) {
          this.rootTotal.update((total) => Math.max(0, total - 1));
          return threads.filter((entry) => entry.id !== rootId);
        }
        return threads.map((entry) =>
          entry.id === rootId
            ? {
                kind: 'unavailable' as const,
                id: rootId,
                replies: entry.replies,
                reply_count: entry.reply_count,
                has_more_replies: entry.has_more_replies,
              }
            : entry,
        );
      }
      const replies = thread.replies.filter((reply) => reply.id !== commentId);
      const replyCount = Math.max(0, thread.reply_count - 1);
      if (thread.kind === 'unavailable' && replyCount === 0) {
        this.rootTotal.update((total) => Math.max(0, total - 1));
        return threads.filter((entry) => entry.id !== rootId);
      }
      return threads.map((entry) =>
        entry.id === rootId
          ? {
              ...entry,
              replies,
              reply_count: replyCount,
              has_more_replies: replies.length < replyCount,
            }
          : entry,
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

  protected conditionLabel(value: string): string {
    const labels: Record<string, string> = {
      mint: $localize`:@@conditionMint:Mint`,
      excellent: $localize`:@@conditionExcellent:Excellent`,
      good: $localize`:@@conditionGood:Good`,
      fair: $localize`:@@conditionFair:Fair`,
      poor: $localize`:@@conditionPoor:Poor`,
      damaged: $localize`:@@conditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      other: $localize`:@@conditionOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }
}
