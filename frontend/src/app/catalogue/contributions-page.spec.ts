import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { ContributionsPage } from './contributions-page';
import { AuthService, AuthUser } from '../core/auth.service';
import {
  CatalogueContribution,
  CatalogueContributionService,
} from '../core/catalogue-contribution.service';

function contribution(overrides: Partial<CatalogueContribution> = {}): CatalogueContribution {
  return {
    id: 'contribution-a',
    contributor_user_id: 'user-a',
    contribution_type: 'correction',
    target_catalogue_item_id: 'catalogue-a',
    proposed: { name: 'ВАЗ-2102 универсал' },
    target_snapshot: { name: 'ВАЗ-2102' },
    explanation: 'Historical sourced correction',
    evidence_url: null,
    evidence_reference: 'Original box',
    status: 'pending',
    reviewer_user_id: null,
    reviewed_at: null,
    review_note: null,
    resulting_catalogue_item_id: null,
    created_at: '2026-09-01T00:00:00Z',
    updated_at: '2026-09-01T00:00:00Z',
    likely_matches: [],
    ...overrides,
  };
}

describe('ContributionsPage', () => {
  let fixture: ComponentFixture<ContributionsPage>;
  let api: {
    listMine: ReturnType<typeof vi.fn>;
    listPending: ReturnType<typeof vi.fn>;
    withdraw: ReturnType<typeof vi.fn>;
    approve: ReturnType<typeof vi.fn>;
    reject: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  const user = signal<AuthUser | null>(null);

  async function configure(
    options: {
      reviewer?: boolean;
      owner?: boolean;
      mine?: CatalogueContribution[];
      pending?: CatalogueContribution[];
    } = {},
  ): Promise<void> {
    user.set({
      id: 'user-a',
      email: 'collector@example.com',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
      is_catalogue_reviewer: options.reviewer ?? false,
      is_owner_admin: options.owner ?? false,
    });
    api = {
      listMine: vi.fn(() =>
        of({ items: options.mine ?? [], page: 1, page_size: 24, total: options.mine?.length ?? 0 }),
      ),
      listPending: vi.fn(() =>
        of({
          items: options.pending ?? [],
          page: 1,
          page_size: 24,
          total: options.pending?.length ?? 0,
        }),
      ),
      withdraw: vi.fn((id: string) => of(contribution({ id, status: 'withdrawn' }))),
      approve: vi.fn((id: string) => of(contribution({ id, status: 'approved' }))),
      reject: vi.fn((id: string) => of(contribution({ id, status: 'rejected' }))),
      errorMessage: vi.fn(() => 'Could not complete action'),
    };
    await TestBed.configureTestingModule({
      imports: [ContributionsPage],
      providers: [
        provideRouter([]),
        { provide: CatalogueContributionService, useValue: api },
        { provide: AuthService, useValue: { user } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(ContributionsPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  afterEach(() => TestBed.resetTestingModule());

  it('keeps owner-scoped historical rows and withdrawal without a proposal form', async () => {
    const pending = contribution();
    await configure({ mine: [pending] });
    const element = fixture.nativeElement as HTMLElement;

    expect(element.textContent).toContain('Historical Catalogue contributions');
    expect(element.textContent).toContain('Catalogue records are maintained by Owner Admins');
    expect(element.textContent).toContain('ВАЗ-2102 универсал');
    expect(element.querySelector('form')).toBeNull();
    expect(element.querySelector('.review-queue')).toBeNull();
    expect(element.querySelector('a[href="/catalogue/manage"]')).toBeNull();

    click(element, 'Withdraw');
    expect(api.withdraw).toHaveBeenCalledWith(pending.id);
  });

  it('lets a reviewer inspect and reject but never render canonical approval', async () => {
    const pending = contribution();
    await configure({ reviewer: true, pending: [pending] });
    const element = fixture.nativeElement as HTMLElement;

    expect(element.textContent).toContain('Review queue');
    expect(element.textContent).toContain('ВАЗ-2102');
    expect(button(element, 'Approve')).toBeUndefined();
    setInput(element, `reviewNote-${pending.id}`, 'Evidence is insufficient.');
    click(element, 'Reject');
    expect(api.reject).toHaveBeenCalledWith(pending.id, 'Evidence is insufficient.');
    expect(api.approve).not.toHaveBeenCalled();
  });

  it('reserves final contribution approval for Owner Admin', async () => {
    const pending = contribution();
    await configure({ owner: true, pending: [pending] });
    const element = fixture.nativeElement as HTMLElement;

    expect(element.querySelector('a[href="/catalogue/manage"]')).not.toBeNull();
    click(element, 'Approve');
    expect(api.approve).toHaveBeenCalledWith(pending.id, undefined);
  });

  it('requires a visible reason before delegated rejection', async () => {
    await configure({ reviewer: true, pending: [contribution()] });
    const element = fixture.nativeElement as HTMLElement;

    click(element, 'Reject');
    fixture.detectChanges();
    expect(api.reject).not.toHaveBeenCalled();
    expect(element.querySelector('[role="alert"]')?.textContent).toContain('Enter a reason');
  });
});

function button(root: HTMLElement, text: string): HTMLButtonElement | undefined {
  return [...root.querySelectorAll('button')].find((value) => value.textContent?.includes(text));
}

function click(root: HTMLElement, text: string): void {
  const value = button(root, text);
  if (!value) throw new Error(`Missing button ${text}`);
  value.click();
}

function setInput(root: HTMLElement, name: string, value: string): void {
  const input =
    root.querySelector<HTMLTextAreaElement>(`[name="${name}"]`) ??
    root.querySelector<HTMLTextAreaElement>('textarea');
  if (!input) throw new Error(`Missing input ${name}`);
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
