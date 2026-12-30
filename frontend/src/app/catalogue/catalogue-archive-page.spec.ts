import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import {
  AuthoringItemQuery,
  AuthoringRecord,
  CatalogueAuthoringKind,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import { CatalogueArchivePage } from './catalogue-archive-page';

const MAKER: AuthoringRecord = {
  id: 'maker-a',
  name: 'Archived maker',
  editorial_state: 'archived',
  lock_version: 7,
};
const SERIES: AuthoringRecord = {
  id: 'series-a',
  name: 'Archived series',
  manufacturer_id: MAKER.id,
  editorial_state: 'archived',
  lock_version: 4,
};
const MODEL: AuthoringRecord = {
  id: 'model-a',
  name: 'Archived model',
  manufacturer_id: MAKER.id,
  series_id: SERIES.id,
  editorial_state: 'archived',
  lock_version: 9,
};

describe('CatalogueArchivePage', () => {
  let fixture: ComponentFixture<CatalogueArchivePage>;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let data: Record<CatalogueAuthoringKind, AuthoringRecord[]>;
  let api: {
    list: ReturnType<typeof vi.fn>;
    listItemsPage: ReturnType<typeof vi.fn>;
    action: ReturnType<typeof vi.fn>;
    isConflict: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  let navigate: ReturnType<typeof vi.spyOn>;

  async function render(params: Record<string, string> = {}, owner = true): Promise<HTMLElement> {
    query = new BehaviorSubject(convertToParamMap(params));
    data = {
      manufacturers: [
        MAKER,
        { ...MAKER, id: 'published-maker', name: 'Public maker', editorial_state: 'published' },
      ],
      series: [SERIES],
      items: [MODEL],
    };
    api = {
      list: vi.fn((kind: CatalogueAuthoringKind, search: string) =>
        of(
          data[kind].filter(
            (record) => !search || record.name.toLowerCase().includes(search.toLowerCase()),
          ),
        ),
      ),
      listItemsPage: vi.fn((input: AuthoringItemQuery) => {
        const records = data.items.filter(
          (record) =>
            record.editorial_state === input.editorialState &&
            (!input.q || record.name.toLowerCase().includes(input.q.toLowerCase())),
        );
        const start = ((input.page ?? 1) - 1) * (input.pageSize ?? 24);
        return of({
          items: records.slice(start, start + (input.pageSize ?? 24)),
          page: input.page,
          page_size: input.pageSize,
          total: records.length,
        });
      }),
      action: vi.fn((kind: CatalogueAuthoringKind, record: AuthoringRecord) => {
        data[kind] = data[kind].filter((row) => row.id !== record.id);
        return of({
          ...record,
          editorial_state: 'published',
          lock_version: record.lock_version + 1,
        });
      }),
      isConflict: vi.fn((error) => error instanceof HttpErrorResponse && error.status === 412),
      errorMessage: vi.fn(
        () => 'This record changed in another session. Reload it before saving again.',
      ),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueArchivePage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: signal({ is_owner_admin: owner }) } },
        { provide: CatalogueAuthoringService, useValue: api },
        { provide: ActivatedRoute, useValue: { queryParamMap: query } },
      ],
    }).compileComponents();
    navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(CatalogueArchivePage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  afterEach(() => TestBed.resetTestingModule());

  function openRestore(root: HTMLElement): void {
    root.querySelector<HTMLButtonElement>('.record-actions button')!.click();
    fixture.detectChanges();
  }

  it('lists only archived records and explains publication and non-cascading dependencies', async () => {
    const root = await render();
    expect(root.textContent).toContain('Catalogue archive');
    expect(root.querySelectorAll('.archive-records > li')).toHaveLength(1);
    expect(root.textContent).toContain(MAKER.name);
    expect(root.textContent).not.toContain('Public maker');
    expect(root.querySelector('.archive-help')).toBeNull();
    expect(root.querySelector('.archive-count')?.textContent?.trim()).toBe('1');
    root.querySelector<HTMLButtonElement>('app-info-disclosure button')!.click();
    fixture.detectChanges();
    expect(root.textContent).toContain('Archive models first');
    expect(root.textContent).toContain('Each record is published separately');
    expect(api.list).toHaveBeenCalledWith('manufacturers', '');
    expect(api.listItemsPage).not.toHaveBeenCalled();
    expect(root.querySelector('a[href="/admin"]')).not.toBeNull();
  });

  it('loads archived models through the bounded server filter and keeps editor return context', async () => {
    const root = await render({ kind: 'items', q: '  model  ', page: '1' });
    expect(api.listItemsPage).toHaveBeenCalledExactlyOnceWith({
      editorialState: 'archived',
      q: 'model',
      page: 1,
      pageSize: 24,
    });
    expect(api.list).not.toHaveBeenCalled();
    fixture.detectChanges();
    const editor = root.querySelector<HTMLAnchorElement>('.record-actions a')!;
    expect(editor.getAttribute('href')).toBe(
      '/catalogue/manage/items/model-a?edit=1&return=%2Fadmin%2Fcatalogue-archive%3Fkind%3Ditems%26q%3Dmodel',
    );
  });

  it('distinguishes no archived records from a search with no matches', async () => {
    const root = await render({ kind: 'manufacturers', q: 'nothing' });
    expect(root.textContent).toContain('No archived records match this search.');
    expect(root.textContent).not.toContain('No archived records in this category.');
    root.querySelector<HTMLButtonElement>('.search-clear')!.click();
    expect(navigate).toHaveBeenLastCalledWith(['/admin/catalogue-archive'], {
      queryParams: { kind: 'manufacturers', q: null },
    });
    data.manufacturers = [];
    query.next(convertToParamMap({ kind: 'manufacturers' }));
    fixture.detectChanges();
    expect(root.textContent).toContain('No archived records in this category.');
  });

  it('returns keyboard focus to the same record after cancelling restore', async () => {
    const root = await render();
    const trigger = root.querySelector<HTMLButtonElement>('.restore-action')!;
    trigger.focus();
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[data-dialog-initial-focus]')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(document.activeElement).toBe(trigger);
    expect(api.action).not.toHaveBeenCalled();
  });

  it('restores with the observed version only after explicit publish confirmation', async () => {
    const root = await render();
    openRestore(root);
    expect(api.action).not.toHaveBeenCalled();
    const dialog = root.querySelector('[role=dialog]')!;
    expect(dialog.textContent).toContain('Restore and publish this record?');
    expect(dialog.textContent).toContain('Only this record will return');
    dialog.querySelector<HTMLButtonElement>('.dialog-actions .primary')!.click();
    fixture.detectChanges();
    expect(api.action).toHaveBeenCalledExactlyOnceWith(
      'manufacturers',
      expect.objectContaining({ id: MAKER.id, lock_version: 7, editorial_state: 'archived' }),
      'publish',
    );
    expect(root.querySelector('[role=dialog]')).toBeNull();
    expect(root.textContent).toContain('Record restored to the Catalogue.');
    expect(root.querySelector('.record-actions')).toBeNull();
  });

  it('keeps blocked child records archived and does not restore parents automatically', async () => {
    const root = await render({ kind: 'items' });
    api.action.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'CATALOGUE_PARENT_NOT_PUBLISHED' } },
          }),
      ),
    );
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=alert]')?.textContent).toContain(
      'Restore the manufacturer first',
    );
    expect(root.querySelector('[role=dialog]')).not.toBeNull();
    expect(api.action).toHaveBeenCalledExactlyOnceWith(
      'items',
      expect.objectContaining({ id: MODEL.id }),
      'publish',
    );
    expect(root.textContent).not.toContain('Record restored to the Catalogue.');
  });

  it('requires a list reload and a fresh review after a version conflict', async () => {
    const root = await render();
    api.action.mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 412 })));
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    expect(api.action).toHaveBeenCalledTimes(1);
    expect(root.querySelector('[role=dialog]')?.textContent).toContain('Reload latest version');
    data.manufacturers = [{ ...MAKER, lock_version: 12, name: 'Updated archived maker' }];
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=dialog]')).toBeNull();
    expect(root.textContent).toContain('Updated archived maker');
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    expect(api.action).toHaveBeenLastCalledWith(
      'manufacturers',
      expect.objectContaining({ lock_version: 12 }),
      'publish',
    );
  });

  it('returns to the previous archive page after restoring its last record', async () => {
    const root = await render({ kind: 'items' });
    data.items = Array.from({ length: 25 }, (_, index) => ({
      ...MODEL,
      id: `model-${index}`,
      name: `Archived model ${index}`,
    }));
    query.next(convertToParamMap({ kind: 'items', page: '2' }));
    fixture.detectChanges();
    expect(root.textContent).toContain('Archived model 24');
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    expect(navigate).toHaveBeenLastCalledWith(['/admin/catalogue-archive'], {
      queryParams: { kind: 'items', q: null, page: null },
      replaceUrl: true,
    });
    expect(api.list).not.toHaveBeenCalled();
  });

  it('does not request private archive records for an ordinary account', async () => {
    const root = await render({}, false);
    expect(api.list).not.toHaveBeenCalled();
    expect(api.listItemsPage).not.toHaveBeenCalled();
    expect(api.action).not.toHaveBeenCalled();
    expect(root.querySelector('form')).toBeNull();
    expect(root.querySelector('.record-actions')).toBeNull();
  });

  it('does not apply a late restore response after navigation to another category', async () => {
    const root = await render();
    const response = new Subject<AuthoringRecord>();
    api.action.mockReturnValueOnce(response);
    openRestore(root);
    root.querySelector<HTMLButtonElement>('[role=dialog] .primary')!.click();
    fixture.detectChanges();
    query.next(convertToParamMap({ kind: 'series' }));
    fixture.detectChanges();
    response.next({ ...MAKER, editorial_state: 'published' });
    response.complete();
    fixture.detectChanges();
    expect(root.textContent).toContain(SERIES.name);
    expect(root.querySelector('[role=dialog]')).toBeNull();
    expect(root.textContent).not.toContain('Record restored to the Catalogue.');
    expect(root.querySelector<HTMLButtonElement>('.record-actions button')?.disabled).toBe(false);
  });
});
