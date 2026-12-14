import { DatePipe } from '@angular/common';
import { Component, DestroyRef, HostListener, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { combineLatest, finalize, Subscription } from 'rxjs';

import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';
import { AccountApiService, AccountDeletionStatus } from './account-api.service';

type AccountAction = 'confirm-email' | 'recover';

@Component({
  selector: 'app-account-action-page',
  imports: [DatePipe, RouterLink, EditorUnsavedChangesDialog],
  templateUrl: './account-action-page.html',
  styleUrl: './account-page.scss',
})
export class AccountActionPage implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly api = inject(AccountApiService);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  protected readonly leaveState = new EditorLeaveState();
  private readonly localeGuard = this.localeNavigation.register(() =>
    this.leaveState.request(this.submitting()),
  );
  private request?: Subscription;
  private token = '';
  protected readonly mode = signal<AccountAction>('confirm-email');
  protected readonly busy = signal(false);
  protected readonly submitting = signal(false);
  protected readonly error = signal('');
  protected readonly completed = signal(false);
  protected readonly status = signal<AccountDeletionStatus | null>(null);

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.localeGuard.destroy();
      this.leaveState.destroy();
      this.request?.unsubscribe();
      this.token = '';
    });
  }
  ngOnInit(): void {
    combineLatest([this.route.data, this.route.queryParamMap])
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(([data, query]) => {
        const mode: AccountAction = data['mode'] === 'recover' ? 'recover' : 'confirm-email';
        const token = query.get('token')?.trim() ?? '';
        if (!token && this.completed() && mode === this.mode()) return;
        if (token === this.token && mode === this.mode() && (this.busy() || this.status())) return;
        this.cancelLocaleDecision();
        this.request?.unsubscribe();
        this.mode.set(mode);
        this.token = token;
        this.completed.set(false);
        this.error.set('');
        this.status.set(null);
        this.busy.set(false);
        this.submitting.set(false);
        if (token.length < 20 || token.length > 512) {
          this.error.set(
            $localize`:@@accountActionLinkInvalid:This link is invalid or has already been used.`,
          );
          return;
        }
        if (mode === 'recover') this.loadStatus();
      });
  }
  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload() || !this.submitting()) return;
    event.preventDefault();
    event.returnValue = '';
  }
  private cancelLocaleDecision(): void {
    if (!this.leaveState.open()) return;
    this.leaveState.stay();
    this.localeNavigation.cancel();
  }
  protected loadStatus(): void {
    if (this.busy() || !this.validToken()) return;
    this.error.set('');
    this.busy.set(true);
    this.request = this.api
      .deletionStatus(this.token)
      .pipe(
        finalize(() => this.busy.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (status) => this.status.set(status),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }
  protected submit(): void {
    if (
      this.busy() ||
      this.completed() ||
      !this.validToken() ||
      (this.mode() === 'recover' && !this.status())
    )
      return;
    this.error.set('');
    this.busy.set(true);
    this.submitting.set(true);
    const request =
      this.mode() === 'recover'
        ? this.api.cancelDeletion(this.token)
        : this.api.confirmEmail(this.token);
    this.request = request
      .pipe(
        finalize(() => {
          this.busy.set(false);
          this.submitting.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          this.completed.set(true);
          this.token = '';
          this.cancelLocaleDecision();
          void this.router.navigate([], {
            relativeTo: this.route,
            queryParams: { token: null },
            queryParamsHandling: 'merge',
            replaceUrl: true,
          });
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }
  protected validToken(): boolean {
    return this.token.length >= 20 && this.token.length <= 512;
  }
}
