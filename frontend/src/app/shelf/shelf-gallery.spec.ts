import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { CollectionService } from '../core/collection.service';
import { ShelfGallery } from './shelf-gallery';

function image(id: string, primary = false) {
  return {
    id,
    is_primary: primary,
    original_filename: id,
    processing_status: 'ready',
    derivatives: ['thumbnail', 'detail'].map((kind) => ({ kind, url: '/' + kind + '/' + id })),
  };
}

async function setup(count = 0) {
  const rows = Array.from({ length: count }, (_, i) => image('old-' + i, !i));
  const item = { id: 'item', personal_media_summary: { ready_count: count } };
  const api = {
    listMedia: vi.fn(() => of([...rows])),
    getItem: vi.fn(() => of(item)),
    reorderMedia: vi.fn((_: string, ids: string[]) => {
      const ordered = ids.map((id) => rows.find((r) => r.id === id)!);
      rows.splice(0, rows.length, ...ordered);
      return of([...rows]);
    }),
    setPrimaryMedia: vi.fn((id: string) => {
      rows.forEach((row) => (row.is_primary = row.id === id));
      return of(rows.find((row) => row.id === id));
    }),
    deleteMedia: vi.fn((id: string) => {
      const index = rows.findIndex((row) => row.id === id);
      if (index >= 0) rows.splice(index, 1);
      if (rows.length) rows[0].is_primary = true;
      return of(null);
    }),
    createUploadIntent: vi.fn((_: string, name: string) =>
      of({ media: { id: name }, upload: { url: '/private', fields: {} } }),
    ),
    finalizeUpload: vi.fn((id: string) => {
      const row = image(id, !rows.length);
      rows.push(row);
      return of(row);
    }),
  };
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true }));
  TestBed.configureTestingModule({ providers: [{ provide: CollectionService, useValue: api }] });
  const f = TestBed.createComponent(ShelfGallery);
  f.componentRef.setInput('item', item);
  f.componentRef.setInput('busy', false);
  f.componentRef.setInput('editing', false);
  f.detectChanges();
  await Promise.resolve();
  await f.whenStable();
  f.detectChanges();
  const el: HTMLElement = f.nativeElement;
  function add(...names: string[]) {
    const input = el.querySelector('input')!;
    Object.defineProperty(input, 'files', {
      value: names.map((name) => new File(['x'], name + '.heic')),
      configurable: true,
    });
    input.dispatchEvent(new Event('change'));
    f.detectChanges();
  }
  async function click(selector: string) {
    el.querySelector<HTMLButtonElement>(selector)!.click();
    f.detectChanges();
    await f.whenStable();
    f.detectChanges();
  }
  const cover = () => el.querySelector('.star')?.closest('button')?.getAttribute('aria-label');
  return { f, el, add, click, cover, api, rows };
}

describe('Personal photo gallery', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });
  it('changes preview actions with the actual photo on a linked model, including unsaved edits', async () => {
    const { f, el, click, add } = await setup();
    f.componentRef.setInput('item', {
      id: 'item',
      catalogue_item_id: 'linked',
      display_image: {
        source: 'catalogue',
        content_kind: 'prototype_illustration',
        url: '/catalogue.webp',
        zoom_url: '/zoom.webp',
      },
    });
    f.componentRef.setInput('editing', true);
    f.detectChanges();
    const browserActionsAllowed = (selector: string) =>
      el
        .querySelector(selector)!
        .dispatchEvent(new Event('contextmenu', { bubbles: true, cancelable: true }));
    expect(browserActionsAllowed('.image img')).toBe(false);
    expect(browserActionsAllowed('.detail-image-zoom')).toBe(false);
    await click('.detail-image-zoom');
    expect(el.querySelector('.photo-viewer img')?.getAttribute('src')).toBe('/zoom.webp');
    expect(browserActionsAllowed('.photo-viewer img')).toBe(true);
    await click('.viewer-close');
    vi.stubGlobal('URL', { createObjectURL: () => 'blob:personal', revokeObjectURL: vi.fn() });
    const input = el.querySelector('input[multiple]')!;
    Object.defineProperty(input, 'files', {
      value: [new File(['jpeg'], 'personal.jpg', { type: 'image/jpeg' })],
      configurable: true,
    });
    input.dispatchEvent(new Event('change'));
    f.detectChanges();
    const draft = el.querySelector('.image img')?.getAttribute('src');
    expect(draft).toBe('blob:personal');
    expect(browserActionsAllowed('.image img')).toBe(true);
    expect(browserActionsAllowed('.detail-image-zoom')).toBe(true);
    await click('.detail-image-zoom');
    expect(el.querySelector('.photo-viewer img')?.getAttribute('src')).toBe(draft);
    expect(browserActionsAllowed('.photo-viewer img')).toBe(true);
    await click('.viewer-close');
    await click('.trash');
    expect(browserActionsAllowed('.image img')).toBe(false);
    add('persisted');
    expect(await f.componentInstance.upload('item')).toBe(true);
    f.detectChanges();
    expect(browserActionsAllowed('.image img')).toBe(true);
    await click('.detail-image-zoom');
    expect(el.querySelector('.photo-viewer img')?.getAttribute('src')).toBe(
      '/detail/persisted.heic',
    );
    expect(browserActionsAllowed('.photo-viewer img')).toBe(true);
  });

  it.each([true, false])(
    'opens the manager before the file chooser with no personal photos (editing=%s)',
    async (editing) => {
      const { el, click, f } = await setup();
      f.componentRef.setInput('editing', editing);
      f.detectChanges();
      const pick = vi
        .spyOn(el.querySelector('input')!, 'click')
        .mockImplementation(() => undefined);
      await click('.change');
      expect(el.querySelector('.bar')).toBeTruthy();
      expect(pick).not.toHaveBeenCalled();
      await click('.add');
      expect(pick).toHaveBeenCalledTimes(1);
      await click('.bar .link');
      expect(el.querySelector('.gallery')).toBeNull();
    },
  );
  it('moves an existing photo without changing the cover or jumping away from the selected photo', async () => {
    const { el, click, api, cover } = await setup(3);
    await click('.change');
    await click('[aria-label="old-2"]');
    expect(el.querySelector<HTMLButtonElement>('.later')?.disabled).toBe(true);
    await click('.earlier');
    expect(api.reorderMedia).toHaveBeenCalledWith('item', ['old-0', 'old-2', 'old-1']);
    expect(el.querySelector('.thumb:nth-child(2)')?.getAttribute('aria-pressed')).toBe('true');
    await click('.earlier');
    expect(el.querySelector<HTMLButtonElement>('.earlier')?.disabled).toBe(true);
    expect(cover()).toBe('old-0');
    expect(api.setPrimaryMedia).not.toHaveBeenCalled();
  });
  it('saves mixed drafts and existing photos in the chosen order using server IDs only', async () => {
    const { f, click, api, add, cover } = await setup(1);
    add('new', 'extra');
    await click('.earlier');
    expect(api.reorderMedia).not.toHaveBeenCalled();
    expect(await f.componentInstance.upload('item')).toBe(true);
    f.detectChanges();
    expect(api.reorderMedia).toHaveBeenCalledWith('item', ['new.heic', 'old-0', 'extra.heic']);
    expect(cover()).toBe('old-0');
  });
  it('rolls back a rejected order and reloads the actual server state', async () => {
    const { el, click, api, cover, f } = await setup(2);
    api.reorderMedia.mockReturnValueOnce(throwError(() => new Error('stale')));
    await click('.more');
    await click('.later');
    await vi.waitFor(() => {
      f.detectChanges();
      expect(el.querySelector('[role=alert]')?.textContent).toContain('photo order');
    });
    expect(el.querySelector('.thumb')?.getAttribute('aria-label')).toBe('old-0');
    expect(cover()).toBe('old-0');
  });
  it('counts photos and drafts together, rejects oversized batches and can undo the selection', async () => {
    const { el, add, f, api, click } = await setup(3);
    add('a', 'b', 'c');
    expect(el.querySelector('[role=alert]')?.textContent).toContain('five');
    expect(f.componentInstance.pending()).toBe(false);
    add('a', 'b');
    expect(el.querySelectorAll('.thumb')).toHaveLength(5);
    expect(el.querySelector('.add')).toBeNull();
    await click('.gallery .save-row .accent');
    expect(el.querySelector('.gallery .save-row')).toBeNull();
    expect(el.querySelectorAll('.thumb')).toHaveLength(3);
    expect(api.deleteMedia).not.toHaveBeenCalled();
  });
  it('keeps older galleries with more than five photos accessible and separates preview from cover', async () => {
    const { el, click, cover, api } = await setup(7);
    expect(el.querySelectorAll('.thumb')).toHaveLength(7);
    expect(el.querySelector('input')!.disabled).toBe(true);
    await click('.more');
    await click('[aria-label="old-6"]');
    expect(el.querySelector('.image img')?.getAttribute('src')).toBe('/detail/old-6');
    expect(cover()).toBe('old-0');
    expect(api.setPrimaryMedia).not.toHaveBeenCalled();
    await click('.cover');
    expect(cover()).toBe('old-6');
    expect(api.setPrimaryMedia).toHaveBeenCalledWith('old-6');
  });
  it('uploads only the outstanding files after a partial failure and keeps the selected cover', async () => {
    const { add, click, f, api, cover, rows } = await setup();
    add('first', 'second', 'third');
    await click('[aria-label="second.heic"]');
    await click('.cover');
    vi.mocked(fetch)
      .mockResolvedValueOnce({ ok: true } as Response)
      .mockResolvedValueOnce({ ok: false } as Response);
    await expect(f.componentInstance.upload('item')).rejects.toThrow();
    expect(rows.map((m) => m.id)).toEqual(['first.heic']);
    expect(api.deleteMedia).toHaveBeenCalledWith('second.heic');
    expect(f.componentInstance.pending()).toBe(true);
    await expect(f.componentInstance.upload('item')).resolves.toBe(true);
    f.detectChanges();
    expect(rows.map((m) => m.id)).toEqual(['first.heic', 'second.heic', 'third.heic']);
    expect(cover()).toBe('second.heic');
    expect(f.componentInstance.pending()).toBe(false);
    expect(api.createUploadIntent).toHaveBeenCalledTimes(4);
  });
  it('keeps successful uploads and lets the user retry just the cover change', async () => {
    const { add, click, f, api, cover, el } = await setup(1);
    add('new');
    await click('.cover');
    api.setPrimaryMedia.mockReturnValueOnce(throwError(() => new Error('offline')));
    expect(await f.componentInstance.upload('item')).toBe(false);
    f.detectChanges();
    expect(el.querySelector('[role=alert]')?.textContent).toContain('Photo saved');
    expect(f.componentInstance.pending()).toBe(false);
    expect(cover()).toBe('old-0');
    await click('.cover');
    expect(cover()).toBe('new.heic');
    expect(api.createUploadIntent).toHaveBeenCalledTimes(1);
  });
  it('waits for confirmation and removes only the photo shown in the dialog', async () => {
    const { el, click, api, cover } = await setup(2);
    const dialog = el.querySelector('dialog')!;
    dialog.showModal = () => {
      dialog.open = true;
    };
    dialog.close = () => {
      dialog.open = false;
    };
    await click('.more');
    await click('.trash');
    expect(api.deleteMedia).not.toHaveBeenCalled();
    expect(dialog.querySelector('img')?.getAttribute('alt')).toBe('old-0');
    await click('[aria-label="old-1"]');
    await click('dialog .accent');
    expect(api.deleteMedia).toHaveBeenCalledWith('old-0');
    expect(cover()).toBe('old-1');
  });
});
