import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { ContributionsPage } from './contributions-page';
import {
  CatalogueContribution,
  CatalogueContributionService,
} from '../core/catalogue-contribution.service';
import { AuthService, AuthUser } from '../core/auth.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';

const target: CatalogueItemReference = {
  id: 'catalogue-a',
  manufacturer: { id: 'maker-a', name: 'Тантал', created_at: '', updated_at: '' },
  brand: null,
  series: null,
  scale: { id: 'scale-a', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'ВАЗ-2102',
  article_number: 'С-СО-51Д',
  issue_number: 'A11',
  prototype_model: 'ВАЗ-2102',
  colour_name: null,
  release_date: null,
  created_at: '2026-09-01T00:00:00Z',
  updated_at: '2026-09-01T00:00:00Z',
  aliases: [],
};

function contribution(overrides: Partial<CatalogueContribution> = {}): CatalogueContribution {
  return {
    id: 'contribution-a',
    contributor_user_id: 'user-a',
    contribution_type: 'missing_item',
    target_catalogue_item_id: null,
    proposed: { manufacturer_name: 'Радон', name: 'Москвич-2141' },
    target_snapshot: null,
    explanation: 'Missing from Catalogue',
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
    create: ReturnType<typeof vi.fn>;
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
      targetId?: string;
      legacyTargetId?: string;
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
      create: vi.fn(() => of(contribution())),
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
        { provide: CatalogueService, useValue: { getItem: () => of(target) } },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              queryParamMap: {
                get: (key: string) => {
                  if (key === 'targetCatalogueItemId') return options.targetId ?? null;
                  if (key === 'catalogueItemId') return options.legacyTargetId ?? null;
                  return null;
                },
              },
            },
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(ContributionsPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }

  afterEach(() => TestBed.resetTestingModule());

  it('submits a typed missing-item proposal and keeps it pending', async () => {
    await configure();
    const element = fixture.nativeElement as HTMLElement;
    setInput(element, 'manufacturerName', 'Радон');
    setInput(element, 'name', 'Москвич-2141');
    setInput(element, 'explanation', 'Missing from the shared Catalogue');
    (element.querySelector('form') as HTMLFormElement).dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    fixture.detectChanges();

    expect(api.create).toHaveBeenCalledWith(
      expect.objectContaining({
        contribution_type: 'missing_item',
        proposed: expect.objectContaining({
          manufacturer_name: 'Радон',
          name: 'Москвич-2141',
        }),
      }),
    );
    expect(element.textContent).toContain('submitted for review');
    expect(element.textContent).toContain('Pending');
    expect(element.querySelector('.review-queue')).toBeNull();
  });

  it('shows the correction target and submits only proposed fields', async () => {
    await configure({ targetId: target.id });
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Current entry:');
    expect(element.textContent).toContain('Тантал · ВАЗ-2102');
    setInput(element, 'name', 'ВАЗ-2102 универсал');
    setInput(element, 'scaleDenominator', '');
    setInput(element, 'explanation', 'Documented designation');
    (element.querySelector('form') as HTMLFormElement).dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );

    expect(api.create).toHaveBeenCalledWith(
      expect.objectContaining({
        contribution_type: 'correction',
        target_catalogue_item_id: target.id,
        proposed: { name: 'ВАЗ-2102 универсал' },
      }),
    );
  });

  it('turns a legacy image-submission target into a normal correction proposal', async () => {
    await configure({ legacyTargetId: target.id });
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Suggest a correction');
    expect(element.textContent).toContain('Тантал · ВАЗ-2102');
    expect(element.querySelector('input[type="file"]')).toBeNull();
  });

  it('submits a missing-series proposal without inventing a Catalogue item', async () => {
    await configure();
    const element = fixture.nativeElement as HTMLElement;
    const proposalType = element.querySelector<HTMLSelectElement>('[name="proposalType"]');
    if (!proposalType) throw new Error('Missing proposal type');
    proposalType.value = 'missing_series';
    proposalType.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    setInput(element, 'manufacturerName', 'DeAgostini');
    setInput(element, 'seriesName', 'New series');
    setInput(element, 'explanation', 'Documented series identity');
    (element.querySelector('form') as HTMLFormElement).dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    expect(api.create).toHaveBeenCalledWith({
      contribution_type: 'missing_series',
      proposed: { manufacturer_name: 'DeAgostini', series_name: 'New series' },
      explanation: 'Documented series identity',
    });
  });

  it('renders outcomes and reviewer-only current-to-proposed decisions', async () => {
    const correction = contribution({
      contribution_type: 'correction',
      target_catalogue_item_id: target.id,
      proposed: { name: 'ВАЗ-2102 универсал' },
      target_snapshot: { name: 'ВАЗ-2102' },
    });
    const rejected = contribution({
      id: 'rejected-a',
      status: 'rejected',
      review_note: 'Evidence was insufficient.',
    });
    await configure({ reviewer: true, mine: [rejected], pending: [correction] });
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Evidence was insufficient.');
    expect(element.textContent).toContain('Review queue');
    expect(element.textContent).toContain('ВАЗ-2102');
    expect(element.textContent).toContain('ВАЗ-2102 универсал');

    const approve = [...element.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Approve'),
    ) as HTMLButtonElement;
    approve.click();
    expect(api.approve).toHaveBeenCalledWith(correction.id, undefined);
  });

  it('uses the same Catalogue management capability for Owner/Admin review', async () => {
    await configure({ owner: true, pending: [contribution()] });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Review queue');
    expect(api.listPending).toHaveBeenCalled();
  });

  it('requires a visible reason before rejection', async () => {
    const pending = contribution();
    await configure({ reviewer: true, pending: [pending] });
    const element = fixture.nativeElement as HTMLElement;
    const reject = [...element.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Reject'),
    ) as HTMLButtonElement;
    reject.click();
    fixture.detectChanges();
    expect(api.reject).not.toHaveBeenCalled();
    expect(element.querySelector('[role="alert"]')?.textContent).toContain('Enter a reason');
  });
});

function setInput(root: HTMLElement, name: string, value: string): void {
  const input = root.querySelector<HTMLInputElement | HTMLTextAreaElement>(`[name="${name}"]`);
  if (!input) throw new Error(`Missing input ${name}`);
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
