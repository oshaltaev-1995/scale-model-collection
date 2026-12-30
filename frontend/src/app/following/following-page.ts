import { PeopleNav } from '../ui/people-nav';
import { InfoDisclosure } from '../ui/info-disclosure';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, map, of, switchMap, tap } from 'rxjs';

import { FollowingEntry, FollowingPageResponse, FollowService } from '../core/follow.service';
import { localizedCountNoun } from '../core/localized-count';

@Component({
  imports: [PeopleNav, InfoDisclosure, RouterLink],
  selector: 'app-following-page',
  styleUrl: './following-page.scss',
  templateUrl: './following-page.html',
})
export class FollowingPage implements OnInit {
  private readonly follows = inject(FollowService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly result = signal<FollowingPageResponse | null>(null);
  protected readonly loading = signal(true);
  protected readonly removing = signal<string | null>(null);
  protected readonly error = signal('');
  protected readonly status = signal('');

  ngOnInit(): void {
    this.route.queryParamMap
      .pipe(
        map((query) => this.page(query.get('page'))),
        tap(() => this.loadStarted()),
        switchMap((page) =>
          this.follows.list(page).pipe(
            map((result) => ({ result, error: null as unknown })),
            catchError((error: unknown) => of({ result: null, error })),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ result, error }) => {
        this.loading.set(false);
        if (result) this.result.set(result);
        else this.error.set(this.follows.errorMessage(error));
      });
  }

  protected remove(entry: FollowingEntry): void {
    if (this.removing()) return;
    this.removing.set(entry.relationship_id);
    this.error.set('');
    this.status.set('');
    this.follows.removeRelationship(entry.relationship_id).subscribe({
      next: () => {
        this.removing.set(null);
        this.status.set($localize`:@@followingRemoved:The profile was removed from Following.`);
        this.reloadCurrentPage();
      },
      error: (error: unknown) => {
        this.removing.set(null);
        this.error.set(this.follows.errorMessage(error));
      },
    });
  }

  protected profileCountNoun(count: number): string {
    return localizedCountNoun(count, 'profile');
  }

  private reloadCurrentPage(): void {
    const current = this.result()?.page ?? 1;
    this.follows
      .list(current)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => this.result.set(result),
        error: (error: unknown) => this.error.set(this.follows.errorMessage(error)),
      });
  }

  private loadStarted(): void {
    this.loading.set(true);
    this.error.set('');
  }

  private page(value: string | null): number {
    const page = Number(value ?? '1');
    return Number.isInteger(page) && page > 0 ? page : 1;
  }
}
