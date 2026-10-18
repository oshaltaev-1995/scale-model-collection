import { DatePipe, JsonPipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, forkJoin } from 'rxjs';

import { AdminAuditEvent, AdminInvitation, AdminService, AdminUser } from '../core/admin.service';
import { AuthService } from '../core/auth.service';

@Component({
  imports: [DatePipe, FormsModule, JsonPipe, RouterLink],
  selector: 'app-admin-page',
  styleUrl: './admin-page.scss',
  templateUrl: './admin-page.html',
})
export class AdminPage implements OnInit {
  private readonly admin = inject(AdminService);
  protected readonly auth = inject(AuthService);
  protected readonly users = signal<AdminUser[]>([]);
  protected readonly invitations = signal<AdminInvitation[]>([]);
  protected readonly auditEvents = signal<AdminAuditEvent[]>([]);
  protected readonly loading = signal(true);
  protected readonly pendingUserId = signal<string | null>(null);
  protected readonly pendingInvitationId = signal<string | null>(null);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly userTotal = signal(0);
  protected readonly invitationTotal = signal(0);
  protected readonly auditTotal = signal(0);
  protected search = '';
  protected invitationEmail = '';

  ngOnInit(): void {
    this.loadAll();
  }

  protected loadAll(): void {
    this.loading.set(true);
    this.error.set('');
    forkJoin({
      users: this.admin.listUsers(this.search),
      invitations: this.admin.listInvitations(),
      audit: this.admin.listAudit(),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: ({ users, invitations, audit }) => {
          this.users.set(users.users);
          this.userTotal.set(users.total);
          this.invitations.set(invitations.invitations);
          this.invitationTotal.set(invitations.total);
          this.auditEvents.set(audit.events);
          this.auditTotal.set(audit.total);
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected findUsers(): void {
    this.loading.set(true);
    this.error.set('');
    this.admin
      .listUsers(this.search)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (page) => {
          this.users.set(page.users);
          this.userTotal.set(page.total);
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected saveRoles(user: AdminUser): void {
    if (user.is_owner_admin || user.id === this.auth.user()?.id) return;
    this.pendingUserId.set(user.id);
    this.error.set('');
    this.notice.set('');
    this.admin
      .updateRoles(user.id, {
        closed_alpha_participant: user.closed_alpha_participant,
        is_catalogue_reviewer: user.is_catalogue_reviewer,
        is_community_moderator: user.is_community_moderator,
      })
      .pipe(finalize(() => this.pendingUserId.set(null)))
      .subscribe({
        next: () => {
          this.notice.set($localize`:@@adminRolesSaved:Capabilities were saved and audited.`);
          this.refreshAudit();
        },
        error: (error) => {
          this.error.set(this.admin.errorMessage(error));
          this.findUsers();
        },
      });
  }

  protected toggleStatus(user: AdminUser): void {
    if (user.is_owner_admin || user.id === this.auth.user()?.id) return;
    const next = user.status === 'disabled' ? 'active' : 'disabled';
    const message =
      next === 'disabled'
        ? $localize`:@@adminDisableConfirmation:Disable this account and revoke all active sessions?`
        : $localize`:@@adminEnableConfirmation:Restore access for this verified account?`;
    if (!globalThis.confirm(message)) return;
    this.pendingUserId.set(user.id);
    this.error.set('');
    this.notice.set('');
    this.admin
      .updateStatus(user.id, next)
      .pipe(finalize(() => this.pendingUserId.set(null)))
      .subscribe({
        next: (updated) => {
          this.replaceUser(updated);
          this.notice.set($localize`:@@adminStatusSaved:Account access was updated and audited.`);
          this.refreshAudit();
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected createInvitation(): void {
    const email = this.invitationEmail.trim();
    if (!email) return;
    this.pendingInvitationId.set('new');
    this.error.set('');
    this.notice.set('');
    this.admin
      .createInvitation(email)
      .pipe(finalize(() => this.pendingInvitationId.set(null)))
      .subscribe({
        next: () => {
          this.invitationEmail = '';
          this.notice.set($localize`:@@adminInvitationCreated:The invitation is active.`);
          this.refreshInvitations();
          this.refreshAudit();
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected revokeInvitation(invitation: AdminInvitation): void {
    if (invitation.state !== 'active') return;
    if (
      !globalThis.confirm(
        $localize`:@@adminRevokeInvitationConfirmation:Revoke this unused invitation?`,
      )
    )
      return;
    this.pendingInvitationId.set(invitation.id);
    this.error.set('');
    this.notice.set('');
    this.admin
      .revokeInvitation(invitation.id)
      .pipe(finalize(() => this.pendingInvitationId.set(null)))
      .subscribe({
        next: (updated) => {
          this.invitations.update((rows) =>
            rows.map((row) => (row.id === updated.id ? updated : row)),
          );
          this.notice.set($localize`:@@adminInvitationRevoked:The invitation was revoked.`);
          this.refreshAudit();
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected statusLabel(status: AdminUser['status']): string {
    const labels = {
      active: $localize`:@@adminStatusActive:Active`,
      disabled: $localize`:@@adminStatusDisabled:Disabled`,
      pending_verification: $localize`:@@adminStatusPending:Pending verification`,
    };
    return labels[status];
  }

  protected invitationStateLabel(state: AdminInvitation['state']): string {
    const labels = {
      active: $localize`:@@adminInvitationActive:Active`,
      accepted: $localize`:@@adminInvitationAccepted:Accepted`,
      revoked: $localize`:@@adminInvitationRevokedState:Revoked`,
    };
    return labels[state];
  }

  private replaceUser(updated: AdminUser): void {
    this.users.update((rows) => rows.map((row) => (row.id === updated.id ? updated : row)));
  }

  private refreshAudit(): void {
    this.admin.listAudit().subscribe({
      next: (page) => {
        this.auditEvents.set(page.events);
        this.auditTotal.set(page.total);
      },
    });
  }

  private refreshInvitations(): void {
    this.admin.listInvitations().subscribe({
      next: (page) => {
        this.invitations.set(page.invitations);
        this.invitationTotal.set(page.total);
      },
      error: (error) => this.error.set(this.admin.errorMessage(error)),
    });
  }
}
