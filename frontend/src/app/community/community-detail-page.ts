import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { CommunityPost, CommunityService } from '../core/community.service';
import { CommunityPostCard } from './community-post-card';

@Component({
  imports: [CommunityPostCard, RouterLink],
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
  protected readonly error = signal('');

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
          next: (post) => this.post.set(post),
          error: (reason) => this.error.set(this.community.errorMessage(reason)),
        });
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
