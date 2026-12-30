import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, Subject, throwError } from 'rxjs';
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

function chooseSource(page: HTMLElement, value: string) {
  const select = page.querySelector<HTMLSelectElement>('.filters select')!;
  select.value = value;
  select.dispatchEvent(new Event('change'));
}

describe('ModerationPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('resets the cursor and keeps the priority filter when switching report sources', async () => {
    const direct = vi.fn(() => of({ reports: [], page: 1, page_size: 25, total: 0 }));
    const { fixture, service } = await render(makeReport(), {}, { listModerationReports: direct });
    const page = fixture.nativeElement as HTMLElement;
    page.querySelectorAll<HTMLButtonElement>('.queue-tabs button')[1].click();
    fixture.detectChanges();
    expect(service.list).toHaveBeenLastCalledWith('priority', 1);
    chooseSource(page, 'direct_message');
    fixture.detectChanges();
    expect(direct).toHaveBeenCalledWith('priority', 1);
    expect(page.textContent).toContain('No priority reports');
    chooseSource(page, 'community');
    fixture.detectChanges();
    expect(service.listCommunity).toHaveBeenCalledWith('priority');
    expect(page.querySelector('.queue-tabs [aria-pressed=true]')?.textContent?.trim()).toBe(
      'Priority',
    );
  });

  it('keeps the first unseen priority report after a decision shifts the next page', async () => {
    const pending = ['first', 'second', 'third', 'fourth'].map((name) =>
      makeReport({ id: name, reported_body_snapshot: name }),
    );
    const first = pending[0];
    const { fixture, service } = await render(first, {
      list: vi.fn((_status: ModerationQueueStatus, page = 1) =>
        of({
          reports: pending.slice(2 * (page - 1), 2 * page),
          total: pending.length,
          page,
          page_size: 2,
        }),
      ),
      resolve: vi.fn(() => {
        pending.shift();
        return of({
          ...first,
          resolution: {
            outcome: 'no_action' as const,
            note: null,
            created_at: '2026-10-01T11:00:00Z',
          },
        });
      }),
    });
    const page = fixture.nativeElement as HTMLElement;
    page.querySelectorAll<HTMLButtonElement>('.queue-tabs button')[1].click();
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('.report-card button')!.click();
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('.resolution-actions button')!.click();
    fixture.detectChanges();
    expect(service.list).toHaveBeenLastCalledWith('priority', 1);
    expect(page.querySelectorAll('.report-card')).toHaveLength(2);
    expect(page.querySelector('.report-list')?.textContent).toContain('third');
    Array.from(page.querySelectorAll('button'))
      .find((b) => b.textContent.trim() === 'Load more')!
      .click();
    fixture.detectChanges();
    expect(service.list).toHaveBeenLastCalledWith('priority', 2);
    expect(page.querySelectorAll('.report-card')).toHaveLength(3);
    expect(page.querySelector('.report-list')?.textContent).toContain('fourth');
  });

  it('allows retrying a failed filter without claiming there are no urgent reports', async () => {
    const report = makeReport();
    let fail = true;
    const { fixture, service } = await render(report, {
      list: vi.fn((status: ModerationQueueStatus) =>
        status === 'priority' && fail
          ? throwError(() => new Error('offline'))
          : of({ reports: [report], page: 1, page_size: 25, total: 1 }),
      ),
    });
    const page = fixture.nativeElement as HTMLElement;
    page.querySelectorAll<HTMLButtonElement>('.queue-tabs button')[1].click();
    fixture.detectChanges();
    expect(page.querySelector('[role=alert]')).not.toBeNull();
    expect(page.textContent).not.toContain('No priority reports');
    fail = false;
    Array.from(page.querySelectorAll('button'))
      .find((b) => b.textContent.trim() === 'Retry')!
      .click();
    fixture.detectChanges();
    expect(service.list).toHaveBeenLastCalledWith('priority', 1);
    expect(page.querySelector('.report-card')).not.toBeNull();
    expect(page.querySelector('[role=alert]')).toBeNull();
  });

  it('ignores a late reply from a different filter and discards the previous evidence', async () => {
    const stale = new Subject<ModerationReportPage>();
    const evidence = new Subject<ModerationReport>();
    const old = makeReport();
    const { fixture } = await render(old, {
      list: (status) =>
        status === 'open'
          ? of({ reports: [old], page: 1, page_size: 25, total: 1 })
          : status === 'resolved'
            ? stale.asObservable()
            : of({ reports: [], page: 1, page_size: 25, total: 0 }),
      detail: () => evidence.asObservable(),
    });
    const page = fixture.nativeElement as HTMLElement;
    page.querySelector<HTMLButtonElement>('.report-card button')!.click();
    const tabs = page.querySelectorAll<HTMLButtonElement>('.queue-tabs button');
    tabs[2].click();
    tabs[1].click();
    stale.next({ reports: [old], page: 1, page_size: 25, total: 1 });
    evidence.next(old);
    fixture.detectChanges();
    expect(page.textContent).toContain('No priority reports');
    expect(page.textContent).not.toContain('Originally reported body');
    expect(page.querySelector('.report-detail')).toBeNull();
  });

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
    chooseSource(fixture.nativeElement, 'direct_message');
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
    chooseSource(fixture.nativeElement, 'community');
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

  it('keeps reviewing urgent Community reports after finishing the visible page', async () => {
    const current = makeCommunityReport({ reason: 'harassment_or_abuse' });
    const next = makeCommunityReport({ id: 'another', reason: 'privacy_or_personal_information' });
    const listCommunity = vi.fn((_status?: ModerationQueueStatus, cursor?: string) =>
      of(
        cursor
          ? { reports: [next], next_cursor: null, total: 1 }
          : { reports: [current], next_cursor: 'after-first', total: 2 },
      ),
    );
    const { fixture } = await render(makeReport(), {
      listCommunity,
      communityDetail: vi.fn(() => of(current)),
      resolveCommunity: vi.fn(() => of({ ...current, outcome: 'no_action' as const })),
    });
    const page = fixture.nativeElement as HTMLElement;
    page.querySelectorAll<HTMLButtonElement>('.queue-tabs button')[1].click();
    chooseSource(page, 'community');
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('.report-card button')!.click();
    fixture.detectChanges();
    page.querySelector<HTMLButtonElement>('.resolution-actions button')!.click();
    fixture.detectChanges();
    expect(listCommunity).toHaveBeenLastCalledWith('priority', 'after-first');
    expect(page.querySelector('.report-card')?.textContent).toContain(
      'Personal or private information',
    );
    expect(page.textContent).not.toContain('No priority reports');
  });

  it.each([
    ['link_flood', 'Unusually many links'],
    ['repeated_link_campaign', 'Repeated wording and links to the same site'],
  ])('describes automated review %s separately from collector reports', async (rule, label) => {
    const automated = makeCommunityReport({
      source: 'automated',
      automated_rule: rule,
      reporter_present: false,
      details: null,
    });
    const { fixture } = await render(makeReport(), {
      listCommunity: vi.fn(() => of({ reports: [automated], next_cursor: null, total: 1 })),
      communityDetail: vi.fn(() => of(automated)),
    });
    chooseSource(fixture.nativeElement, 'community');
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Automated review');
    expect(text).toContain(label);
    expect(text).not.toContain(rule);
    expect(text).not.toContain('Spam or advertising');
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
