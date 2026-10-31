import { DatePipe } from '@angular/common';
import { Component, DestroyRef, HostListener, inject, OnInit, signal } from '@angular/core';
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
import { FollowService, FollowState } from '../core/follow.service';
import { ExchangeService, PublicExchangeOffer } from '../core/exchange.service';
import { ConversationLookupResponse, MessagingService } from '../core/messaging.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import {
  PublicProfile,
  PublicProfileContent,
  PublicProfileItemSummary,
  PublicProfileService,
} from '../core/public-profile.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { CommunityPostCard } from '../community/community-post-card';
import { CollectorDirectoryReturnLink } from '../ui/collector-directory-return-link';
import { FollowersReturnLink } from '../ui/followers-return-link';

@Component({
  imports: [
    CommunityPostCard,
    CollectorDirectoryReturnLink,
    DatePipe,
    DialogFocusDirective,
    ExchangeMessageDialog,
    FollowersReturnLink,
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
  private readonly destroyRef = inject(DestroyRef);
  private readonly title = inject(Title);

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
  private pendingClientMessageId: string | null = null;
  private exchangeRequest?: Subscription;
  private requestGeneration = 0;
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

  ngOnInit(): void {
    combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        tap(([path]) => {
          this.requestGeneration += 1;
          this.exchangeRequest?.unsubscribe();
          this.postsRequest?.unsubscribe();
          this.currentHandle = path.get('handle') ?? '';
          this.loading.set(true);
          this.notFound.set(false);
          this.error.set('');
          this.resetExchange();
          this.profilePosts.set([]);
          this.postsCursor.set(null);
          this.postsError.set('');
          this.messageLookup.set(null);
          this.messageError.set('');
        }),
        switchMap(([path, query]) => {
          const handle = path.get('handle') ?? '';
          const collectionsPage = this.page(query.get('collectionsPage'));
          const itemsPage = this.page(query.get('itemsPage'));
          return this.auth.ensureInitialized().pipe(
            switchMap((user) => {
              this.viewerAuthenticated.set(Boolean(user));
              return forkJoin({
                profile: this.profiles.getPublic(handle),
                content: this.profiles.getPublicContent(handle, collectionsPage, itemsPage),
                followState: user
                  ? this.follows.state(handle).pipe(catchError(() => of(null)))
                  : of(null),
                messageLookup:
                  user && this.capabilities.messagingExchangeEnabled()
                    ? this.messaging.findConversationWith(handle).pipe(catchError(() => of(null)))
                    : of(null),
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
            this.followState.set(result.followState);
            this.messageLookup.set(result.messageLookup);
            if (result.exchange) this.adoptExchangePage(result.exchange, false);
            if (result.communityEnabled) this.loadProfilePosts(result.profile.handle, null, false);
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
      this.followState()?.reason === 'self' ||
      this.messageOpening()
    )
      return;
    this.messageError.set('');
    this.messageOpening.set(true);
    this.messaging
      .findConversationWith(profile.handle)
      .pipe(finalize(() => this.messageOpening.set(false)))
      .subscribe({
        next: (lookup) => {
          this.messageLookup.set(lookup);
          const { conversation } = lookup;
          if (conversation) {
            void this.router.navigate(['/messages', conversation.id]);
            return;
          }
          if (!lookup.new_conversation_available) {
            this.messageError.set(this.messageUnavailableText(lookup.reason));
            return;
          }
          this.messageDialogOpen.set(true);
        },
        error: (error) => this.messageError.set(this.messaging.errorMessage(error)),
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
    this.messageDialogOpen.set(false);
    this.messageError.set('');
  }

  protected startConversation(): void {
    const profile = this.profile();
    const body = this.messageDraft.trim();
    if (!profile || !body || body.length > 4000 || this.messageSending()) return;
    const clientMessageId = this.pendingClientMessageId ?? crypto.randomUUID();
    this.pendingClientMessageId = clientMessageId;
    this.messageSending.set(true);
    this.messageError.set('');
    this.messaging
      .startConversation(profile.handle, body, clientMessageId)
      .pipe(finalize(() => this.messageSending.set(false)))
      .subscribe({
        next: (result) => {
          this.pendingClientMessageId = null;
          this.messageDraft = '';
          this.messageDialogOpen.set(false);
          this.messaging.loadUnreadCount();
          void this.router.navigate(['/messages', result.conversation.id]);
        },
        error: (error) => this.messageError.set(this.messaging.errorMessage(error)),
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

  private loadProfilePosts(handle: string, cursor: string | null, append: boolean): void {
    const generation = this.requestGeneration;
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
          if (generation !== this.requestGeneration || handle !== this.currentHandle) return;
          this.profilePosts.update((rows) => (append ? [...rows, ...page.items] : page.items));
          this.postsCursor.set(page.next_cursor);
        },
        error: (reason) => {
          if (generation === this.requestGeneration && handle === this.currentHandle) {
            this.postsError.set(this.community.errorMessage(reason));
          }
        },
      });
  }

  private patchProfilePost(postId: string, patch: Partial<CommunityPost>): void {
    this.profilePosts.update((rows) =>
      rows.map((post) => (post.id === postId ? { ...post, ...patch } : post)),
    );
  }
}
