import { DatePipe } from '@angular/common';
import {
  AfterViewInit,
  Component,
  ElementRef,
  inject,
  input,
  OnDestroy,
  output,
} from '@angular/core';
import { RouterLink } from '@angular/router';

import { CommunityPost } from '../core/community.service';
import { BookmarkIcon } from '../ui/bookmark-icon';
import { SubjectReport } from '../ui/subject-report';

@Component({
  imports: [BookmarkIcon, SubjectReport, DatePipe, RouterLink],
  selector: 'app-community-post-card',
  styleUrl: './community-post-card.scss',
  templateUrl: './community-post-card.html',
})
export class CommunityPostCard implements AfterViewInit, OnDestroy {
  private readonly host = inject(ElementRef<HTMLElement>);
  private observer?: IntersectionObserver;
  private impressionTimer?: ReturnType<typeof setTimeout>;
  private impressionSent = false;

  readonly post = input.required<CommunityPost>();
  readonly compactDate = input(false);
  readonly interactionsEnabled = input(true);
  readonly recommendationMode = input(false);
  readonly recommendationActionsPending = input(false);
  readonly impressionToken = input<string | null>(null);
  readonly detailQueryParams = input<Record<string, string> | null>(null);
  readonly authorQueryParams = input<Record<string, string> | null>(null);
  readonly reactionRequested = output<void>();
  readonly saveRequested = output<void>();
  readonly inlineReport = input(false);
  readonly reportRequested = output<void>();
  readonly impressionObserved = output<string>();
  readonly notInterestedRequested = output<void>();
  readonly hideRequested = output<void>();
  readonly suppressAuthorRequested = output<void>();
  readonly detailNavigation = output<void>();
  readonly authorNavigation = output<void>();

  ngAfterViewInit(): void {
    if (!this.recommendationMode() || !this.impressionToken() || !globalThis.IntersectionObserver) {
      return;
    }
    this.observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.some(
          (entry) => entry.isIntersecting && entry.intersectionRatio >= 0.5,
        );
        if (!visible) {
          this.cancelImpressionTimer();
          return;
        }
        if (this.impressionSent || this.impressionTimer) return;
        this.impressionTimer = setTimeout(() => {
          const token = this.impressionToken();
          if (token && !this.impressionSent) {
            this.impressionSent = true;
            this.impressionObserved.emit(token);
            this.observer?.disconnect();
          }
          this.impressionTimer = undefined;
        }, 1_000);
      },
      { threshold: [0.5] },
    );
    this.observer.observe(this.host.nativeElement);
  }

  ngOnDestroy(): void {
    this.cancelImpressionTimer();
    this.observer?.disconnect();
  }

  protected authorName(post: CommunityPost): string {
    return post.author.state === 'erased'
      ? $localize`:@@communityDeletedCollector:Deleted collector`
      : (post.author.display_name ?? '');
  }

  protected audienceLabel(post: CommunityPost): string {
    return post.audience === 'followers'
      ? $localize`:@@communityAudienceFollowers:Followers`
      : $localize`:@@communityAudiencePublic:Public`;
  }

  protected mediaStateLabel(state: 'processing' | 'ready' | 'failed'): string {
    if (state === 'processing') return $localize`:@@communityImageProcessing:Image processing`;
    if (state === 'failed') return $localize`:@@communityImageFailed:Image unavailable`;
    return '';
  }

  private cancelImpressionTimer(): void {
    if (this.impressionTimer) clearTimeout(this.impressionTimer);
    this.impressionTimer = undefined;
  }
}
