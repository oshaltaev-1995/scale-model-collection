import { communityPreview } from '../core/community-preview';
import { PublicShowcaseImage } from '../public-collections/public-showcase-image';
import { DatePipe, Location } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  DestroyRef,
  HostListener,
  inject,
  OnInit,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  catchError,
  combineLatest,
  finalize,
  forkJoin,
  map,
  of,
  Subscription,
  switchMap,
  tap,
} from 'rxjs';

import { AuthService } from '../core/auth.service';
import { CommunityPost, CommunityService } from '../core/community.service';
import { conditionLabel } from '../core/condition-label';
import { FollowService, FollowState } from '../core/follow.service';
import { localizedCountNoun } from '../core/localized-count';
import { ExchangeService, PublicExchangeOffer } from '../core/exchange.service';
import { MessageAttempt } from '../core/message-attempt';
import { ConversationLookupResponse, MessagingService } from '../core/messaging.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import {
  ProfileReturnContext,
  SocialJourneyContextService,
} from '../core/social-journey-context.service';
import {
  PublicProfile,
  PublicProfileContent,
  PublicProfileItemSummary,
  PublicProfileService,
} from '../core/public-profile.service';
import { CataloguePreview } from '../ui/catalogue-preview';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { CommunityPostCard } from '../community/community-post-card';
import { CollectorDirectoryReturnLink } from '../ui/collector-directory-return-link';
import { FollowersReturnLink } from '../ui/followers-return-link';
import { SocialReturnLink } from '../ui/social-return-link';

import { SubjectReport } from '../ui/subject-report';

import { MessageComposer } from '../messages/message-composer';

type ProfilePanel = 'posts' | 'models' | 'exchange';

@Component({
  imports: [
    CataloguePreview,
    MessageComposer,
    SubjectReport,
    PublicShowcaseImage,
    CommunityPostCard,
    CollectorDirectoryReturnLink,
    DatePipe,
    DialogFocusDirective,
    ExchangeMessageDialog,
    FollowersReturnLink,
    SocialReturnLink,
    FormsModule,
    RouterLink,
  ],
  selector: 'app-public-profile-page',
  styleUrl: './public-profile-page.scss',
  templateUrl: './public-profile-page.html',
})
export class PublicProfilePage implements OnInit {
  private readonly profiles = inject(PublicProfileService);
  private readonly follows = inject(FollowService);
  private readonly community = inject(CommunityService);
  private readonly exchange = inject(ExchangeService);
  private readonly auth = inject(AuthService);
  private readonly messaging = inject(MessagingService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly returnContexts = inject(SocialJourneyContextService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly title = inject(Title);

  protected readonly preview = communityPreview;
  protected readonly conditionLabel = conditionLabel;
  protected readonly guestView = signal(false);
  private readonly selectedPanel = signal<ProfilePanel>('posts');
  protected readonly panel = computed<ProfilePanel>(() => {
    const selected = this.selectedPanel();
    if (selected === 'exchange' && this.capabilities.messagingExchangeEnabled()) return 'exchange';
    if (selected === 'models' || !this.capabilities.communityNetworkEnabled()) return 'models';
    return 'posts';
  });
  protected readonly profile = signal<PublicProfile | null>(null);
  protected readonly content = signal<PublicProfileContent | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly followState = signal<FollowState | null>(null);
  protected readonly followBusy = signal(false);
  protected readonly followError = signal('');
  protected readonly followStatus = signal('');
  protected readonly messageDialogOpen = signal(false);
  protected readonly messageOpening = signal(false);
  protected readonly messageSending = signal(false);
  protected readonly messageError = signal('');
  protected readonly messageLookup = signal<ConversationLookupResponse | null>(null);
  protected messageDraft = '';
  protected readonly messageAttempt = new MessageAttempt();
  private exchangeRequest?: Subscription;
  private requestGeneration = 0;

  protected collectionCountNoun(count: number): string {
    return localizedCountNoun(count, 'collection');
  }

  protected itemCountNoun(count: number): string {
    return localizedCountNoun(count, 'item');
  }
  private currentHandle = '';

  protected readonly exchangeOffers = signal<PublicExchangeOffer[]>([]);
  protected readonly exchangeTotal = signal(0);
  protected readonly exchangeCursor = signal<string | null>(null);
  protected readonly exchangeLoadingMore = signal(false);
  protected readonly exchangeError = signal('');
  protected readonly exchangePageError = signal('');
  protected readonly exchangeComposeOffer = signal<PublicExchangeOffer | null>(null);
  protected readonly profilePosts = signal<CommunityPost[]>([]);
  protected readonly postsCursor = signal<string | null>(null);
  protected readonly postsLoading = signal(false);
  protected readonly postsLoadingMore = signal(false);
  protected readonly postsError = signal('');
  protected readonly postInteractionPending = signal<string | null>(null);
  protected readonly viewerAuthenticated = signal(false);
  private postsRequest?: Subscription;
  private readonly postReturnKeys = new Map<string, string>();
  private messageReturnKey = '';
  private loadedPostCursors: string[] = [];
  private pendingReturn: ProfileReturnContext | null = null;
  private routeVisit = 0;
  private accountId = '';
  private requestedReturnKey = '';

  ngOnInit(): void {
    this.destroyRef.onDestroy(() => {
      this.requestGeneration += 1;
      this.routeVisit += 1;
      this.exchangeRequest?.unsubscribe();
      this.postsRequest?.unsubscribe();
    });
    combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        tap(([path, query]) => {
          this.routeVisit += 1;
          this.requestGeneration += 1;
          this.exchangeRequest?.unsubscribe();
          this.postsRequest?.unsubscribe();
          this.currentHandle = path.get('handle') ?? '';
          const state = this.location.getState() as {
            publicProfilePanel?: { handle: string; panel: string };
          } | null;
          const saved = state?.publicProfilePanel;
          const paginated = query.has('collectionsPage') || query.has('itemsPage');
          this.selectedPanel.set(
            saved?.handle === this.currentHandle &&
              (saved.panel === 'posts' || saved.panel === 'models' || saved.panel === 'exchange')
              ? saved.panel
              : paginated
                ? 'models'
                : 'posts',
          );
          this.loading.set(true);
          this.notFound.set(false);
          this.error.set('');
          this.resetExchange();
          this.profilePosts.set([]);
          this.postsCursor.set(null);
          this.postsError.set('');
          this.messageLookup.set(null);
          this.messageError.set('');
          this.messageOpening.set(false);
          this.messageSending.set(false);
          this.messageDialogOpen.set(false);
          this.messageDraft = '';
          this.messageAttempt.clear();
          this.messageReturnKey = '';
        }),
        switchMap(([path, query]) => {
          const handle = path.get('handle') ?? '';
          const collectionsPage = this.page(query.get('collectionsPage'));
          const itemsPage = this.page(query.get('itemsPage'));
          this.requestedReturnKey = query.get('socialReturn') ?? '';
          return this.auth.ensureInitialized().pipe(
            switchMap((account) => {
              this.guestView.set(this.preview && query.get('preview') === '1' && !!account);
              const user = this.guestView() ? null : account;
              this.viewerAuthenticated.set(Boolean(user));
              this.accountId = user?.id ?? '';
              return forkJoin({
                profile: this.profiles.getPublic(handle),
                content: this.profiles.getPublicContent(handle, collectionsPage, itemsPage),
                contact: (user
                  ? this.follows.state(handle).pipe(catchError(() => of(null)))
                  : of(null)
                ).pipe(
                  switchMap((followState) => {
                    if (
                      !followState ||
                      followState.reason === 'self' ||
                      !this.capabilities.messagingExchangeEnabled()
                    ) {
                      return of({ followState, messageLookup: null });
                    }
                    return this.messaging.findConversationWith(handle).pipe(
                      catchError(() => of(null)),
                      map((messageLookup) => ({ followState, messageLookup })),
                    );
                  }),
                ),
                exchange: this.exchange.listProfileOffers(handle).pipe(
                  catchError(() => {
                    this.exchangeError.set(this.exchange.publicErrorMessage());
                    return of(null);
                  }),
                ),
                communityEnabled: this.capabilities.loadCommunity(),
              });
            }),
            map((result) => ({ result, error: null as unknown })),
            catchError((error: unknown) => of({ result: null, error })),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: ({ result, error }) => {
          this.loading.set(false);
          if (result) {
            this.profile.set(result.profile);
            this.content.set(result.content);
            this.followState.set(result.contact.followState);
            this.messageLookup.set(result.contact.messageLookup);
            if (result.exchange) this.adoptExchangePage(result.exchange, false);
            const restored =
              this.requestedReturnKey &&
              this.accountId &&
              this.returnContexts.validKey(this.requestedReturnKey)
                ? this.returnContexts.read(this.requestedReturnKey, this.accountId)
                : null;
            this.pendingReturn =
              restored?.source === 'profile' && restored.handle === result.profile.handle
                ? restored
                : null;
            this.loadedPostCursors = [];
            if (result.communityEnabled) {
              this.loadProfilePosts(
                result.profile.handle,
                null,
                false,
                this.pendingReturn?.pageCursors ?? [],
              );
            } else {
              this.finishProfileReturn(this.requestGeneration, this.routeVisit, this.accountId);
            }
            this.title.setTitle(`${result.profile.display_name} — OMA VERSTAS`);
            return;
          }
          this.profile.set(null);
          this.content.set(null);
          this.followState.set(null);
          this.messageLookup.set(null);
          if (this.profiles.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected selectPanel(panel: ProfilePanel): void {
    this.selectedPanel.set(panel);
    // Keep the tab on this visit only, without adding a Back step or reloading the profile.
    this.location.replaceState(this.location.path(true), '', {
      ...(this.location.getState() as Record<string, unknown>),
      publicProfilePanel: { handle: this.currentHandle, panel },
    });
  }

  protected loadMoreExchange(): void {
    const cursor = this.exchangeCursor();
    if (!cursor || !this.currentHandle || this.exchangeLoadingMore()) return;
    const generation = this.requestGeneration;
    const handle = this.currentHandle;
    this.exchangeLoadingMore.set(true);
    this.exchangePageError.set('');
    this.exchangeRequest = this.exchange
      .listProfileOffers(handle, cursor)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.exchangeLoadingMore.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (page) => {
          if (generation === this.requestGeneration && handle === this.currentHandle) {
            this.adoptExchangePage(page, true);
          }
        },
        error: () => {
          if (generation === this.requestGeneration && handle === this.currentHandle) {
            this.exchangePageError.set(this.exchange.publicErrorMessage());
          }
        },
      });
  }

  protected exchangeIdentity(offer: PublicExchangeOffer): string {
    return [
      offer.item.catalogue.manufacturer,
      offer.item.catalogue.series,
      offer.item.catalogue.scale,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected exchangeImageIsPrototype(offer: PublicExchangeOffer): boolean {
    return offer.item.catalogue.primary_image?.content_kind === 'prototype_illustration';
  }

  protected mayProposeExchange(offer: PublicExchangeOffer): boolean {
    return (
      offer.proposal_state === 'available' &&
      Boolean(this.auth.user()) &&
      this.followState()?.reason !== 'self'
    );
  }

  protected openExchangeCompose(offer: PublicExchangeOffer): void {
    if (this.mayProposeExchange(offer)) this.exchangeComposeOffer.set(offer);
  }

  private resetExchange(): void {
    this.exchangeComposeOffer.set(null);
    this.exchangeOffers.set([]);
    this.exchangeTotal.set(0);
    this.exchangeCursor.set(null);
    this.exchangeLoadingMore.set(false);
    this.exchangeError.set('');
    this.exchangePageError.set('');
  }

  private adoptExchangePage(
    page: { items: PublicExchangeOffer[]; total: number; next_cursor: string | null },
    append: boolean,
  ): void {
    this.exchangeOffers.set(append ? [...this.exchangeOffers(), ...page.items] : page.items);
    this.exchangeTotal.set(page.total);
    this.exchangeCursor.set(page.next_cursor);
  }

  protected toggleFollow(): void {
    const profile = this.profile();
    const state = this.followState();
    if (!profile || !state?.may_follow || this.followBusy()) return;
    this.followBusy.set(true);
    this.followError.set('');
    this.followStatus.set('');
    const action = state.is_following
      ? this.follows.unfollow(profile.handle)
      : this.follows.follow(profile.handle);
    action.subscribe({
      next: (updated) => {
        this.followBusy.set(false);
        this.followState.set(updated);
        this.followStatus.set(
          updated.is_following
            ? $localize`:@@followSuccess:You are now following this collector.`
            : $localize`:@@unfollowSuccess:You are no longer following this collector.`,
        );
        this.loadProfilePosts(profile.handle, null, false);
      },
      error: (error: unknown) => {
        this.followBusy.set(false);
        this.followError.set(this.follows.errorMessage(error));
      },
    });
  }

  protected openMessageDialog(): void {
    const profile = this.profile();
    if (
      !profile ||
      !this.auth.user() ||
      !this.followState() ||
      this.followState()?.reason === 'self' ||
      this.messageOpening()
    )
      return;
    this.messageError.set('');
    this.messageOpening.set(true);
    const generation = this.requestGeneration;
    const handle = profile.handle;
    const accountId = this.accountId;
    this.messaging
      .findConversationWith(profile.handle)
      .pipe(
        finalize(() => {
          if (
            generation === this.requestGeneration &&
            handle === this.currentHandle &&
            accountId === this.accountId
          ) {
            this.messageOpening.set(false);
          }
        }),
      )
      .subscribe({
        next: (lookup) => {
          if (
            generation !== this.requestGeneration ||
            handle !== this.currentHandle ||
            accountId !== this.accountId
          )
            return;
          this.messageLookup.set(lookup);
          const { conversation } = lookup;
          if (conversation) {
            this.navigateToMessages(['/messages', conversation.id]);
            return;
          }
          if (!lookup.new_conversation_available) {
            this.messageError.set(this.messageUnavailableText(lookup.reason));
            return;
          }
          this.messageDialogOpen.set(true);
        },
        error: (error) => {
          if (
            generation === this.requestGeneration &&
            handle === this.currentHandle &&
            accountId === this.accountId
          ) {
            this.messageError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected messageActionAvailable(): boolean {
    const lookup = this.messageLookup();
    return Boolean(lookup?.conversation || lookup?.new_conversation_available);
  }

  protected messageActionLabel(): string {
    return this.messageLookup()?.conversation
      ? $localize`:@@messagesOpenConversationAction:Open conversation`
      : $localize`:@@messagesStartAction:Message`;
  }

  protected messageAvailabilityText(): string {
    const lookup = this.messageLookup();
    if (!lookup || this.messageActionAvailable()) return '';
    return this.messageUnavailableText(lookup.reason);
  }

  protected loadMorePosts(): void {
    const profile = this.profile();
    const cursor = this.postsCursor();
    if (!profile || !cursor || this.postsLoadingMore()) return;
    this.postsLoadingMore.set(true);
    this.loadProfilePosts(profile.handle, cursor, true);
  }

  protected postReturnQuery(post: CommunityPost): Record<string, string> | null {
    if (!this.accountId) return null;
    let key = this.postReturnKeys.get(post.id);
    if (!key) {
      key = this.returnContexts.createKey();
      this.postReturnKeys.set(post.id, key);
    }
    return { socialReturn: key };
  }

  protected rememberPostReturn(post: CommunityPost): void {
    const key = this.postReturnKeys.get(post.id);
    if (key) this.saveProfileReturn(key, post.id);
  }

  protected togglePostReaction(post: CommunityPost): void {
    if (!this.viewerAuthenticated() || this.postInteractionPending()) return;
    this.postInteractionPending.set(post.id);
    const operation = post.viewer_reacted
      ? this.community.unreact(post.id)
      : this.community.react(post.id);
    operation.pipe(finalize(() => this.postInteractionPending.set(null))).subscribe({
      next: (state) => this.patchProfilePost(post.id, state),
      error: (reason) => this.postsError.set(this.community.errorMessage(reason)),
    });
  }

  protected togglePostSave(post: CommunityPost): void {
    if (!this.viewerAuthenticated() || this.postInteractionPending()) return;
    this.postInteractionPending.set(post.id);
    const operation = post.viewer_saved
      ? this.community.unsave(post.id)
      : this.community.save(post.id);
    operation.pipe(finalize(() => this.postInteractionPending.set(null))).subscribe({
      next: (state) => this.patchProfilePost(post.id, { viewer_saved: state.viewer_saved }),
      error: (reason) => this.postsError.set(this.community.errorMessage(reason)),
    });
  }

  protected closeMessageDialog(): void {
    if (this.messageSending()) return;
    this.messageAttempt.dismissWarning();
    this.messageDialogOpen.set(false);
    this.messageError.set('');
  }

  protected startConversation(confirmed = false): void {
    const profile = this.profile();
    const body = this.messageDraft.trim();
    if (!profile || !body || body.length > 4000 || this.messageSending()) return;
    const clientMessageId = this.messageAttempt.begin(profile.handle, body, confirmed);
    if (!clientMessageId) return;
    this.messageSending.set(true);
    this.messageError.set('');
    const generation = this.requestGeneration;
    const handle = profile.handle;
    const accountId = this.accountId;
    this.messaging
      .startConversation(profile.handle, body, clientMessageId, undefined, confirmed)
      .pipe(
        finalize(() => {
          if (
            generation === this.requestGeneration &&
            handle === this.currentHandle &&
            accountId === this.accountId
          ) {
            this.messageSending.set(false);
          }
        }),
      )
      .subscribe({
        next: (result) => {
          if (
            generation !== this.requestGeneration ||
            handle !== this.currentHandle ||
            accountId !== this.accountId
          )
            return;
          this.messageAttempt.clear();
          this.messageDraft = '';
          this.messageDialogOpen.set(false);
          this.messaging.loadUnreadCount();
          this.navigateToMessages(['/messages', result.conversation.id]);
        },
        error: (error) => {
          if (
            generation === this.requestGeneration &&
            handle === this.currentHandle &&
            accountId === this.accountId
          ) {
            if (this.messageAttempt.warn(error, clientMessageId)) return;
            this.messageError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  @HostListener('document:keydown.escape')
  protected closeMessageDialogOnEscape(): void {
    if (this.messageDialogOpen()) this.closeMessageDialog();
  }

  protected initial(): string {
    return this.profile()?.display_name.trim().charAt(0).toLocaleUpperCase() || '•';
  }

  protected subtitle(item: PublicProfileItemSummary): string {
    return [item.model_manufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }

  protected isPrototype(item: PublicProfileItemSummary): boolean {
    return item.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  protected granularity(item: PublicProfileItemSummary): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  private messageUnavailableText(reason: ConversationLookupResponse['reason']): string {
    return reason === 'viewer_profile_required'
      ? $localize`:@@messagesViewerProfileRequired:Create and activate your public profile to start new conversations.`
      : $localize`:@@messagesNewConversationUnavailable:A new ordinary conversation is not available with this collector.`;
  }

  private page(value: string | null): number {
    const page = Number(value ?? '1');
    return Number.isInteger(page) && page > 0 ? page : 1;
  }

  private loadProfilePosts(
    handle: string,
    cursor: string | null,
    append: boolean,
    restoreCursors: readonly string[] = [],
  ): void {
    const generation = this.requestGeneration;
    const visit = this.routeVisit;
    const accountId = this.accountId;
    if (!append) {
      this.postsRequest?.unsubscribe();
      this.profilePosts.set([]);
      this.postsCursor.set(null);
      this.postsLoading.set(true);
      this.postsError.set('');
    }
    this.postsRequest = this.community
      .listAuthor(handle, cursor)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration && handle === this.currentHandle) {
            this.postsLoading.set(false);
            this.postsLoadingMore.set(false);
          }
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (page) => {
          if (
            generation !== this.requestGeneration ||
            handle !== this.currentHandle ||
            visit !== this.routeVisit ||
            accountId !== this.accountId
          )
            return;
          const visible = this.guestView()
            ? page.items.filter((post) => post.audience === 'public')
            : page.items;
          this.profilePosts.update((rows) => (append ? [...rows, ...visible] : visible));
          this.postsCursor.set(page.next_cursor);
          if (append && cursor && !this.loadedPostCursors.includes(cursor)) {
            this.loadedPostCursors.push(cursor);
          }
          const nextRestore = restoreCursors[0];
          if (nextRestore && page.next_cursor === nextRestore) {
            this.postsLoadingMore.set(true);
            this.loadProfilePosts(handle, nextRestore, true, restoreCursors.slice(1));
          } else {
            this.finishProfileReturn(generation, visit, accountId);
          }
        },
        error: (reason) => {
          if (generation === this.requestGeneration && handle === this.currentHandle) {
            if (
              reason instanceof HttpErrorResponse &&
              reason.status === 404 &&
              reason.error?.detail?.code === 'COMMUNITY_POST_NOT_FOUND'
            ) {
              // Access can change while paging. Never disclose a block or retain older posts.
              this.profilePosts.set([]);
              this.postsCursor.set(null);
              this.postsError.set('');
              this.loadedPostCursors = [];
            } else {
              this.postsError.set(this.community.errorMessage(reason));
            }
            this.finishProfileReturn(generation, visit, accountId);
          }
        },
      });
  }

  private saveProfileReturn(key: string, focusId: string): void {
    const profile = this.profile();
    if (!profile || !this.accountId) return;
    this.returnContexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      source: 'profile',
      handle: profile.handle,
      collectionsPage: this.content()?.collections_page ?? 1,
      itemsPage: this.content()?.items_page ?? 1,
      pageCursors: this.loadedPostCursors.slice(0, 5),
      scrollY: window.scrollY,
      focusId,
    });
    const origin = this.router.createUrlTree([], {
      relativeTo: this.route,
      queryParams: { socialReturn: key },
      queryParamsHandling: 'merge',
    });
    this.location.replaceState(this.router.serializeUrl(origin), '', this.location.getState());
  }

  private navigateToMessages(commands: string[]): void {
    if (!this.messageReturnKey) this.messageReturnKey = this.returnContexts.createKey();
    this.saveProfileReturn(this.messageReturnKey, 'message-action');
    void this.router.navigate(commands, {
      queryParams: this.accountId ? { socialReturn: this.messageReturnKey } : undefined,
    });
  }

  private finishProfileReturn(generation: number, visit: number, accountId: string): void {
    const context = this.pendingReturn;
    this.pendingReturn = null;
    if (!context) return;
    requestAnimationFrame(() => {
      if (
        generation !== this.requestGeneration ||
        visit !== this.routeVisit ||
        accountId !== this.accountId
      )
        return;
      const post = document.querySelector<HTMLElement>(
        `[data-profile-post="${CSS.escape(context.focusId)}"] .post-open-link`,
      );
      const target =
        post ??
        document.querySelector<HTMLElement>(`[data-social-focus="${CSS.escape(context.focusId)}"]`);
      if (target) {
        target.focus({ preventScroll: true });
        window.scrollTo({ top: context.scrollY, behavior: 'auto' });
      } else {
        document.querySelector<HTMLElement>('h1')?.focus();
      }
    });
  }

  private patchProfilePost(postId: string, patch: Partial<CommunityPost>): void {
    this.profilePosts.update((rows) =>
      rows.map((post) => (post.id === postId ? { ...post, ...patch } : post)),
    );
  }
}
