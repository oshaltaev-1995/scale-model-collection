import { DatePipe, JsonPipe } from '@angular/common';
import {
  Component,
  computed,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, forkJoin, of, switchMap, tap } from 'rxjs';

import {
  AdminAuditEvent,
  AdminAuditPage,
  AdminInvitation,
  AdminService,
  AdminUser,
  AdminUserPage,
} from '../core/admin.service';
import { AuthService } from '../core/auth.service';
import { ReleaseFeatures } from '../core/release-features';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [
    DatePipe,
    FormsModule,
    InfoDisclosure,
    JsonPipe,
    RouterLink,
    EditorUnsavedChangesDialog,
  ],
  selector: 'app-admin-page',
  styleUrl: './admin-page.scss',
  templateUrl: './admin-page.html',
})
export class AdminPage implements OnInit, OnDestroy {
  private readonly admin = inject(AdminService);
  protected readonly registration = signal({ inviteOnly: false, participation: false });
  protected readonly auth = inject(AuthService);
  protected readonly release = inject(ReleaseFeatures);
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  protected readonly leaveState = new EditorLeaveState();
  private readonly localeGuard = this.localeNavigation.register(() =>
    this.leaveState.request(this.hasPendingChanges()),
  );
  private readonly roleBaselines = new Map<string, ReturnType<AdminPage['roleSnapshot']>>();
  protected readonly users = signal<AdminUser[]>([]);
  protected readonly invitations = signal<AdminInvitation[]>([]);
  protected readonly auditEvents = signal<AdminAuditEvent[]>([]);
  protected readonly loading = signal(true);
  protected readonly pendingUserId = signal<string | null>(null);
  protected readonly pendingInvitationId = signal<string | null>(null);
  protected readonly busy = computed(() =>
    Boolean(this.pendingUserId() || this.pendingInvitationId()),
  );
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly userTotal = signal(0);
  protected readonly userPage = signal(1);
  private readonly userPageSize = signal(25);
  protected readonly userPageCount = computed(() =>
    Math.max(1, Math.ceil(this.userTotal() / this.userPageSize())),
  );
  private appliedSearch = '';
  protected readonly invitationTotal = signal(0);
  protected readonly auditTotal = signal(0);
  protected readonly showAllAudit = signal(false);
  protected readonly auditLoading = signal(false);
  protected readonly auditPage = signal(1);
  private readonly auditPageSize = signal(25);
  protected readonly auditPageCount = computed(() =>
    Math.max(1, Math.ceil(this.auditTotal() / this.auditPageSize())),
  );
  protected readonly visibleAuditEvents = computed(() =>
    this.showAllAudit() ? this.auditEvents() : this.auditEvents().slice(0, 3),
  );
  protected search = '';
  protected invitationEmail = '';

  ngOnInit(): void {
    this.loadAll();
  }

  ngOnDestroy(): void {
    this.leaveState.destroy();
    this.localeGuard.destroy();
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload() || !this.hasPendingChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  canDeactivate(): boolean | Promise<boolean> {
    return this.leaveState.request(this.hasPendingChanges());
  }

  private hasPendingChanges(): boolean {
    return this.busy() || Boolean(this.invitationEmail.trim()) || this.hasRoleDrafts();
  }

  private hasRoleDrafts(): boolean {
    return this.users().some((user) => this.rolesChanged(user));
  }

  protected rolesChanged(user: AdminUser): boolean {
    return Object.keys(this.roleChanges(user)).length !== 0;
  }

  private roleSnapshot(user: AdminUser) {
    return {
      is_site_admin: Boolean(user.is_site_admin),
      closed_alpha_participant: user.closed_alpha_participant,
    };
  }

  private roleChanges(user: AdminUser) {
    const baseline = this.roleBaselines.get(user.id);
    const current = this.roleSnapshot(user);
    // A concurrent edit to a different role must survive this partial update.
    const changes: Partial<typeof current> = {};
    if (!baseline) return changes;
    for (const role of Object.keys(current) as (keyof typeof current)[]) {
      if (role === 'closed_alpha_participant' && !this.registration().participation) continue;
      if (role === 'is_site_admin' && !this.auth.user()?.is_owner_admin) continue;
      if (current[role] !== baseline[role]) changes[role] = current[role];
    }
    return changes;
  }

  private applyUsers(page: AdminUserPage, query: string): void {
    this.appliedSearch = query;
    this.userTotal.set(page.total);
    this.userPage.set(page.page);
    this.userPageSize.set(page.page_size);
    const users = page.users;
    this.users.set(users);
    this.roleBaselines.clear();
    for (const user of users) this.roleBaselines.set(user.id, this.roleSnapshot(user));
  }

  protected loadAll(): void {
    this.loading.set(true);
    this.error.set('');
    forkJoin({
      users: this.admin.listUsers(this.search),
      invitations: this.admin.registrationControls().pipe(
        tap((settings) => this.registration.set(settings)),
        switchMap((settings) =>
          settings.inviteOnly ? this.admin.listInvitations() : of({ invitations: [], total: 0 }),
        ),
      ),
      audit: this.admin.listAudit(),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: ({ users, invitations, audit }) => {
          this.applyUsers(users, this.search);
          this.invitations.set(invitations.invitations);
          this.invitationTotal.set(invitations.total);
          this.applyAuditPage(audit);
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected async findUsers(page = 1, query = this.search.trim()): Promise<void> {
    if (this.loading() || this.busy() || page < 1 || page > this.userPageCount()) return;
    if (this.hasRoleDrafts() && !(await this.leaveState.request(true))) return;
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.admin
      .listUsers(query, page)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.applyUsers(result, query);
          this.search = query;
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  protected changeUserPage(page: number): void {
    void this.findUsers(page, this.appliedSearch);
  }

  protected siteAdminGranted(user: AdminUser): boolean {
    return this.roleBaselines.get(user.id)?.is_site_admin === true;
  }

  protected accountProtected(user: AdminUser): boolean {
    const actor = this.auth.user();
    return (
      !actor ||
      user.is_owner_admin ||
      user.id === actor.id ||
      (!!user.is_site_admin && !actor.is_owner_admin)
    );
  }

  protected saveRoles(user: AdminUser): void {
    if (this.busy() || this.accountProtected(user)) return;
    const submittedRoles = this.roleSnapshot(user);
    const changes = this.roleChanges(user);
    if (!Object.keys(changes).length) return;
    if (
      changes.is_site_admin !== undefined &&
      !globalThis.confirm(
        changes.is_site_admin
          ? $localize`:@@siteGrant:Give ${user.email} access to the catalogue and user accounts?`
          : $localize`:@@siteRevoke:Remove site administrator access for ${user.email}?`,
      )
    )
      return;
    this.pendingUserId.set(user.id);
    this.error.set('');
    this.notice.set('');
    this.admin
      .updateRoles(user.id, changes)
      .pipe(finalize(() => this.pendingUserId.set(null)))
      .subscribe({
        next: () => {
          this.roleBaselines.set(user.id, submittedRoles);
          this.notice.set($localize`:@@adminRolesSaved:Capabilities were saved and audited.`);
          this.refreshAudit();
        },
        error: (error) => {
          this.error.set(this.admin.errorMessage(error));
        },
      });
  }

  protected toggleStatus(user: AdminUser): void {
    if (this.busy() || this.rolesChanged(user) || this.accountProtected(user)) return;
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
          if (this.invitationEmail.trim() === email) this.invitationEmail = '';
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

  protected acceptedAccountEmail(invitation: AdminInvitation): string | null {
    if (invitation.state !== 'accepted' || !invitation.accepted_user_id) return null;
    return (
      this.users().find(
        (user) => user.id === invitation.accepted_user_id && user.deleted_at === null,
      )?.email || null
    );
  }

  protected auditLabel(action: string): string {
    switch (action) {
      case 'owner_admin.delegated_roles_updated':
        return $localize`:@@adminAuditRolesUpdated:Capabilities updated`;
      case 'owner_admin.user_status_updated':
        return $localize`:@@adminAuditAccessUpdated:Account access updated`;
      case 'owner_admin.invitation_granted':
      case 'operator.closed_alpha.invitation_granted':
        return $localize`:@@adminAuditInvitationGranted:Invitation created`;
      case 'owner_admin.invitation_revoked':
      case 'operator.closed_alpha.invitation_revoked':
        return $localize`:@@adminAuditInvitationRevoked:Invitation revoked`;
      default:
        if (action.startsWith('operator.role.')) {
          if (action.endsWith('_granted')) return $localize`:@@adminAuditRoleGranted:Role granted`;
          if (action.endsWith('_revoked')) return $localize`:@@adminAuditRoleRevoked:Role revoked`;
        }
        return $localize`:@@adminAuditUnknownAction:Administrative action`;
    }
  }

  protected toggleAudit(): void {
    if (this.showAllAudit() && this.auditPage() > 1) {
      this.loadAuditPage(1, false);
    } else {
      this.showAllAudit.update((show) => !show);
    }
  }

  protected loadAuditPage(page: number, showAll = this.showAllAudit()): void {
    if (this.auditLoading() || page < 1 || page > this.auditPageCount()) return;
    this.auditLoading.set(true);
    this.admin
      .listAudit(page)
      .pipe(finalize(() => this.auditLoading.set(false)))
      .subscribe({
        next: (response) => {
          this.applyAuditPage(response);
          this.showAllAudit.set(showAll);
        },
        error: (error) => this.error.set(this.admin.errorMessage(error)),
      });
  }

  private replaceUser(updated: AdminUser): void {
    this.roleBaselines.set(updated.id, this.roleSnapshot(updated));
    this.users.update((rows) => rows.map((row) => (row.id === updated.id ? updated : row)));
  }

  private refreshAudit(): void {
    this.loadAuditPage(1);
  }

  private applyAuditPage(page: AdminAuditPage): void {
    this.auditEvents.set(page.events);
    this.auditTotal.set(page.total);
    this.auditPage.set(page.page);
    this.auditPageSize.set(page.page_size);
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
