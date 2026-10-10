import { DatePipe } from '@angular/common';
import { Component, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';

import { CommunityPost } from '../core/community.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-community-post-card',
  styleUrl: './community-post-card.scss',
  templateUrl: './community-post-card.html',
})
export class CommunityPostCard {
  readonly post = input.required<CommunityPost>();
  readonly interactionsEnabled = input(true);
  readonly reactionRequested = output<void>();
  readonly saveRequested = output<void>();
  readonly reportRequested = output<void>();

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
}
