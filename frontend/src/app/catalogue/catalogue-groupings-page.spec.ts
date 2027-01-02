import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';
import {
  CatalogueAuthoringService,
  CatalogueGroupingDetails,
} from '../core/catalogue-authoring.service';
import { CatalogueGroupingsPage } from './catalogue-groupings-page';

describe('CatalogueGroupingsPage', () => {
  async function render(selected = false) {
    const group = {
      key: selected ? 'saratov-historical-lineage-v1' : 'set-123',
      display_name_en: 'Rally',
      display_name_ru: 'Rally',
      item_count: 2,
      member_position: null,
      lock_version: 3,
    };
    const items = ['Volga', 'Lada'].map((name, i) => ({
      name,
      id: name,
      editorial_state: 'published',
      position: i + 1,
    }));
    const response = { group, items, total: 2, page: 1, page_size: 100 };
    const api = {
      presentationGroups: () =>
        of(selected ? [{ ...group, key: 'other', display_name_en: 'Unrelated' }, group] : [group]),
      changeGroupingState: vi.fn().mockReturnValue(of(undefined)),
      errorMessage: () => 'Try again',
      groupingMembers: vi.fn().mockReturnValue(of(response)),
      saveGrouping: vi.fn((details: CatalogueGroupingDetails) =>
        of({ ...group, ...details, lock_version: 4 }),
      ),
      removePresentationMembership: vi.fn().mockReturnValue(of(group)),
      updatePresentationMembership: vi.fn().mockReturnValue(of(group)),
      listItemsPage: vi.fn().mockReturnValue(
        of({
          ...response,
          items: [...items, { name: 'RAF', id: 'RAF', editorial_state: 'published' }],
        }),
      ),
    };
    TestBed.configureTestingModule({
      imports: [CatalogueGroupingsPage],
      providers: [
        provideRouter([]),
        { provide: CatalogueAuthoringService, useValue: api },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              queryParamMap: convertToParamMap(
                selected
                  ? { edit: group.key, return: '/catalogue?cataloguePage=2#catalogue-makers-title' }
                  : {},
              ),
            },
          },
        },
      ],
    });
    const fixture = TestBed.createComponent(CatalogueGroupingsPage);
    const root: HTMLElement = fixture.nativeElement;
    const settle = async () => {
      fixture.detectChanges();
      await vi.waitFor(
        () => {
          fixture.detectChanges();
          expect(root.querySelector('article')?.getAttribute('aria-busy')).toBe('false');
          expect(root.querySelector('#group-title')).not.toBeNull();
        },
        { interval: 5 },
      );
      await fixture.whenStable();
      fixture.detectChanges();
    };
    const click = async (selector: string) => {
      root.querySelector<HTMLButtonElement>(selector)!.click();
      await settle();
    };
    const fill = async (selector: string, value: string) => {
      const input = root.querySelector<HTMLInputElement>(selector)!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
      await settle();
    };
    await settle();
    return { api, root, group, fill, click };
  }

  it('opens the requested Saratov record and links its own logo, preserving catalogue state', async () => {
    const { api, root, group, fill, click } = await render(true);
    expect(api.groupingMembers).toHaveBeenCalledWith(group.key, 1);
    expect(api.groupingMembers).not.toHaveBeenCalledWith('other', 1);
    const back = '/catalogue?cataloguePage=2#catalogue-makers-title';
    expect(root.querySelector('.mila-editor-back')?.getAttribute('href')).toBe(back);
    const logo = new URL(
      root.querySelector('a[href^="/catalogue/logos"]')!.getAttribute('href')!,
      'https://example.test',
    );
    expect(Object.fromEntries(logo.searchParams)).toEqual({
      kind: 'manufacturer_group',
      target: 'saratov-lineage',
      locale_scope: 'en',
      returnTo: back,
    });
    await fill('#group-title', 'Saratov');
    await click('.metadata .save');
    expect(api.saveGrouping).toHaveBeenCalledWith(
      expect.objectContaining({ display_name_en: 'Saratov' }),
      group,
    );
  });

  it('creates a grouping with an optional translation and disables membership edits while dirty', async () => {
    const { api, root, fill, click } = await render();
    await click('.create');
    expect(root.querySelector('.member-title')).toBeNull();
    await fill('#group-title', '  City  ');
    await fill('#translated-name', 'Город');
    await click('.metadata .save');
    expect(api.saveGrouping).toHaveBeenCalledWith(
      expect.objectContaining({ display_name_en: 'City', display_name_ru: 'Город' }),
      null,
    );
    await fill('#group-title', 'City cars');
    await fill('.search-form input', 'RAF');
    await click('.search-submit');
    expect(root.querySelector<HTMLButtonElement>('.results .add')!.disabled).toBe(true);
    await click('.metadata .save');
    expect(api.saveGrouping).toHaveBeenLastCalledWith(
      expect.objectContaining({ display_name_en: 'City cars', display_name_ru: 'Город' }),
      expect.objectContaining({ lock_version: 4 }),
    );
  });

  it('adds only new models, moves by position and restores a removed entry to its old position', async () => {
    const { api, root, group, fill, click } = await render();
    await fill('.search-form input', 'car');
    await click('.search-submit');
    expect(root.querySelectorAll('.results .add')).toHaveLength(1);
    await click('.results .add');
    expect(api.updatePresentationMembership).toHaveBeenCalledWith(group, 'RAF', undefined);
    await click('.index');
    await fill('.position input', '2');
    await click('.position button[type="submit"]');
    expect(api.updatePresentationMembership).toHaveBeenLastCalledWith(group, 'Volga', 2);
    await click('.remove');
    expect(api.removePresentationMembership).toHaveBeenCalledWith(group, 'Volga');
    await click('.notice button');
    expect(api.updatePresentationMembership).toHaveBeenLastCalledWith(group, 'Volga', 1);
  });

  it('keeps unsaved details visible when another editor saved first', async () => {
    const { api, root, fill, click } = await render();
    api.saveGrouping.mockImplementationOnce(() => throwError(() => ({ status: 409 })));
    await fill('#group-title', 'Updated');
    await click('.metadata .save');
    expect(root.querySelector('[role=alert]')?.textContent).toContain('another session');
    expect(root.querySelector<HTMLInputElement>('#group-title')!.value).toBe('Updated');
    expect(api.saveGrouping).toHaveBeenCalledWith(
      expect.objectContaining({ display_name_ru: 'Updated' }),
      expect.objectContaining({ lock_version: 3 }),
    );
  });

  it('reuses one ID for a failed creation and issues a new ID for a second grouping', async () => {
    const { api, fill, click, root } = await render();
    await click('.create');
    await fill('#group-title', 'City');
    api.saveGrouping.mockImplementationOnce(() => throwError(() => ({ status: 0 })));
    await click('.metadata .save');
    expect(root.querySelector('.metadata [role=alert]')?.textContent).toContain('Try again');
    await click('.metadata .save');
    expect(root.querySelector('.metadata [role=status]')?.textContent).toContain(
      'Grouping updated',
    );
    await click('.create');
    await fill('#group-title', 'City');
    await click('.metadata .save');
    const ids = api.saveGrouping.mock.calls.map(
      ([payload]) =>
        (payload as CatalogueGroupingDetails & { client_request_id: string }).client_request_id,
    );
    expect(ids[0]).toMatch(/^[a-f0-9-]{36}$/);
    expect(ids[0]).toEqual(ids[1]);
    expect(ids[2]).not.toEqual(ids[1]);
  });

  it('requires explicit confirmation and allows cancellation with Escape', async () => {
    const { api, click, root, group } = await render();
    await click('.delete');
    const dialog = root.querySelector('dialog')!;
    expect(dialog.textContent).toContain('Rally');
    expect(dialog.textContent).toContain('All models will stay');
    dialog.dispatchEvent(new Event('cancel', { cancelable: true }));
    await vi.waitFor(() => expect(root.querySelector('dialog')).toBeNull());
    expect(api.changeGroupingState).not.toHaveBeenCalled();
    await click('.archive');
    await click('dialog .cancel');
    expect(api.changeGroupingState).not.toHaveBeenCalled();
    await click('.delete');
    await click('dialog .confirm');
    expect(api.changeGroupingState).toHaveBeenCalledWith(group, 'delete');
  });
});
