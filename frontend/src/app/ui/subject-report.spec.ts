import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ModerationDecisions } from './moderation-decisions';
import { ReportTarget, SubjectReport } from './subject-report';

describe('Private reporting controls', () => {
  const id = '00000000-0000-4000-8000-000000000001';
  const secondId = '00000000-0000-4000-8000-000000000002';
  const offer: ReportTarget = { kind: 'offer', identity: id };
  const photo = (photoId: string): ReportTarget => ({
    kind: 'showcase_photo',
    identity: '/api/v1/public-profiles/owner/items/' + id + '/photos/' + photoId + '/detail',
  });
  function mockDialog(root: HTMLElement) {
    const panel = root.querySelector('dialog')!;
    panel.showModal = () => {
      panel.open = true;
    };
    panel.close = () => {
      panel.open = false;
      panel.dispatchEvent(new Event('close'));
    };
    return panel;
  }
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it('lets Escape dismiss reports except while a submission is pending', () => {
    const fixture = TestBed.createComponent(SubjectReport);
    fixture.componentRef.setInput('targets', [offer, photo(id)]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const panel = mockDialog(root);
    const canDismiss = () => panel.dispatchEvent(new Event('cancel', { cancelable: true }));
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(canDismiss()).toBe(true);
    panel.querySelector<HTMLButtonElement>('.primary-action')!.click();
    expect(canDismiss()).toBe(false);
    http.expectOne('/api/v1/community/reports/offer/' + id).flush({});
    expect(canDismiss()).toBe(true);
  });
  it('keeps the offer photo position and sends only the selected reason and details', () => {
    const fixture = TestBed.createComponent(SubjectReport);
    fixture.componentRef.setInput('kind', 'offer_photo');
    fixture.componentRef.setInput(
      'identity',
      '/api/v1/public-profiles/exchange-offers/' + id + '/photos/2',
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('button')?.title).toBe('Report photo');
    mockDialog(root);
    root.querySelector('button')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.primary-action')!.click();
    const sent = http.expectOne('/api/v1/community/reports/offer_photo/' + id + '?position=2');
    expect(sent.request.method).toBe('POST');
    expect(sent.request.body).toEqual({ reason: 'spam', details: null });
    sent.flush({ created: true });
    fixture.detectChanges();
    expect(root.textContent).toContain('Report received');
  });
  it('excludes catalogue images and accepts only public selections', () => {
    const fixture = TestBed.createComponent(SubjectReport);
    fixture.componentRef.setInput('kind', 'showcase_photo');
    fixture.componentRef.setInput('identity', '/api/v1/catalogue/images/' + id);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('button')).toBeNull();
    fixture.componentRef.setInput(
      'identity',
      '/api/v1/public-profiles/owner/items/' + id + '/photos/' + id + '/detail',
    );
    fixture.detectChanges();
    expect(root.querySelector('button')?.title).toBe('Report photo');
  });
  it('uses one flag for an offer and numbered photos and reports the selected photo only', async () => {
    const fixture = TestBed.createComponent(SubjectReport);
    const targets = [offer, photo(id), photo(secondId)];
    fixture.componentRef.setInput('targets', targets);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const panel = mockDialog(root);
    const flag = root.querySelector<HTMLButtonElement>('button.report-action.item-report-action')!;
    expect(root.querySelectorAll('.report-action')).toHaveLength(1);
    expect(flag.querySelector('svg + span')?.textContent).toBe('Report');
    expect(flag.getAttribute('aria-haspopup')).toBe('dialog');
    expect(flag.getAttribute('aria-expanded')).toBe('false');
    flag.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(flag.getAttribute('aria-expanded')).toBe('true');
    expect(panel.textContent).toContain('What would you like to report?');
    const select = panel.querySelector('select')!;
    expect(Array.from(select.options, (option) => option.text)).toEqual([
      'Exchange offer',
      'Model photo 1',
      'Model photo 2',
    ]);
    expect(select.selectedIndex).toBe(0);
    select.selectedIndex = 2;
    select.dispatchEvent(new Event('change'));
    fixture.componentRef.setInput(
      'targets',
      targets.map((target) => ({ ...target })),
    );
    fixture.detectChanges();
    expect(panel.open).toBe(true);
    expect(select.selectedIndex).toBe(2);
    panel.querySelector<HTMLButtonElement>('.primary-action')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(select.disabled).toBe(true);
    http.expectOne('/api/v1/community/reports/showcase_photo/' + secondId).flush({});
    fixture.detectChanges();
    panel.querySelector('button')!.click();
    fixture.detectChanges();
    expect(flag.getAttribute('aria-expanded')).toBe('false');
    flag.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(panel.querySelector('select')?.selectedIndex).toBe(0);
    panel.querySelector<HTMLButtonElement>('.primary-action')!.click();
    http.expectOne('/api/v1/community/reports/offer/' + id).flush({});
  });
  it('closes a draft if a photo disappears instead of switching the target underneath it', async () => {
    const fixture = TestBed.createComponent(SubjectReport);
    fixture.componentRef.setInput('targets', [offer, photo(id)]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const panel = mockDialog(root);
    const flag = root.querySelector('button')!;
    flag.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const select = panel.querySelector('select')!;
    expect(select.options[1].text).toBe('Model photo');
    select.selectedIndex = 1;
    select.dispatchEvent(new Event('change'));
    const details = panel.querySelector('textarea')!;
    details.value = 'Photo details';
    details.dispatchEvent(new Event('input'));
    const previousSubmit = panel.querySelector<HTMLButtonElement>('.primary-action')!;
    fixture.componentRef.setInput('targets', [offer]);
    fixture.detectChanges();
    expect(panel.open).toBe(false);
    expect(flag.getAttribute('aria-expanded')).toBe('false');
    previousSubmit.click();
    http.expectNone(() => true);
    flag.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(panel.querySelectorAll('select')).toHaveLength(1);
    expect(panel.querySelector('textarea')?.value).toBe('');
    fixture.componentRef.setInput('targets', []);
    fixture.detectChanges();
    expect(root.querySelector('button')).toBeNull();
    expect(panel.open).toBe(false);
  });
  it('ignores a late response for another item and excludes catalogue photos', () => {
    const fixture = TestBed.createComponent(SubjectReport);
    const catalogue: ReportTarget = {
      kind: 'showcase_photo',
      identity: '/api/v1/catalogue/images/' + id,
    };
    fixture.componentRef.setInput('targets', [offer, catalogue]);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const panel = mockDialog(root);
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(panel.querySelectorAll('select')).toHaveLength(1);
    panel.querySelector<HTMLButtonElement>('.primary-action')!.click();
    const previous = http.expectOne('/api/v1/community/reports/offer/' + id);
    fixture.componentRef.setInput('targets', [photo(secondId)]);
    fixture.detectChanges();
    expect(panel.open).toBe(false);
    root.querySelector('button')!.click();
    fixture.detectChanges();
    previous.flush({});
    fixture.detectChanges();
    expect(panel.textContent).not.toContain('Report received');
    panel.querySelector<HTMLButtonElement>('.primary-action')!.click();
    http.expectOne('/api/v1/community/reports/showcase_photo/' + secondId).flush({});
    fixture.componentRef.setInput('targets', [catalogue]);
    fixture.detectChanges();
    expect(root.querySelector('button')).toBeNull();
  });
  it('requires an explicit decision after opening evidence, including after cancellation', () => {
    const fixture = TestBed.createComponent(ModerationDecisions);
    fixture.componentRef.setInput('adminView', true);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const queue = '/api/v1/moderation/appeals?offset=0&closed=false';
    const record = {
      channel: 'community',
      report_id: id,
      kind: 'post',
      outcome: 'no_action',
      resolved_at: '2026-01-03T11:00:00Z',
      basis: 'wrong_context',
      may_review: true,
    };
    http.expectOne(queue).flush([record]);
    fixture.detectChanges();
    function choose() {
      root.querySelector<HTMLButtonElement>('article button')!.click();
      http.expectOne('/api/v1/moderation/community-reports/' + id).flush({ evidence_body: 'Post' });
      fixture.detectChanges();
      const confirm = root.querySelector<HTMLButtonElement>('article .primary-action')!;
      expect(confirm.disabled).toBe(true);
      expect(root.querySelector('.review-options :checked')).toBeNull();
      root.querySelector<HTMLInputElement>('input[value="context_confirmed"]')!.click();
      fixture.detectChanges();
      expect(confirm.disabled).toBe(false);
      return confirm;
    }
    choose();
    root.querySelector<HTMLButtonElement>('article .controls .secondary-action')!.click();
    fixture.detectChanges();
    const url = '/api/v1/moderation/appeals/community/' + id + '/decide';
    http.expectNone(url);
    choose().click();
    const sent = http.expectOne(url);
    expect(sent.request.body).toEqual({ decision: 'upheld', explanation: 'context_confirmed' });
    sent.flush({ ...record, ...sent.request.body });
    http.expectOne(queue).flush([]);
    fixture.detectChanges();
    expect(root.querySelector('article')).toBeNull();
  });
  it('keeps private decisions collapsed and sends an appeal only on explicit request', () => {
    const fixture = TestBed.createComponent(ModerationDecisions);
    fixture.detectChanges();
    http.expectNone('/api/v1/me/moderation-decisions?offset=0');
    const root = fixture.nativeElement as HTMLElement;
    const details = root.querySelector('details')!;
    details.open = true;
    details.dispatchEvent(new Event('toggle'));
    const record = {
      channel: 'community',
      report_id: id,
      kind: 'profile',
      outcome: 'no_action',
      resolved_at: '2026-01-03T11:00:00Z',
    };
    http.expectOne('/api/v1/me/moderation-decisions?offset=0').flush([record]);
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('article button')!.click();
    fixture.detectChanges();
    const request = root.querySelector<HTMLButtonElement>('article .primary-action')!;
    expect(request.disabled).toBe(true);
    root.querySelector<HTMLInputElement>('input[value="wrong_context"]')!.click();
    fixture.detectChanges();
    expect(request.disabled).toBe(false);
    request.click();
    const sent = http.expectOne('/api/v1/me/moderation-decisions/community/' + id + '/appeal');
    expect(sent.request.body).toEqual({ basis: 'wrong_context' });
    sent.flush({ ...record, basis: 'wrong_context' });
    fixture.detectChanges();
    expect(root.textContent).toContain('Review requested');
    expect(root.querySelector('article button')).toBeNull();
  });
});
