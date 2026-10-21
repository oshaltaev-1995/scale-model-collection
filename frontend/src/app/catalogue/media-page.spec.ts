import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueMediaPage } from './media-page';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueMediaService } from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';

describe('CatalogueMediaPage', () => {
  let fixture: ComponentFixture<CatalogueMediaPage>;
  let api: {
    listMine: ReturnType<typeof vi.fn>;
    createUploadIntent: ReturnType<typeof vi.fn>;
    finalize: ReturnType<typeof vi.fn>;
    withdraw: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      listMine: vi.fn(() => of({ items: [], page: 1, page_size: 20, total: 0 })),
      createUploadIntent: vi.fn(),
      finalize: vi.fn(),
      withdraw: vi.fn(),
      errorMessage: vi.fn(() => 'Could not submit image'),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueMediaPage],
      providers: [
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
            snapshot: { queryParamMap: { get: () => 'catalogue-a' } },
          },
        },
      ],
    }).compileComponents();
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
});
