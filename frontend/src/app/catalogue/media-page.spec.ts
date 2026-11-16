import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueMediaPage } from './media-page';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueMediaService } from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';

describe('CatalogueMediaPage', () => {
  let fixture: ComponentFixture<CatalogueMediaPage>;
  let queryParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let api: {
    listMine: ReturnType<typeof vi.fn>;
    createUploadIntent: ReturnType<typeof vi.fn>;
    finalize: ReturnType<typeof vi.fn>;
    withdraw: ReturnType<typeof vi.fn>;
    selectCandidate: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    queryParams = new BehaviorSubject(convertToParamMap({ catalogueItemId: 'catalogue-a' }));
    api = {
      listMine: vi.fn(() => of({ items: [], page: 1, page_size: 20, total: 0 })),
      createUploadIntent: vi.fn(),
      finalize: vi.fn(),
      withdraw: vi.fn(),
      selectCandidate: vi.fn(),
      errorMessage: vi.fn(() => 'Could not submit image'),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaPage],
      providers: [
        provideRouter([]),
        { provide: CatalogueMediaService, useValue: api },
        {
          provide: CatalogueAuthoringService,
          useValue: {
            listItems: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem: () => of({ manufacturer: { name: 'Тантал' }, name: 'ВАЗ-2102' }),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: { queryParamMap: queryParams.value },
            queryParamMap: queryParams,
          },
        },
      ],
    }).compileComponents();
    vi.spyOn(TestBed.inject(Router), 'url', 'get').mockReturnValue(
      '/catalogue/media?catalogueItemId=catalogue-a',
    );
    fixture = TestBed.createComponent(CatalogueMediaPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('clearly separates shared Catalogue submission and leaves confirmation unchecked', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('not a private item photo');
    expect(root.textContent).toContain('“Official” or “found online” is not enough');
    expect(root.textContent).toContain('Тантал · ВАЗ-2102');
    const confirmation = root.querySelector<HTMLInputElement>('[name="rightsConfirmed"]');
    expect(confirmation?.checked).toBe(false);
    const submit = root.querySelector<HTMLButtonElement>('button[type="submit"]');
    expect(submit?.disabled).toBe(true);
  });

  it('reveals basis-specific licensed evidence fields', () => {
    const root = fixture.nativeElement as HTMLElement;
    const select = root.querySelector<HTMLSelectElement>('[name="rightsBasis"]');
    if (!select) throw new Error('Missing rights basis');
    select.value = 'licensed';
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(root.querySelector('[name="licenceName"]')).not.toBeNull();
    expect(root.querySelector('[name="licenceUrl"]')).not.toBeNull();
    expect(root.querySelector('[name="permissionReference"]')).toBeNull();
  });

  it('requires explicit generated-illustration scope and evidence', () => {
    const root = fixture.nativeElement as HTMLElement;
    const kind = root.querySelector<HTMLSelectElement>('[name="contentKind"]');
    if (!kind) throw new Error('Missing content kind');
    kind.value = 'prototype_illustration';
    kind.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();

    expect(root.querySelector('[name="prototypeGranularity"]')).not.toBeNull();
    expect(root.querySelector('option[value="generated"]')).not.toBeNull();
    expect(root.querySelector<HTMLSelectElement>('[name="rightsBasis"]')?.value).toBe('generated');
    expect(root.querySelector<HTMLTextAreaElement>('[name="evidenceNote"]')?.required).toBe(true);
  });

  it('requests the next bounded page for the exact target and keeps the loaded card on image failure', () => {
    const row = {
      id: 'first',
      target: { id: 'catalogue-a', manufacturer: 'Тантал', name: 'First model' },
      status: 'withdrawn',
      derivatives: [{ kind: 'thumbnail', url: '/broken.webp' }],
    };
    const second = {
      ...row,
      id: 'second',
      target: { ...row.target, name: 'Next model' },
      derivatives: [],
    };
    api.listMine.mockImplementation((page: number) =>
      of({ items: page === 2 ? [second] : [row], page, page_size: 1, total: 2 }),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(CatalogueMediaPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(api.listMine).toHaveBeenLastCalledWith(1, 'catalogue-a');

    root.querySelector('.submission-list img')?.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(root.querySelector('.submission-list img')).toBeNull();
    expect(root.querySelector('.submission-list')?.textContent).toContain('First model');

    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    root.querySelector<HTMLButtonElement>('.submission-pagination button:last-child')?.click();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        queryParams: { submissions_page: 2 },
        queryParamsHandling: 'merge',
      }),
    );
    expect(api.listMine).toHaveBeenLastCalledWith(1, 'catalogue-a');
    queryParams.next(convertToParamMap({ catalogueItemId: 'catalogue-a', submissions_page: 2 }));
    fixture.detectChanges();
    expect(api.listMine).toHaveBeenLastCalledWith(2, 'catalogue-a');
    expect(root.querySelector('.submission-list')?.textContent).toContain('Next model');
    expect(root.querySelector('.submission-list')?.textContent).not.toContain('First model');
  });

  it('reads the page from a return URL and resumes the exact page after re-entering the library', () => {
    api.listMine.mockImplementation((page: number) =>
      of({ items: [], page, page_size: 20, total: 45 }),
    );
    fixture.destroy();
    queryParams.next(convertToParamMap({ catalogueItemId: 'catalogue-a', submissions_page: 2 }));
    fixture = TestBed.createComponent(CatalogueMediaPage);
    fixture.detectChanges();
    expect(api.listMine).toHaveBeenLastCalledWith(2, 'catalogue-a');
    queryParams.next(
      convertToParamMap({ catalogueItemId: 'catalogue-a', submissions_page: 2, ignored: 'change' }),
    );
    expect(api.listMine.mock.calls.filter(([page]) => page === 2)).toHaveLength(1);
    queryParams.next(convertToParamMap({ catalogueItemId: 'catalogue-a' }));
    expect(api.listMine).toHaveBeenLastCalledWith(1, 'catalogue-a');
  });

  it('shows the selected candidate and its next step after selection and reopening', async () => {
    const original = {
      id: 'original',
      target: { id: 'catalogue-a', manufacturer: 'Тантал', name: 'ВАЗ-2102' },
      status: 'approved',
      rights_basis: 'own_work',
      derivatives: [],
      is_primary: true,
      is_selected: true,
    };
    const replacement = {
      ...original,
      id: 'replacement',
      is_primary: false,
      is_selected: false,
      review_reason: 'Owner Quick Publish authorization 12345678-1234-1234-1234-123456789abc',
    };
    const selected = { ...replacement, is_selected: true };
    const page = (items: object[]) => ({ items, page: 1, page_size: 20, total: 2 });
    const refresh = new Subject<ReturnType<typeof page>>();
    api.listMine
      .mockReturnValueOnce(of(page([original, replacement])))
      .mockReturnValueOnce(refresh)
      .mockReturnValue(of(page([{ ...original, is_selected: false }, selected])));
    api.selectCandidate.mockReturnValue(of(selected));

    fixture.destroy();
    fixture = TestBed.createComponent(CatalogueMediaPage);
    fixture.detectChanges();
    const rows = () => Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('li'));
    expect(rows()[0].textContent).toContain('Candidate selected');
    expect(rows()[1].textContent).not.toContain('Owner Quick Publish authorization');
    expect(rows()[1].querySelector('app-info-disclosure')).not.toBeNull();
    const selectButton = Array.from(rows()[1].querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Select this candidate',
    );
    expect(selectButton).toBeDefined();
    selectButton!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const assertSelectedReplacement = () => {
      expect(rows()[0].textContent).toContain('Select this candidate');
      expect(rows()[1].textContent).toContain('Candidate selected');
      expect(rows()[1].textContent).not.toContain('Select this candidate');
      expect(rows()[1].querySelector('a')?.getAttribute('href')).toBe(
        '/catalogue/manage/items/catalogue-a?candidate=replacement&return=%2Fcatalogue%2Fmedia%3FcatalogueItemId%3Dcatalogue-a',
      );
    };
    expect(api.selectCandidate).toHaveBeenCalledExactlyOnceWith('replacement');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Candidate selected. Confirm that this image matches the model before publishing.',
    );
    assertSelectedReplacement();
    refresh.error(new Error('Temporary refresh error'));
    fixture.detectChanges();
    assertSelectedReplacement();

    fixture.destroy();
    fixture = TestBed.createComponent(CatalogueMediaPage);
    fixture.detectChanges();
    assertSelectedReplacement();
  });

  it('continues polling another upload after selection supersedes a pending poll response', () => {
    const ready = {
      id: 'ready',
      target: { id: 'catalogue-a', manufacturer: 'Тантал', name: 'ВАЗ-2102' },
      status: 'approved',
      derivatives: [],
      is_selected: false,
    };
    const processing = { ...ready, id: 'processing', status: 'processing' };
    const selected = { ...ready, is_selected: true };
    const page = (items: object[]) => ({ items, page: 1, page_size: 20, total: 2 });
    const obsoletePoll = new Subject<ReturnType<typeof page>>();
    api.listMine
      .mockReturnValueOnce(of(page([ready, processing])))
      .mockReturnValueOnce(obsoletePoll)
      .mockReturnValueOnce(of(page([selected, processing])))
      .mockReturnValueOnce(of(page([selected, { ...processing, status: 'pending_review' }])));
    api.selectCandidate.mockReturnValue(of(selected));

    vi.useFakeTimers();
    try {
      // This is the same poll entry used after a successful upload.
      (
        fixture.componentInstance as unknown as { loadSubmissions(poll: boolean): void }
      ).loadSubmissions(true);
      fixture.detectChanges();
      vi.advanceTimersByTime(1500);

      const root = fixture.nativeElement as HTMLElement;
      const select = Array.from(root.querySelectorAll('.submission-list button')).find(
        (button): button is HTMLButtonElement =>
          button instanceof HTMLButtonElement &&
          button.textContent?.trim() === 'Select this candidate',
      );
      expect(select).toBeDefined();
      select!.click();
      obsoletePoll.next(page([ready, processing]));
      vi.advanceTimersByTime(1500);
      fixture.detectChanges();
      expect(root.textContent).toContain('Pending review');
      expect(root.textContent).toContain('Candidate selected');
      expect(api.listMine).toHaveBeenCalledTimes(5);
      vi.advanceTimersByTime(1500);
      expect(api.listMine).toHaveBeenCalledTimes(5);
    } finally {
      vi.useRealTimers();
    }
  });
});
