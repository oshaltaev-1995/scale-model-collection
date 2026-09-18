import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, Subject } from 'rxjs';
import { vi } from 'vitest';

import {
  CommunityRestrictionDuration,
  ModerationOutcome,
  ModerationQueueStatus,
  ModerationReport,
  ModerationReportPage,
  ModerationService,
} from '../core/moderation.service';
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
});

async function render(
  report: ModerationReport,
  overrides: Partial<ModerationServiceMock> = {},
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
    errorMessage: vi.fn(() => 'Unable to load or update moderation reports.'),
    ...overrides,
  };
  await TestBed.configureTestingModule({
    imports: [ModerationPage],
    providers: [provideRouter([]), { provide: ModerationService, useValue: service }],
  }).compileComponents();
  const fixture = TestBed.createComponent(ModerationPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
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
