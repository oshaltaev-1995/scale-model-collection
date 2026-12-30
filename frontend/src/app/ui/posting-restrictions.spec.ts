import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ModerationDecisions } from './moderation-decisions';

describe('Posting restriction reviews', () => {
  const personal = '/api/v1/me/posting-restrictions?offset=0';
  const review = '/api/v1/me/moderation-decisions/restriction/limit-one/appeal';
  const queue = '/api/v1/moderation/appeals?offset=0&closed=false';
  const pending = {
    channel: 'restriction',
    kind: 'restriction',
    report_id: 'limit-one',
    resolved_at: '2026-01-03T11:00:00Z',
    expires_at: '2100-01-04T11:00:00Z',
    outcome: 'restricted',
    basis: null,
    reviewer_available: false,
  };
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  function mount(admin = false) {
    const fixture = TestBed.createComponent(ModerationDecisions);
    fixture.componentRef.setInput(admin ? 'adminView' : 'restrictionView', true);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    if (!admin) {
      http.expectNone(personal);
      const panel = root.querySelector<HTMLDetailsElement>('#restrictions')!;
      panel.open = true;
      panel.dispatchEvent(new Event('toggle'));
    }
    function click(selector: string) {
      const element = root.querySelector<HTMLElement>(selector)!;
      expect(element).not.toBeNull();
      element.click();
      fixture.detectChanges();
    }
    return { fixture, root, click };
  }

  it('distinguishes no restrictions from a failed lookup and supports retry', () => {
    const { fixture, root, click } = mount();
    http.expectOne(personal).flush({}, { status: 503, statusText: 'Offline' });
    fixture.detectChanges();
    expect(root.querySelector('[role=alert]')).not.toBeNull();
    expect(root.textContent).not.toContain('no active posting restrictions');
    click('button.refresh');
    http.expectOne(personal).flush([]);
    fixture.detectChanges();
    expect(root.textContent).toContain('no active posting restrictions');
    expect(root.querySelector('article')).toBeNull();
  });

  it('permits one appeal, preserves the original deadline and shows the independent reviewer wait', () => {
    const { fixture, root, click } = mount();
    http.expectOne(personal).flush([pending]);
    fixture.detectChanges();
    expect(root.textContent).toContain('No independent administrator');
    expect(root.querySelector('.restriction-end time')?.getAttribute('datetime')).toBe(
      pending.expires_at,
    );
    click('article button');
    expect(root.querySelector('input[value=missed_violation]')).toBeNull();
    expect(root.querySelector<HTMLButtonElement>('.primary-action')?.disabled).toBe(true);
    click('input[value=wrong_target]');
    click('article .controls .secondary-action');
    http.expectNone(review);
    click('article button');
    click('input[value=wrong_context]');
    click('.primary-action');
    const req = http.expectOne(review);
    expect(req.request.body).toEqual({ basis: 'wrong_context' });
    req.flush({ ...pending, basis: 'wrong_context' });
    fixture.detectChanges();
    expect(root.querySelector('article button')).toBeNull();
    expect(root.textContent).toContain('Review requested');
    expect(root.querySelector('.restriction-end time')?.getAttribute('datetime')).toBe(
      pending.expires_at,
    );
    click('button.refresh');
    http.expectOne(personal).flush([
      {
        ...pending,
        outcome: 'revoked',
        basis: 'wrong_context',
        decision: 'overturned',
        explanation: 'context_changed',
      },
    ]);
    fixture.detectChanges();
    expect(root.textContent).toContain('Restriction lifted.');
    expect(root.textContent).toContain('no active posting restrictions');
    expect(root.querySelector('.restriction-end')).toBeNull();
    expect(root.querySelector('article button')).toBeNull();
  });

  it('keeps the restricted case distinct from its source report during review', () => {
    const { fixture, root, click } = mount(true);
    const row = {
      ...pending,
      basis: 'wrong_context',
      may_review: true,
      reviewer_available: true,
      evidence_report_id: 'report-one',
    };
    http.expectOne(queue).flush([row]);
    fixture.detectChanges();
    expect(root.textContent).toContain('Posting restriction');
    expect(root.textContent).not.toContain('Content removed');
    click('article button');
    http
      .expectOne('/api/v1/moderation/reports/report-one')
      .flush({ reported_body_snapshot: 'Reported reply' });
    fixture.detectChanges();
    expect(root.textContent).toContain('Reported reply');
    click('input[value=context_changed]');
    expect(root.textContent).toContain('lifts this restriction immediately');
    click('.primary-action');
    const decide = http.expectOne('/api/v1/moderation/appeals/restriction/limit-one/decide');
    expect(decide.request.body).toEqual({ decision: 'overturned', explanation: 'context_changed' });
    decide.flush({ ...row, decision: 'overturned', outcome: 'revoked' });
    http.expectOne(queue).flush([]);
    fixture.detectChanges();
    expect(root.querySelector('article')).toBeNull();
  });

  it('does not open evidence or verdict controls for a conflicted moderator', () => {
    const { fixture, root } = mount(true);
    http.expectOne(queue).flush([{ ...pending, basis: 'wrong_target', may_review: false }]);
    fixture.detectChanges();
    expect(root.textContent).toContain('Another administrator');
    expect(root.querySelector('article button')).toBeNull();
    expect(root.querySelector('article blockquote')).toBeNull();
  });

  it('only offers insufficient evidence after the original report became unavailable', () => {
    const { fixture, root, click } = mount(true);
    http
      .expectOne(queue)
      .flush([{ ...pending, basis: 'wrong_target', may_review: true, evidence_report_id: null }]);
    fixture.detectChanges();
    click('article button');
    expect(root.querySelectorAll('input[type=radio]')).toHaveLength(1);
    expect(root.querySelector('input[value=missing_evidence]')).not.toBeNull();
  });
});
