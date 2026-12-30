import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { catchError, map, Observable, of } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';

export interface AdminUser {
  id: string;
  email: string;
  status: 'pending_verification' | 'active' | 'disabled';
  email_verified_at: string | null;
  is_owner_admin: boolean;
  is_site_admin?: boolean;
  closed_alpha_participant: boolean;
  created_at: string;
  deleted_at: string | null;
}

export interface AdminUserPage {
  users: AdminUser[];
  page: number;
  page_size: number;
  total: number;
}

export interface DelegatedRoles {
  is_site_admin?: boolean;
  user_id: string;
  closed_alpha_participant: boolean;
}

export interface AdminInvitation {
  id: string;
  state: 'active' | 'accepted' | 'revoked';
  accepted_user_id: string | null;
  accepted_at: string | null;
  revoked_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminInvitationPage {
  invitations: AdminInvitation[];
  page: number;
  page_size: number;
  total: number;
}

export interface AdminAuditEvent {
  id: string;
  actor_user_id: string | null;
  target_user_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AdminAuditPage {
  events: AdminAuditEvent[];
  page: number;
  page_size: number;
  total: number;
}

@Injectable({ providedIn: 'root' })
export class AdminService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  registrationControls() {
    return this.http
      .get<{ registration_invite_only: boolean; closed_alpha_enforced?: boolean }>(
        `${this.apiBase}/legal/configuration`,
      )
      .pipe(
        map((settings) => ({
          inviteOnly: settings.registration_invite_only,
          // Older deployments do not publish their community access setting.
          participation: settings.closed_alpha_enforced ?? true,
        })),
        catchError(() => of({ inviteOnly: false, participation: false })),
      );
  }

  listUsers(q = '', page = 1, pageSize = 25): Observable<AdminUserPage> {
    let params = new HttpParams().set('page', page).set('page_size', pageSize);
    if (q.trim()) params = params.set('q', q.trim());
    return this.http.get<AdminUserPage>(`${this.apiBase}/admin/users`, { params });
  }

  updateRoles(
    userId: string,
    roles: Partial<Omit<DelegatedRoles, 'user_id'>>,
  ): Observable<DelegatedRoles> {
    return this.http.patch<DelegatedRoles>(
      `${this.apiBase}/admin/users/${encodeURIComponent(userId)}/roles`,
      roles,
    );
  }

  updateStatus(userId: string, status: 'active' | 'disabled'): Observable<AdminUser> {
    return this.http.patch<AdminUser>(
      `${this.apiBase}/admin/users/${encodeURIComponent(userId)}/status`,
      { status },
    );
  }

  listInvitations(page = 1): Observable<AdminInvitationPage> {
    return this.http.get<AdminInvitationPage>(`${this.apiBase}/admin/invitations`, {
      params: new HttpParams().set('page', page).set('page_size', 10),
    });
  }

  createInvitation(email: string): Observable<AdminInvitation> {
    return this.http.post<AdminInvitation>(`${this.apiBase}/admin/invitations`, { email });
  }

  revokeInvitation(invitationId: string): Observable<AdminInvitation> {
    return this.http.delete<AdminInvitation>(
      `${this.apiBase}/admin/invitations/${encodeURIComponent(invitationId)}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  listAudit(page = 1): Observable<AdminAuditPage> {
    return this.http.get<AdminAuditPage>(`${this.apiBase}/admin/audit`, {
      params: new HttpParams().set('page', page).set('page_size', 25),
    });
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : '';
    const messages: Record<string, string> = {
      ADMIN_SITE_ROLE_PROTECTED: $localize`:@@siteRoleProtected:Only the owner can manage site administrators.`,
      ADMIN_ACTIVE_VERIFIED_REQUIRED: $localize`:@@siteRoleVerified:Choose an active account with a verified email address.`,
      ADMIN_FORBIDDEN: $localize`:@@adminErrorForbidden:Owner/Admin access is required.`,
      ADMIN_INVITATION_ACCEPTED: $localize`:@@adminErrorInvitationAccepted:An accepted invitation cannot be changed.`,
      ADMIN_INVITATION_ACCOUNT_EXISTS: $localize`:@@adminErrorAccountExists:That email already belongs to an account.`,
      ADMIN_INVITATION_ACTIVE: $localize`:@@adminErrorInvitationActive:That invitation is already active.`,
      ADMIN_INVITATION_REVOKED: $localize`:@@adminErrorInvitationRevoked:That invitation is already revoked.`,
      ADMIN_OWNER_ROLE_CHANGE_FORBIDDEN: $localize`:@@adminErrorOwnerProtected:Owner/Admin access is host-managed and protected.`,
      ADMIN_OWNER_STATUS_CHANGE_FORBIDDEN: $localize`:@@adminErrorOwnerProtected:Owner/Admin access is host-managed and protected.`,
      ADMIN_SELF_ROLE_CHANGE_FORBIDDEN: $localize`:@@adminErrorSelfChange:You cannot change your own access here.`,
      ADMIN_SELF_STATUS_CHANGE_FORBIDDEN: $localize`:@@adminErrorSelfChange:You cannot change your own access here.`,
      ADMIN_UNVERIFIED_ACTIVATION_FORBIDDEN: $localize`:@@adminErrorUnverified:An unverified account cannot be activated.`,
      AUTH_EMAIL_INVALID: $localize`:@@adminErrorInvalidEmail:Enter a valid email address.`,
    };
    return (
      messages[code] ??
      $localize`:@@adminErrorGeneric:The administrative action could not be completed.`
    );
  }
}
