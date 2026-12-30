import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AdminAuditEvent, AdminInvitation, AdminService, AdminUser } from '../core/admin.service';
import { AuthService } from '../core/auth.service';
import { ReleaseFeatures } from '../core/release-features';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { AdminPage } from './admin-page';

describe('AdminPage', () => {
  let fixture: ComponentFixture<AdminPage>;
  const release = { socialEnabled: false };
  const owner: AdminUser = {
    id: 'owner-id',
    email: 'owner@example.com',
    status: 'active',
    email_verified_at: '2026-10-18T10:00:00Z',
    is_owner_admin: true,
    closed_alpha_participant: true,
    created_at: '2026-10-18T09:00:00Z',
    deleted_at: null,
  };
  const participant: AdminUser = {
    ...owner,
    id: 'participant-id',
    email: 'participant@example.com',
    is_owner_admin: false,
  };
  const admin = {
    registrationControls: vi.fn(() => of({ inviteOnly: true, participation: true })),
    listUsers: vi.fn(() => of({ users: [owner, participant], page: 1, page_size: 25, total: 2 })),
    listInvitations: vi.fn(() =>
      of({ invitations: [] as AdminInvitation[], page: 1, page_size: 25, total: 0 }),
    ),
    listAudit: vi.fn((page = 1) =>
      of({ events: [] as AdminAuditEvent[], page, page_size: 25, total: 0 }),
    ),
    updateRoles: vi.fn(() =>
      of({
        user_id: participant.id,
        closed_alpha_participant: true,
      }),
    ),
    updateStatus: vi.fn(() => of({ ...participant, status: 'disabled' as const })),
    createInvitation: vi.fn(),
    revokeInvitation: vi.fn(),
    errorMessage: vi.fn(() => 'error'),
  };

  beforeEach(async () => {
    vi.clearAllMocks();
    release.socialEnabled = false;
    admin.listUsers.mockReturnValue(
      of({ users: [{ ...owner }, { ...participant }], page: 1, page_size: 25, total: 2 }),
    );
    await TestBed.configureTestingModule({
      imports: [AdminPage],
      providers: [
        provideRouter([]),
        { provide: AdminService, useValue: admin },
        { provide: AuthService, useValue: { user: () => ({ id: owner.id }) } },
        { provide: ReleaseFeatures, useValue: release },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();
  });

  it('renders protected owner state and delegated capabilities without technical queue navigation', () => {
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('owner@example.com');
    expect(text).toContain('participant@example.com');
    expect(text).toContain('The owner has full access');
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent?.trim()).toBe('Management');
    expect(root.querySelector('a[href="/catalogue/media-review"]')).toBeNull();
    expect(root.querySelector('a[href="/moderation"]')).toBeNull();
    const ownerCard = root.querySelector<HTMLDetailsElement>('.user-card.owner');
    expect(ownerCard?.open).toBe(false);
    expect(ownerCard?.querySelector<HTMLFieldSetElement>('fieldset')?.disabled).toBe(true);
    expect(text).toContain('No invitations yet.');
    expect(text).not.toContain('Community moderator');
    expect(root.querySelectorAll('.user-card:not(.owner) input[type=checkbox]')).toHaveLength(1);
  });

  it('uses community language for open sign-up and hides the role when participation is unrestricted', () => {
    for (const participation of [true, false]) {
      admin.registrationControls.mockReturnValueOnce(of({ inviteOnly: false, participation }));
      admin.listInvitations.mockClear();
      fixture.destroy();
      fixture = TestBed.createComponent(AdminPage);
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.textContent).not.toContain('Closed Alpha');
      expect(root.textContent?.includes('Community access')).toBe(participation);
      const card = root.querySelector('.user-card:not(.owner)')!;
      expect(card.querySelectorAll('input[type=checkbox]')).toHaveLength(participation ? 1 : 0);
      expect(card.querySelector('button.secondary')).not.toBeNull();
      if (!participation) {
        expect(card.querySelector('fieldset')).toBeNull();
        expect(card.querySelector('button.primary')).toBeNull();
      }
      expect(admin.listInvitations).not.toHaveBeenCalled();
    }
  });

  it('paginates the submitted search and protects a role draft before changing pages', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const search = root.querySelector<HTMLInputElement>('#admin-user-search')!;
    search.value = 'example.com';
    search.dispatchEvent(new Event('input'));
    admin.listUsers.mockReturnValueOnce(
      of({
        users: [{ ...participant }],
        page: 1,
        total: 26,
        page_size: 25,
      }),
    );
    root.querySelector<HTMLButtonElement>('.search-form button')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const next = root.querySelector<HTMLButtonElement>('.user-pages button:last-child')!;
    root.querySelector<HTMLInputElement>('.user-card input')!.click();
    fixture.detectChanges();
    next.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=alertdialog]')).not.toBeNull();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(admin.listUsers).toHaveBeenCalledTimes(2);
    search.value = 'unsubmitted';
    search.dispatchEvent(new Event('input'));
    next.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(admin.listUsers).toHaveBeenLastCalledWith('example.com', 2);
    expect(admin.updateRoles).not.toHaveBeenCalled();
  });

  it('only submits an administrator appointment after the owner confirms the account', async () => {
    const auth = TestBed.inject(AuthService);
    const actor = vi
      .spyOn(auth, 'user')
      .mockReturnValue({ id: owner.id, is_owner_admin: true } as ReturnType<typeof auth.user>);
    const confirm = vi.spyOn(globalThis, 'confirm').mockReturnValue(false);
    try {
      fixture.detectChanges();
      await fixture.whenStable();
      const root = fixture.nativeElement as HTMLElement;
      const checkbox = root.querySelector<HTMLInputElement>('[name=site-admin]')!;
      checkbox.click();
      fixture.detectChanges();
      await fixture.whenStable();
      const save = root.querySelector<HTMLButtonElement>(
        '.user-card:not(.owner) .card-actions .primary',
      )!;
      save.click();
      expect(confirm).toHaveBeenCalledWith(expect.stringContaining(participant.email));
      expect(admin.updateRoles).not.toHaveBeenCalled();
      confirm.mockReturnValue(true);
      save.click();
      expect(admin.updateRoles).toHaveBeenCalledWith(
        participant.id,
        expect.objectContaining({ is_site_admin: true }),
      );
    } finally {
      confirm.mockRestore();
      actor.mockRestore();
    }
  });

  it('opens the public catalogue and contextual creation routes from Management', () => {
    const root = fixture.nativeElement as HTMLElement;
    const links = Array.from(root.querySelectorAll<HTMLAnchorElement>('.management-actions a'));
    expect(links.map((link) => [link.textContent?.trim(), link.getAttribute('href')])).toEqual([
      ['Open Catalogue', '/catalogue'],
      ['New manufacturer', '/catalogue/manage?kind=manufacturers&create=1'],
      ['New series', '/catalogue/manage?kind=series&create=1'],
      ['New model', '/catalogue/manage/items/new'],
      ['Review catalogue', '/catalogue/review'],
      ['Catalogue archive', '/admin/catalogue-archive'],
    ]);
  });

  it('does not offer moderator roles even when social navigation is enabled', async () => {
    release.socialEnabled = true;
    fixture.destroy();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();
    await fixture.whenStable();
    const cards = fixture.nativeElement.querySelectorAll('.user-card');
    const participantCard = cards[1] as HTMLElement;
    participantCard.querySelector('summary')?.click();
    fixture.detectChanges();
    const checkboxes = participantCard.querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
    expect(checkboxes).toHaveLength(1);
    expect(participantCard.textContent).not.toMatch(/moderator/i);
    checkboxes.forEach((checkbox) => checkbox.click());
    fixture.detectChanges();
    participantCard.querySelector<HTMLButtonElement>('button')?.click();
    expect(admin.updateRoles).toHaveBeenCalledWith(participant.id, {
      closed_alpha_participant: false,
    });
  });

  it.each([false, true])(
    'preserves a hidden moderator capability %s when visible roles are saved',
    async (moderator) => {
      admin.listUsers.mockReturnValueOnce(
        of({
          users: [{ ...owner }, { ...participant, is_community_moderator: moderator }],
          page: 1,
          page_size: 25,
          total: 2,
        }),
      );
      fixture.destroy();
      fixture = TestBed.createComponent(AdminPage);
      fixture.detectChanges();
      await fixture.whenStable();
      const card = (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>(
        '.user-card:not(.owner)',
      )!;
      const checkboxes = card.querySelectorAll<HTMLInputElement>('input[type=checkbox]');
      expect(checkboxes).toHaveLength(1);
      expect(card.textContent).not.toContain('Community moderator');
      checkboxes.forEach((checkbox) => checkbox.click());
      fixture.detectChanges();
      await fixture.whenStable();
      card.querySelector<HTMLButtonElement>('.primary')!.click();
      expect(admin.updateRoles).toHaveBeenCalledExactlyOnceWith(participant.id, {
        closed_alpha_participant: false,
      });
      const user = (fixture.componentInstance as unknown as { users(): AdminUser[] })
        .users()
        .find((row) => row.id === participant.id)!;
      expect(user).toHaveProperty('is_community_moderator', moderator);
    },
  );

  it.each([
    [0, '0 recorded actions'],
    [1, '1 recorded action'],
    [2, '2 recorded actions'],
    [5, '5 recorded actions'],
    [21, '21 recorded actions'],
  ])('uses the correct English audit summary for %i', (total, expected) => {
    admin.listAudit.mockReturnValueOnce(
      of({ events: [], page: 1, page_size: 25, total: total as number }),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();
    const heading = (fixture.nativeElement as HTMLElement).querySelector(
      '#admin-audit-heading',
    )!.parentElement!;
    expect(heading.querySelector('p')?.textContent?.trim()).toBe(expected);
  });

  it('keeps audit and invitation detail collapsed and exposes every audit page on request', () => {
    const event: AdminAuditEvent = {
      id: 'event-uat',
      action: 'owner_admin.invitation_revoked',
      actor_user_id: null,
      target_user_id: null,
      resource_type: 'invitation',
      resource_id: 'invitation-id',
      metadata: { note: 'evidence' },
      created_at: '2026-10-18T10:00:00Z',
    };
    const events = Array.from({ length: 4 }, (_, index) => ({ ...event, id: `event-${index}` }));
    admin.listAudit
      .mockReturnValueOnce(of({ events, page: 1, page_size: 25, total: 26 }))
      .mockReturnValueOnce(of({ events: [event], page: 2, page_size: 25, total: 26 }))
      .mockReturnValueOnce(of({ events, page: 1, page_size: 25, total: 26 }));
    admin.listInvitations.mockReturnValueOnce(
      of({
        invitations: [
          {
            id: 'invitation-id',
            state: 'active',
            accepted_at: null,
            accepted_user_id: null,
            revoked_at: null,
            created_at: event.created_at,
            updated_at: event.created_at,
          },
        ],
        page: 1,
        page_size: 25,
        total: 1,
      }),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const button = (label: string) =>
      Array.from(root.querySelectorAll('button')).find((row) => row.textContent?.trim() === label);
    expect(root.querySelectorAll('.audit-list li')).toHaveLength(3);
    expect(root.querySelector('.audit-list summary')?.textContent).toContain('Invitation revoked');
    expect(root.querySelector('.audit-list summary')?.textContent).not.toContain(event.action);
    expect(root.querySelector('.audit-list details[open]')).toBeNull();
    expect(root.querySelector('.invitation-record summary')?.textContent).not.toContain('@');
    root.querySelector<HTMLElement>('.invitation-record summary')?.click();
    expect(root.querySelector('.invitation-record[open] code')?.textContent).toBe('invitation-id');

    button('Show all')?.click();
    fixture.detectChanges();
    expect(root.querySelectorAll('.audit-list li')).toHaveLength(4);
    button('Next')?.click();
    fixture.detectChanges();
    expect(admin.listAudit).toHaveBeenLastCalledWith(2);
    expect(root.querySelectorAll('.audit-list li')).toHaveLength(1);
    button('Show latest three')?.click();
    fixture.detectChanges();
    expect(admin.listAudit).toHaveBeenLastCalledWith(1);
    expect(root.querySelectorAll('.audit-list li')).toHaveLength(3);
  });

  it('shows only the current authorized account email for invitations with a matching acceptance', () => {
    const date = '2026-10-18T10:00:00Z';
    const invitation = (
      id: string,
      state: AdminInvitation['state'],
      acceptedUserId: string | null,
    ): AdminInvitation => ({
      id,
      state,
      accepted_user_id: acceptedUserId,
      accepted_at: state === 'accepted' ? date : null,
      revoked_at: state === 'revoked' ? date : null,
      created_at: date,
      updated_at: date,
    });
    const deletedUser = {
      ...participant,
      id: 'deleted-id',
      email: 'deleted@example.com',
      deleted_at: date,
    };
    admin.listUsers.mockClear();
    admin.listUsers.mockReturnValueOnce(
      of({ users: [owner, participant, deletedUser], page: 1, page_size: 25, total: 3 }),
    );
    admin.listInvitations.mockReturnValueOnce(
      of({
        invitations: [
          invitation('known-id', 'accepted', participant.id),
          invitation('unloaded-id', 'accepted', 'not-in-results'),
          invitation('erased-id', 'accepted', deletedUser.id),
          Object.assign(invitation('active-id', 'active', null), {
            email: 'original-invite@example.com',
            email_hmac: 'hidden-hmac-sentinel',
          }),
          invitation('revoked-id', 'revoked', owner.id),
        ],
        page: 1,
        page_size: 25,
        total: 5,
      }),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const records = Array.from(root.querySelectorAll('.invitation-record'));
    const summary = (index: number) => records[index].querySelector('summary')?.textContent;
    expect(records).toHaveLength(5);
    expect(summary(0)).toContain('participant@example.com');
    expect(summary(0)).toContain('Accepted');
    expect(summary(0)).not.toContain('participant-id');
    for (const index of [1, 2, 3, 4]) {
      expect(summary(index)).toContain('Address unavailable');
      expect(records[index].textContent).not.toContain('@example.com');
    }
    expect(records[1].textContent).not.toContain('participant@example.com');
    expect(records[3].textContent).not.toContain('hidden-hmac-sentinel');
    expect(summary(3)).toContain('Active');
    expect(summary(4)).toContain('Revoked');
    expect(admin.listUsers).toHaveBeenCalledExactlyOnceWith('');
  });
  it('keeps unsaved visible capabilities on Stay and becomes clean after a successful explicit save', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const card = root.querySelector<HTMLElement>('.user-card:not(.owner)')!;
    const participation = card.querySelectorAll<HTMLInputElement>('input[type=checkbox]')[0];
    participation.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const decision = navigation.request();
    fixture.detectChanges();
    expect(root.querySelector('[role=alertdialog]')).not.toBeNull();
    expect(root.querySelector('.admin-page')?.hasAttribute('inert')).toBe(true);
    expect(admin.updateRoles).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    fixture.detectChanges();
    expect(await decision).toBe(false);
    expect(participation.checked).toBe(false);
    expect(root.querySelector('.admin-page')?.hasAttribute('inert')).toBe(false);
    card.querySelector<HTMLButtonElement>('.primary')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(navigation.request()).toBe(true);
    expect(root.querySelector('[role=alertdialog]')).toBeNull();
    navigation.cancel();
  });

  it('ignores hidden moderator values and user-search filters when deciding whether locale navigation is safe', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const component = fixture.componentInstance as unknown as {
      users(): AdminUser[];
      search: string;
    };
    Object.assign(component.users()[1], { is_community_moderator: true });
    component.search = 'collector filter';
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    expect(navigation.request()).toBe(true);
    navigation.cancel();
    fixture.detectChanges();
    expect(root.querySelector('[role=alertdialog]')).toBeNull();
    expect(admin.updateRoles).not.toHaveBeenCalled();
  });

  it('preserves a failed capability draft and warns on reload without repeating its failed save', async () => {
    const root = fixture.nativeElement as HTMLElement;
    admin.updateRoles.mockReturnValueOnce(throwError(() => new Error('offline')));
    const card = root.querySelector<HTMLElement>('.user-card:not(.owner)')!;
    card.querySelectorAll<HTMLInputElement>('input[type=checkbox]')[0].click();
    fixture.detectChanges();
    await fixture.whenStable();
    card.querySelector<HTMLButtonElement>('.primary')!.click();
    fixture.detectChanges();
    const reload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(true);
    expect(admin.listUsers).toHaveBeenCalledTimes(1);
    const decision = TestBed.inject(PendingLocaleNavigationService).request();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    expect(card.querySelectorAll<HTMLInputElement>('input[type=checkbox]')[0].checked).toBe(false);
    expect(admin.updateRoles).toHaveBeenCalledTimes(1);
  });

  it('requires an explicit leave decision for an invitation draft and consumes only its approved unload', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const component = fixture.componentInstance as unknown as { invitationEmail: string };
    component.invitationEmail = 'invited@example.com';
    fixture.detectChanges();
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    expect(admin.createInvitation).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.click();
    expect(await decision).toBe(true);
    expect(component.invitationEmail).toBe('invited@example.com');
    expect(navigation.armUnload()).toBe(true);
    const approved = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(approved);
    expect(approved.defaultPrevented).toBe(false);
    const ordinary = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(ordinary);
    expect(ordinary.defaultPrevented).toBe(true);
    navigation.cancel();
  });

  it('disables leaving during a capability write and retains edits made after the submitted values', async () => {
    const response = new Subject<{
      user_id: string;
      closed_alpha_participant: boolean;
    }>();
    admin.updateRoles.mockReturnValueOnce(response);
    const root = fixture.nativeElement as HTMLElement;
    const card = root.querySelector<HTMLElement>('.user-card:not(.owner)')!;
    const participation = card.querySelectorAll<HTMLInputElement>('input[type=checkbox]')[0];
    participation.click();
    fixture.detectChanges();
    await fixture.whenStable();
    card.querySelector<HTMLButtonElement>('.primary')!.click();
    fixture.detectChanges();
    participation.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    expect(
      root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')!.disabled,
    ).toBe(true);
    response.next({
      user_id: participant.id,
      closed_alpha_participant: false,
    });
    response.complete();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    const reload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(true);
    expect(participation.checked).toBe(true);
  });
  it('clears only a successfully submitted invitation and preserves a failed draft', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const component = fixture.componentInstance as unknown as {
      invitationEmail: string;
      createInvitation(): void;
    };
    component.invitationEmail = 'invited@example.com';
    admin.createInvitation.mockReturnValueOnce(throwError(() => new Error('offline')));
    component.createInvitation();
    fixture.detectChanges();
    expect(component.invitationEmail).toBe('invited@example.com');
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    admin.createInvitation.mockReturnValueOnce(
      of({
        id: 'created-invitation',
        state: 'active',
        accepted_at: null,
        accepted_user_id: null,
        revoked_at: null,
        created_at: '2026-10-18T10:00:00Z',
        updated_at: '2026-10-18T10:00:00Z',
      }),
    );
    component.createInvitation();
    fixture.detectChanges();
    expect(component.invitationEmail).toBe('');
    expect(navigation.request()).toBe(true);
    navigation.cancel();
  });
});
