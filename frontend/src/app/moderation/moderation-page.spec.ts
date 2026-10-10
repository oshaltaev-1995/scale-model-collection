import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, Subject } from 'rxjs';
import { vi } from 'vitest';

import {
  CommunityContentReport,
  CommunityContentReportPage,
  CommunityRestrictionDuration,
  ModerationOutcome,
  ModerationQueueStatus,
  ModerationReport,
  ModerationReportPage,
  ModerationService,
} from '../core/moderation.service';
import { MessagingService } from '../core/messaging.service';
import { ModerationPage } from './moderation-page';

interface ModerationServiceMock {
  list: (status: ModerationQueueStatus, page?: number) => Observable<ModerationReportPage>;
  detail: (id: string) => Observable<ModerationReport>;
  resolve: (
    id: string,
    outcome: ModerationOutcome,
    note: string | null,
  ) => Observable<ModerationReport>;
  imposePostingRestriction: (
    id: string,
    duration: CommunityRestrictionDuration,
    reason: string,
  ) => Observable<ModerationReport>;
  revokePostingRestriction: (id: string) => Observable<{
    id: string;
    starts_at: string;
    expires_at: string;
    active: boolean;
    revoked_at: string | null;
  }>;
  listCommunity: () => Observable<CommunityContentReportPage>;
  communityDetail: (id: string) => Observable<CommunityContentReport>;
  resolveCommunity: (
    id: string,
    outcome: ModerationOutcome,
    note: string | null,
  ) => Observable<CommunityContentReport>;
  errorMessage: (error: unknown) => string;
}

describe('ModerationPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders immutable evidence separately from current public context', async () => {
    const report = makeReport();
    const { fixture } = await render(report);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Originally reported body',
    );

    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    await fixture.whenStable();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Reported content');
    expect(text).toContain('Originally reported body');
    expect(text).toContain('Current edited body');
    expect(text).toContain('Public Author');
    expect(text).not.toContain('reporter@example.test');
  });

  it('records no-action with a private normalized note and removes the row from the open queue', async () => {
    const pending = new Subject<ModerationReport>();
    const report = makeReport();
    const { fixture, service } = await render(report, {
      resolve: vi.fn(() => pending.asObservable()),
    });
    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const textarea = fixture.nativeElement.querySelector('#moderator-note') as HTMLTextAreaElement;
    textarea.value = '  Private moderator context  ';
    textarea.dispatchEvent(new Event('input'));
    const actionButtons = fixture.nativeElement.querySelectorAll('.resolution-actions button');
    (actionButtons[0] as HTMLButtonElement).click();
    expect(service.resolve).toHaveBeenCalledWith(
      report.id,
      'no_action',
      'Private moderator context',
    );

    pending.next({
      ...report,
      resolution: {
        outcome: 'no_action',
        note: 'Private moderator context',
        created_at: '2026-10-01T11:00:00Z',
      },
    });
    pending.complete();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'The report decision was saved',
    );
    expect(fixture.nativeElement.querySelectorAll('.report-card')).toHaveLength(0);
  });

  it('requires confirmation for removal and disables removal for unavailable content', async () => {
    const report = makeReport({
      current_target: {
        state: 'unavailable',
        kind: 'root',
        body: null,
        edited_at: null,
        author: null,
        item_name: null,
        item_route: null,
      },
      can_remove_content: false,
    });
    const { fixture, service } = await render(report);
    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const remove = fixture.nativeElement.querySelector(
      '.resolution-actions .danger',
    ) as HTMLButtonElement;
    expect(remove.disabled).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Content currently unavailable',
    );
    expect(service.resolve).not.toHaveBeenCalled();
  });

  it('imposes and revokes one report-scoped temporary posting restriction', async () => {
    const report = makeReport();
    const restricted = makeReport({
      author_restriction: {
        id: 'restriction-1',
        starts_at: '2026-10-01T10:00:00Z',
        expires_at: '2026-10-02T10:00:00Z',
      },
      can_restrict_author: false,
    });
    const impose = vi.fn(() => of(restricted));
    const revoke = vi.fn(() =>
      of({
        id: 'restriction-1',
        starts_at: '2026-10-01T10:00:00Z',
        expires_at: '2026-10-02T10:00:00Z',
        active: false,
        revoked_at: '2026-10-01T11:00:00Z',
      }),
    );
    const { fixture } = await render(report, {
      imposePostingRestriction: impose,
      revokePostingRestriction: revoke,
    });
    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const reason = fixture.nativeElement.querySelector(
      '#restriction-reason',
    ) as HTMLTextAreaElement;
    reason.value = 'Private bounded reason';
    reason.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const imposeButton = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Restrict community posting',
    ) as HTMLButtonElement;
    imposeButton.click();
    expect(impose).toHaveBeenCalledWith(report.id, '24h', 'Private bounded reason');
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Posting is restricted until',
    );

    const revokeButton = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Revoke restriction',
    ) as HTMLButtonElement;
    revokeButton.click();
    expect(revoke).toHaveBeenCalledWith('restriction-1');
  });

  it('reviews only bounded direct-message evidence and records a terminal decision', async () => {
    const directReport = {
      id: 'direct-report-1',
      reason: 'harassment_or_abuse' as const,
      reported_at: '2026-10-05T10:00:00Z',
      reporter_present: true,
      status: 'open' as const,
      outcome: null,
      evidence_state: 'available' as const,
      retention_hold_active: false,
      details: 'Bounded reporter details',
      evidence_message_body: 'One reported private message',
      evidence_message_created_at: '2026-10-05T09:59:00Z',
      evidence_conversation_created_at: '2026-10-04T09:00:00Z',
      sender_identity: { handle: 'sender', display_name: 'Sender Name' },
      evidence_context: { kind: 'exchange_offer' as const, state: 'available' as const },
      resolution: null,
      evidence_purge_after: null,
      evidence_purged_at: null,
    };
    const resolveModerationReport = vi.fn(() =>
      of({
        ...directReport,
        status: 'resolved' as const,
        outcome: 'no_action' as const,
        resolution: {
          outcome: 'no_action' as const,
          note: null,
          created_at: '2026-10-05T11:00:00Z',
        },
      }),
    );
    const { fixture } = await render(
      makeReport(),
      {},
      {
        listModerationReports: vi.fn(() =>
          of({ reports: [directReport], page: 1, page_size: 25, total: 1 }),
        ),
        getModerationReport: vi.fn(() => of(directReport)),
        resolveModerationReport,
      },
    );
    const directTab = [...fixture.nativeElement.querySelectorAll('.target-tabs button')].at(
      1,
    ) as HTMLButtonElement;
    directTab.click();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('One reported private message');
    expect(text).toContain('had available Exchange context');
    expect(text).toContain('The rest of the private conversation is not available here');
    expect(text).not.toContain('neighbouring private message');

    (
      fixture.nativeElement.querySelector('.resolution-actions button') as HTMLButtonElement
    ).click();
    expect(resolveModerationReport).toHaveBeenCalledWith('direct-report-1', 'no_action', null);
  });

  it('reviews bounded Community evidence and resolves it without unrelated private data', async () => {
    const communityReport = makeCommunityReport();
    const resolveCommunity = vi.fn(() =>
      of({
        ...communityReport,
        outcome: 'no_action' as const,
        moderator_note: 'Bounded decision',
        resolved_at: '2026-10-10T10:00:00Z',
      }),
    );
    const { fixture } = await render(makeReport(), {
      listCommunity: vi.fn(() => of({ reports: [communityReport], next_cursor: null, total: 1 })),
      communityDetail: vi.fn(() => of(communityReport)),
      resolveCommunity,
    });
    const communityTab = [...fixture.nativeElement.querySelectorAll('.target-tabs button')].at(
      2,
    ) as HTMLButtonElement;
    communityTab.click();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.report-card button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Community evidence body');
    expect(text).toContain('Current public body');
    expect(text).not.toContain('reporter@example.test');

    const note = fixture.nativeElement.querySelector(
      '#community-moderator-note',
    ) as HTMLTextAreaElement;
    note.value = '  Bounded decision  ';
    note.dispatchEvent(new Event('input'));
    (
      fixture.nativeElement.querySelector('.report-detail .resolution-actions button') as
        HTMLButtonElement | undefined
    )?.click();
    expect(resolveCommunity).toHaveBeenCalledWith(
      communityReport.id,
      'no_action',
      'Bounded decision',
    );
  });

  it('distinguishes automated review signals from collector reports', async () => {
    const automated = makeCommunityReport({
      source: 'automated',
      automated_rule: 'link_flood',
      reporter_present: false,
      details: null,
    });
    const { fixture } = await render(makeReport(), {
      listCommunity: vi.fn(() => of({ reports: [automated], next_cursor: null, total: 1 })),
      communityDetail: vi.fn(() => of(automated)),
    });
    const communityTab = [...fixture.nativeElement.querySelectorAll('.target-tabs button')].at(
      2,
    ) as HTMLButtonElement;
    communityTab.click();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Automated review');
    expect(text).toContain('Unusually many links');
    expect(text).not.toContain('link_flood');
  });
});

async function render(
  report: ModerationReport,
  overrides: Partial<ModerationServiceMock> = {},
  messagingOverrides: Record<string, unknown> = {},
): Promise<{ fixture: ComponentFixture<ModerationPage>; service: ModerationServiceMock }> {
  const service: ModerationServiceMock = {
    list: vi.fn(() =>
      of({ reports: [report], page: 1, page_size: 25, total: 1 } satisfies ModerationReportPage),
    ),
    detail: vi.fn(() => of(report)),
    resolve: vi.fn(() => of(report)),
    imposePostingRestriction: vi.fn(() => of(report)),
    revokePostingRestriction: vi.fn(() =>
      of({
        id: 'restriction-1',
        starts_at: '2026-10-01T10:00:00Z',
        expires_at: '2026-10-02T10:00:00Z',
        active: false,
        revoked_at: '2026-10-01T11:00:00Z',
      }),
    ),
    listCommunity: vi.fn(() => of({ reports: [], next_cursor: null, total: 0 })),
    communityDetail: vi.fn(() => of(makeCommunityReport())),
    resolveCommunity: vi.fn(() => of(makeCommunityReport())),
    errorMessage: vi.fn(() => 'Unable to load or update moderation reports.'),
    ...overrides,
  };
  const messaging = {
    listModerationReports: vi.fn(() => of({ reports: [], page: 1, page_size: 25, total: 0 })),
    getModerationReport: vi.fn(),
    resolveModerationReport: vi.fn(),
    errorMessage: vi.fn(() => 'Unable to load direct-message reports.'),
    ...messagingOverrides,
  };
  await TestBed.configureTestingModule({
    imports: [ModerationPage],
    providers: [
      provideRouter([]),
      { provide: ModerationService, useValue: service },
      {
        provide: MessagingService,
        useValue: messaging,
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(ModerationPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
}

function makeCommunityReport(
  overrides: Partial<CommunityContentReport> = {},
): CommunityContentReport {
  return {
    id: 'community-report-1',
    source: 'user_report',
    automated_rule: null,
    target_kind: 'post',
    reason: 'harassment_or_abuse',
    details: 'Bounded reporter context',
    reported_at: '2026-10-10T09:00:00Z',
    reporter_present: true,
    evidence_body: 'Community evidence body',
    evidence_media: [],
    evidence_purge_after: '2027-01-08T09:00:00Z',
    evidence_purged_at: null,
    current_target: {
      state: 'available',
      body: 'Current public body',
      author_handle: 'public-author',
      author_display_name: 'Public Author',
    },
    outcome: null,
    moderator_note: null,
    resolved_at: null,
    ...overrides,
  };
}

function makeReport(overrides: Partial<ModerationReport> = {}): ModerationReport {
  return {
    id: 'report-1',
    reason: 'harassment_or_abuse',
    details: 'Private report context',
    reported_body_snapshot: 'Originally reported body',
    reported_at: '2026-10-01T10:00:00Z',
    reporter_present: true,
    current_target: {
      state: 'available',
      kind: 'root',
      body: 'Current edited body',
      edited_at: '2026-10-01T10:30:00Z',
      author: { handle: 'public-author', display_name: 'Public Author' },
      item_name: 'Public model',
      item_route: '/u/owner/items/item-1',
    },
    resolution: null,
    can_remove_content: true,
    author_restriction: null,
    can_restrict_author: true,
    ...overrides,
  };
}
