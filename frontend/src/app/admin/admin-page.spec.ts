import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AdminService, AdminUser } from '../core/admin.service';
import { AuthService } from '../core/auth.service';
import { AdminPage } from './admin-page';

describe('AdminPage', () => {
  let fixture: ComponentFixture<AdminPage>;
  const owner: AdminUser = {
    id: 'owner-id',
    email: 'owner@example.com',
    status: 'active',
    email_verified_at: '2026-10-18T10:00:00Z',
    is_owner_admin: true,
    closed_alpha_participant: true,
    is_catalogue_reviewer: true,
    is_community_moderator: true,
    created_at: '2026-10-18T09:00:00Z',
    deleted_at: null,
  };
  const participant: AdminUser = {
    ...owner,
    id: 'participant-id',
    email: 'participant@example.com',
    is_owner_admin: false,
    is_catalogue_reviewer: false,
    is_community_moderator: false,
  };
  const admin = {
    listUsers: vi.fn(() => of({ users: [owner, participant], page: 1, page_size: 25, total: 2 })),
    listInvitations: vi.fn(() => of({ invitations: [], page: 1, page_size: 25, total: 0 })),
    listAudit: vi.fn(() => of({ events: [], page: 1, page_size: 25, total: 0 })),
    updateRoles: vi.fn(() =>
      of({
        user_id: participant.id,
        closed_alpha_participant: true,
        is_catalogue_reviewer: true,
        is_community_moderator: true,
      }),
    ),
    updateStatus: vi.fn(() => of({ ...participant, status: 'disabled' as const })),
    createInvitation: vi.fn(),
    revokeInvitation: vi.fn(),
    errorMessage: vi.fn(() => 'error'),
  };

  beforeEach(async () => {
    vi.clearAllMocks();
    await TestBed.configureTestingModule({
      imports: [AdminPage],
      providers: [
        provideRouter([]),
        { provide: AdminService, useValue: admin },
        { provide: AuthService, useValue: { user: () => ({ id: owner.id }) } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AdminPage);
    fixture.detectChanges();
  });

  it('renders protected owner state, delegated capabilities and queue links', () => {
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('owner@example.com');
    expect(text).toContain('participant@example.com');
    expect(text).toContain('Owner/Admin');
    expect(text).toContain('Catalogue review');
    expect(text).toContain('Community moderation');
    const ownerFieldset = fixture.nativeElement.querySelector('.user-card.owner fieldset');
    expect(ownerFieldset.disabled).toBe(true);
    const emptyInvitationCell = fixture.nativeElement.querySelector(
      '.empty-invitations td',
    ) as HTMLTableCellElement | null;
    expect(emptyInvitationCell?.textContent).toContain('No invitations yet.');
    expect(emptyInvitationCell?.colSpan).toBe(5);
  });

  it('saves the three delegated capabilities independently', () => {
    const cards = fixture.nativeElement.querySelectorAll('.user-card');
    const participantCard = cards[1] as HTMLElement;
    const checkboxes = participantCard.querySelectorAll<HTMLInputElement>('input[type="checkbox"]');
    checkboxes.forEach((checkbox) => checkbox.click());
    fixture.detectChanges();
    participantCard.querySelector<HTMLButtonElement>('button')?.click();
    expect(admin.updateRoles).toHaveBeenCalledWith(participant.id, {
      closed_alpha_participant: false,
      is_catalogue_reviewer: true,
      is_community_moderator: true,
    });
  });
});
