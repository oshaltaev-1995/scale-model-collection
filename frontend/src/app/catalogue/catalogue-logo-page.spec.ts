import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueLogoService } from '../core/catalogue-logo.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueLogoPage } from './catalogue-logo-page';

describe('CatalogueLogoPage', () => {
  let fixture: ComponentFixture<CatalogueLogoPage>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogueLogoPage],
      providers: [
        provideRouter([]),
        {
          provide: CatalogueLogoService,
          useValue: {
            list: vi.fn(() => of([])),
            createUploadIntent: vi.fn(),
            finalize: vi.fn(),
            disable: vi.fn(),
          },
        },
        {
          provide: CatalogueAuthoringService,
          useValue: { list: vi.fn(() => of([])) },
        },
        {
          provide: CatalogueService,
          useValue: {
            listManufacturerGroups: vi.fn(() => of({ items: [], total: 0 })),
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueLogoPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('requires an explicit rights basis before activation', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector<HTMLSelectElement>('[name="logoRights"]')?.value).toBe('');
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);
  });

  it('requires author and visible attribution for a statutory exception', () => {
    const root = fixture.nativeElement as HTMLElement;
    const select = root.querySelector<HTMLSelectElement>('[name="logoRights"]');
    if (!select) throw new Error('Missing rights basis');
    select.value = 'statutory_exception';
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    expect(root.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);

    const author = root.querySelector<HTMLInputElement>('[name="logoAuthor"]');
    const attribution = root.querySelector<HTMLTextAreaElement>('[name="logoAttribution"]');
    if (!author || !attribution) throw new Error('Missing statutory evidence fields');
    author.value = 'Named author';
    author.dispatchEvent(new Event('input', { bubbles: true }));
    attribution.value = 'Named author · source.example';
    attribution.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();

    expect(root.textContent).toContain('File-specific legal note');
  });

  it('accepts generated local artwork provenance without inventing an external URL', () => {
    const root = fixture.nativeElement as HTMLElement;
    const select = root.querySelector<HTMLSelectElement>('[name="logoRights"]');
    if (!select) throw new Error('Missing rights basis');
    select.value = 'generated';
    select.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();

    const source = root.querySelector<HTMLInputElement>('[name="logoSource"]');
    expect(source?.required).toBe(false);
    expect(root.textContent).toContain('Optional for original local artwork');
  });
});
