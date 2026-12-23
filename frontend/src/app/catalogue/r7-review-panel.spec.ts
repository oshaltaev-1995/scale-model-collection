import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { Subject, of } from 'rxjs';
import { vi } from 'vitest';

import {
  CatalogueMediaService,
  R7ReviewDetail,
  R7ReviewQueueItem,
  R7ReviewQueuePage,
} from '../core/catalogue-media.service';
import { ThemeService } from '../core/theme.service';
import { R7ReviewPanel } from './r7-review-panel';

describe('R7ReviewPanel', () => {
  let api: {
    listR7ReviewCandidates: ReturnType<typeof vi.fn>;
    getR7ReviewCandidate: ReturnType<typeof vi.fn>;
    recommendR7Candidate: ReturnType<typeof vi.fn>;
    approveR7Candidate: ReturnType<typeof vi.fn>;
    rejectR7Candidate: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      listR7ReviewCandidates: vi.fn(() => of(queuePage())),
      getR7ReviewCandidate: vi.fn(() => of(detail())),
      recommendR7Candidate: vi.fn(() => of({ recommendation: recommendation(), replayed: false })),
      approveR7Candidate: vi.fn(() => of({ status: 'approved' })),
      rejectR7Candidate: vi.fn(() => of({ status: 'rejected' })),
      errorMessage: vi.fn(() => 'The candidate changed.'),
    };
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'r7', component: R7ReviewPanel }]),
        { provide: CatalogueMediaService, useValue: api },
        { provide: ThemeService, useValue: { effective: signal('light') } },
      ],
    }).compileComponents();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('explains an empty R7 queue and links to the manual image audit', async () => {
    api.listR7ReviewCandidates.mockReturnValue(of({ ...queuePage(), items: [], total: 0 }));
    const harness = await RouterTestingHarness.create('/r7');
    harness.detectChanges();
    const root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain(
      'Check prepared images before they are used in the Catalogue.',
    );
    expect(root.textContent).toContain('Administrators can leave a recommendation.');
    expect(root.textContent).toContain('Only the designated owner can approve or reject an image.');
    expect(root.textContent).not.toContain('prepared through the R7 workflow');
    expect(root.querySelector('a')?.getAttribute('href')).toBe(
      '/catalogue/media-review?view=images',
    );
    expect(api.recommendR7Candidate).not.toHaveBeenCalled();
    expect(api.approveR7Candidate).not.toHaveBeenCalled();
  });

  it('keeps the state filters, count and refresh in the same toolbar above a prepared card', async () => {
    const harness = await RouterTestingHarness.create('/r7');
    harness.detectChanges();
    const root = harness.routeNativeElement as HTMLElement;
    const tools = root.querySelector('.queue-tools')!;
    expect(tools.querySelector('[aria-pressed="true"]')?.textContent).toContain('To review');
    expect(tools.querySelector('[aria-live="polite"]')?.textContent).toMatch(/Candidates:\s+1/u);
    const refresh = [...tools.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Refresh',
    )!;
    refresh.click();
    expect(api.listR7ReviewCandidates).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.candidate-card img')).not.toBeNull();
  });

  it('keeps recommendation advisory and exposes no Owner mutation control to a Reviewer', async () => {
    const harness = await RouterTestingHarness.create('/r7');
    harness.detectChanges();
    const open =
      harness.routeNativeElement?.querySelector<HTMLButtonElement>('.candidate-card button');
    open?.click();
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    harness.detectChanges();

    const root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('Reviewer recommendation');
    expect(root.textContent).toContain('This does not approve, select or publish the image.');
    expect(root.textContent).not.toContain('Approve candidate');
    const editor = root.querySelector<HTMLAnchorElement>('.editor-link')!;
    const editorUrl = new URL(editor.href);
    expect(editorUrl.pathname).toContain('/catalogue/manage/items/' + detail().catalogue_item_id);
    expect(editorUrl.searchParams.get('candidate')).toBe(MEDIA_ID);
    expect(editorUrl.searchParams.get('return')).toBe('/r7?r7_candidate=' + REGISTRATION_ID);

    const reason = root.querySelector<HTMLTextAreaElement>('textarea');
    expect(reason).toBeTruthy();
    reason!.value = 'The model and exact prepared image match.';
    reason!.dispatchEvent(new Event('input'));
    harness.detectChanges();
    root.querySelector<HTMLButtonElement>('.recommendation-panel button')?.click();
    expect(api.recommendR7Candidate).toHaveBeenCalledWith(
      REGISTRATION_ID,
      'ab'.repeat(32),
      'recommend_approve',
      'The model and exact prepared image match.',
    );
    expect(api.approveR7Candidate).not.toHaveBeenCalled();
    expect(api.rejectR7Candidate).not.toHaveBeenCalled();
  });

  it('moves focus only after the rendered detail is settled', async () => {
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      frames.push(callback);
      return frames.length;
    });
    const harness = await RouterTestingHarness.create('/r7');
    harness.detectChanges();
    harness.routeNativeElement?.querySelector<HTMLButtonElement>('.candidate-card button')?.click();
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    harness.detectChanges();

    for (let index = 0; frames.length && index < 20; index += 1) frames.shift()?.(0);
    expect(document.activeElement?.id).toBe('r7-review-detail-heading');
  });

  it('lets the bound Owner make an explicit decision without manufacturing a recommendation', async () => {
    api.getR7ReviewCandidate.mockReturnValue(
      of(
        detail({
          recommendation_allowed: false,
          owner_decision_allowed: true,
          recommendation: null,
          history: [],
        }),
      ),
    );
    const harness = await RouterTestingHarness.create(`/r7?r7_candidate=${REGISTRATION_ID}`);
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    harness.detectChanges();
    const root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('No Reviewer recommendation has been recorded.');
    expect(root.textContent).not.toContain('Save recommendation');

    const reason = root.querySelector<HTMLTextAreaElement>('textarea');
    reason!.value = 'Owner reviewed the exact candidate.';
    reason!.dispatchEvent(new Event('input'));
    harness.detectChanges();
    [...root.querySelectorAll<HTMLButtonElement>('.owner-actions button')]
      .find((button) => button.textContent?.includes('Approve'))
      ?.click();
    expect(api.approveR7Candidate).toHaveBeenCalledWith(
      MEDIA_ID,
      'ab'.repeat(32),
      'Owner reviewed the exact candidate.',
    );
    expect(api.recommendR7Candidate).not.toHaveBeenCalled();
  });

  it('renders terminal Owner history without actionable fingerprint controls', async () => {
    api.getR7ReviewCandidate.mockReturnValue(
      of(
        detail({
          actionable: false,
          media_status: 'rejected',
          review_fingerprint: null,
          recommendation_allowed: false,
          owner_decision_allowed: false,
          owner_decision: {
            outcome: 'rejected',
            reason: 'Owner retained the immutable decision.',
            created_at: '2026-11-03T10:05:00Z',
          },
          history: [recommendation()],
        }),
      ),
    );
    const harness = await RouterTestingHarness.create(`/r7?r7_candidate=${REGISTRATION_ID}`);
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    harness.detectChanges();

    const root = harness.routeNativeElement as HTMLElement;
    expect(root.textContent).toContain('Rejected by Owner');
    expect(root.textContent).toContain('Owner retained the immutable decision.');
    expect(root.textContent).toContain('The candidate matches.');
    const times = [...root.querySelectorAll('time')];
    expect(times).toHaveLength(2);
    for (const time of times) {
      expect(time.getAttribute('datetime')).toMatch(/^2026-11-03T/);
      expect(time.textContent).not.toBe(time.getAttribute('datetime'));
      expect(time.textContent).toContain('2026');
    }
    expect(root.querySelector('.owner-actions')).toBeNull();
    expect(root.querySelector('.recommendation-panel')).toBeNull();
  });

  it('fences an obsolete queue response after the applied state changes', async () => {
    const oldRequest = new Subject<R7ReviewQueuePage>();
    api.listR7ReviewCandidates
      .mockReturnValueOnce(oldRequest.asObservable())
      .mockReturnValueOnce(of(queuePage({ items: [queueItem({ name: 'Decided candidate' })] })));
    const harness = await RouterTestingHarness.create('/r7');
    harness.detectChanges();
    const decided = [
      ...(harness.routeNativeElement?.querySelectorAll<HTMLButtonElement>('.segmented button') ??
        []),
    ].find((button) => button.textContent?.includes('Decided'));
    decided?.click();
    await vi.waitFor(() => expect(api.listR7ReviewCandidates).toHaveBeenCalledTimes(2));
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain('Decided candidate');

    oldRequest.next(queuePage({ items: [queueItem({ name: 'Obsolete candidate' })] }));
    oldRequest.complete();
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).not.toContain('Obsolete candidate');
    expect(harness.routeNativeElement?.textContent).toContain('Decided candidate');
  });

  it('restores the queue URL and row focus target when Escape closes detail', async () => {
    await RouterTestingHarness.create(`/r7?r7_candidate=${REGISTRATION_ID}`);
    const router = TestBed.inject(Router);
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await vi.waitFor(() => expect(router.url).toBe('/r7'));
  });

  it('keeps candidate detail when Escape belongs to a foreground modal or inactive workspace', async () => {
    const harness = await RouterTestingHarness.create(`/r7?r7_candidate=${REGISTRATION_ID}`);
    const router = TestBed.inject(Router);
    await vi.waitFor(() => expect(api.getR7ReviewCandidate).toHaveBeenCalledOnce());
    const host = harness.routeNativeElement!;
    const navigate = vi.spyOn(router, 'navigate');
    host.setAttribute('inert', '');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(navigate).not.toHaveBeenCalled();
    expect(router.url).toContain(`r7_candidate=${REGISTRATION_ID}`);
    host.removeAttribute('inert');
    const modal = document.createElement('aside');
    modal.setAttribute('aria-modal', 'true');
    document.body.append(modal);
    try {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      expect(navigate).not.toHaveBeenCalled();
      expect(router.url).toContain(`r7_candidate=${REGISTRATION_ID}`);
    } finally {
      modal.remove();
    }
    const information = document.createElement('app-info-disclosure');
    information.innerHTML = '<div class="info-popover" role="note">Optional information</div>';
    document.body.append(information);
    try {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      expect(navigate).not.toHaveBeenCalled();
    } finally {
      information.remove();
    }
    const consumed = new KeyboardEvent('keydown', { key: 'Escape', cancelable: true });
    consumed.preventDefault();
    document.dispatchEvent(consumed);
    expect(navigate).not.toHaveBeenCalled();
    expect(router.url).toContain(`r7_candidate=${REGISTRATION_ID}`);
  });
});

const REGISTRATION_ID = '10000000-0000-4000-8000-000000000701';
const MEDIA_ID = '10000000-0000-4000-8000-000000000702';

function recommendation() {
  return {
    id: '10000000-0000-4000-8000-000000000703',
    outcome: 'recommend_approve' as const,
    reason: 'The candidate matches.',
    created_at: '2026-11-03T10:00:00Z',
    current_for_context: true,
  };
}

function queueItem(overrides: Partial<R7ReviewQueueItem> = {}): R7ReviewQueueItem {
  return {
    registration_id: REGISTRATION_ID,
    catalogue_media_id: MEDIA_ID,
    catalogue_item_id: '10000000-0000-4000-8000-000000000704',
    manufacturer: 'Moskvitch',
    name: 'Moskvitch 408',
    media_status: 'pending_review',
    content_kind: 'prototype_illustration',
    created_at: '2026-11-03T10:00:00Z',
    actionable: true,
    blocker: null,
    preview_url: '/preview.jpg',
    recommendation: null,
    ...overrides,
  };
}

function queuePage(overrides: Partial<R7ReviewQueuePage> = {}): R7ReviewQueuePage {
  return {
    items: [queueItem()],
    next_cursor: null,
    page_size: 24,
    total: 1,
    ...overrides,
  };
}

function detail(overrides: Partial<R7ReviewDetail> = {}): R7ReviewDetail {
  return {
    ...queueItem(),
    review_fingerprint: 'ab'.repeat(32),
    byte_size: 1234,
    width: 1200,
    height: 800,
    attribution_required: false,
    public_attribution: null,
    technical_qa: 'pass',
    factual_visual_qa: 'pass',
    reference_count: 2,
    recommendation_allowed: true,
    owner_decision_allowed: false,
    history: [],
    owner_decision: null,
    ...overrides,
  };
}
