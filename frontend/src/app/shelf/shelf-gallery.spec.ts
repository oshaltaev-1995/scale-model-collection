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
  it.each([true, false])(
    'opens the file chooser directly on the empty image (editing=%s)',
    async (editing) => {
      const { el, click, f } = await setup();
      f.componentRef.setInput('editing', editing);
      f.detectChanges();
      const pick = vi
        .spyOn(el.querySelector('input')!, 'click')
        .mockImplementation(() => undefined);
      expect(el.querySelector('.change')).toBeNull();
      await click('.image .add');
      expect(pick).toHaveBeenCalledTimes(1);
      expect(el.querySelector('.gallery')).toBeNull();
    },
  );

  it.each([false, true])(
    'keeps photo help and the file picker independently accessible below the catalogue image (editing=%s)',
    async (editing) => {
      const { f, el, click } = await setup();
      f.componentRef.setInput('item', {
        id: 'item',
        display_image: { source: 'catalogue', url: '/catalogue.jpg' },
      });
      f.componentRef.setInput('editing', editing);
      f.detectChanges();
      const picker = vi.spyOn(el.querySelector<HTMLInputElement>('input[multiple]')!, 'click');
      const bar = el.querySelector('.image + .catalogue-actions')!;
      const [add, help] = bar.querySelectorAll('button');
      expect(add.type).toBe('button');
      expect(add.textContent).toContain('Add my photos');
      expect(help.type).toBe('button');
      expect(help.getAttribute('aria-label')).toBe('About photos');
      expect(el.querySelector('small')).toBeNull();
      help.focus();
      await click('.catalogue-actions .info-trigger');
      expect(help.getAttribute('aria-expanded')).toBe('true');
      const note = bar.querySelector('[role=note]')!;
      expect(note.querySelector('strong')?.textContent).toContain('catalogue photo');
      expect(note.textContent).toContain('up to five');
      expect(note.textContent).toContain('this copy only');
      expect(note.querySelector('small')?.textContent).toContain('20 MiB');
      help.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      await f.whenStable();
      f.detectChanges();
      expect(document.activeElement).toBe(help);
      expect(help.getAttribute('aria-expanded')).toBe('false');
      expect(picker).not.toHaveBeenCalled();
      add.focus();
      await click('.catalogue-actions .personal');
      expect(picker).toHaveBeenCalledOnce();
      f.componentRef.setInput('busy', true);
      f.detectChanges();
      expect(add.disabled).toBe(true);
      expect(help.disabled).toBe(false);
    },
  );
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

  it('still shows a required catalogue credit without opening the help', async () => {
    const { f, el } = await setup();
    f.componentRef.setInput('item', {
      id: 'item',
      display_image: {
        source: 'catalogue',
        url: '/catalogue.jpg',
        attribution_required: true,
        public_attribution: 'Author',
      },
    });
    f.detectChanges();
    expect(el.querySelector('.catalogue-actions + small')?.textContent).toContain('Author');
  });
  it.each([1, 2, 3, 4, 5])(
    'accepts %i private photos over the catalogue illustration without using a slot for it',
    async (count) => {
      const { f, el, add, api, rows, click } = await setup();
      f.componentRef.setInput('item', {
        id: 'item',
        display_image: { source: 'catalogue', url: '/catalogue.jpg' },
      });
      f.componentRef.setInput('editing', true);
      f.detectChanges();
      const picker = vi.spyOn(el.querySelector('input[multiple]') as HTMLInputElement, 'click');
      await click('.catalogue-actions button.personal');
      expect(picker).toHaveBeenCalledOnce();
      expect(el.querySelector('.image img')?.getAttribute('src')).toBe('/catalogue.jpg');
      expect(el.querySelector('.change')).toBeNull();
      add('temporary');
      expect(el.querySelector('.catalogue-actions')).toBeNull();
      expect(el.querySelector('img[src="/catalogue.jpg"]')).toBeNull();
      await click('.trash');
      expect(el.querySelector('.image img')?.getAttribute('src')).toBe('/catalogue.jpg');
      expect(api.deleteMedia).not.toHaveBeenCalled();
      add(...Array.from({ length: count }, (_, i) => 'own-' + i));
      expect(el.querySelectorAll('.thumb')).toHaveLength(count);
      expect(!!el.querySelector('.strip .add')).toBe(count < 5);
      expect(await f.componentInstance.upload('item')).toBe(true);
      f.detectChanges();
      expect(rows).toHaveLength(count);
      expect(api.createUploadIntent).toHaveBeenCalledTimes(count);
      expect(el.querySelector('.image img')?.getAttribute('src')).toBe('/detail/own-0.heic');
      expect(el.querySelector('.catalogue-actions')).toBeNull();
    },
  );
  it('offers the full photo controls immediately while editing an existing model', async () => {
    const { f, el } = await setup(2);
    f.componentRef.setInput('editing', true);
    f.detectChanges();
    expect(el.querySelector('.change')).toBeNull();
    for (const selector of ['.cover', '.earlier', '.later', '.replace', '.trash', '.add']) {
      expect(el.querySelector(selector)).toBeTruthy();
    }
    expect(el.querySelector('.bar .link')).toBeNull();
  });
  it('allows the first native Escape to dismiss photo deletion except during a save', async () => {
    const { f, el } = await setup(1);
    const dialog = el.querySelector('dialog')!;
    const cancel = () => dialog.dispatchEvent(new Event('cancel', { cancelable: true }));
    expect(cancel()).toBe(true);
    f.componentRef.setInput('busy', true);
    f.detectChanges();
    expect(cancel()).toBe(false);
  });

  it('keeps the original and the cover slot when a replacement is cancelled at the limit', async () => {
    const { el, click, cover, api, f } = await setup(5);
    await click('.change');
    const replacement = el.querySelector<HTMLInputElement>('input[type=file]:not([multiple])')!;
    Object.defineProperty(replacement, 'files', { value: [new File(['a'], 'cover.heic')] });
    replacement.dispatchEvent(new Event('change'));
    f.detectChanges();
    expect(el.querySelectorAll('.thumb')).toHaveLength(5);
    expect(cover()).toBe('cover.heic');
    await click('.trash');
    expect(cover()).toBe('old-0');
    expect(api.deleteMedia).not.toHaveBeenCalled();
    expect(f.componentInstance.pending()).toBe(false);
  });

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
    await click('.gallery .save-row .cancel');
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
  it('selects only the damaged draft in a batch and keeps photos already saved', async () => {
    const { f, api, rows, click, el } = await setup();
    Object.assign(api, {
      saveLocalPhoto: async (_: string, file: File) => {
        const row = image(file.name, !rows.length);
        rows.push(row);
        return row;
      },
    });
    vi.stubGlobal('URL', {
      createObjectURL: (file: File) => 'blob:' + file.name,
      revokeObjectURL: vi.fn(),
    });
    vi.stubGlobal(
      'Image',
      class {
        src = '';
        async decode() {
          if (this.src === 'blob:broken.png') throw new Error('Corrupt image');
        }
      },
    );
    const input = el.querySelector('input')!;
    Object.defineProperty(input, 'files', {
      value: ['first.heic', 'broken.png', 'last.heic'].map((name) => new File(['x'], name)),
    });
    input.dispatchEvent(new Event('change'));
    f.detectChanges();
    await expect(f.componentInstance.upload('item')).rejects.toThrow('Invalid image');
    f.detectChanges();
    expect(el.querySelector('.thumb[aria-pressed=true]')?.getAttribute('aria-label')).toBe(
      'broken.png',
    );
    await click('.tools .trash');
    expect(api.deleteMedia).not.toHaveBeenCalled();
    await expect(f.componentInstance.upload('item')).resolves.toBe(true);
    expect(rows.map((row) => row.id)).toEqual(['first.heic', 'last.heic']);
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
  it('keeps the requested cover and retries only the unacknowledged photo when the last reply is lost', async () => {
    const { add, click, f, api, cover, el } = await setup(1);
    add('new', 'last');
    await click('.cover');
    api.createUploadIntent
      .mockReturnValueOnce(
        of({ media: { id: 'new.heic' }, upload: { url: '/private', fields: {} } }),
      )
      .mockReturnValueOnce(throwError(() => new Error('reply lost')));
    await expect(f.componentInstance.upload('item')).rejects.toThrow('reply lost');
    f.detectChanges();
    expect(api.listMedia).toHaveBeenCalledOnce();
    expect(el.querySelectorAll('.thumb')).toHaveLength(3);
    expect(cover()).toBe('new.heic');
    await expect(f.componentInstance.upload('item')).resolves.toBe(true);
    f.detectChanges();
    expect(api.setPrimaryMedia).toHaveBeenCalledExactlyOnceWith('new.heic');
    expect(api.createUploadIntent).toHaveBeenCalledTimes(3);
    const ids = api.createUploadIntent.mock.calls.map((args) => Array.from(args)[5]);
    expect(ids[0]).toBeTruthy();
    expect(ids[1]).not.toBe(ids[0]);
    expect(ids[2]).toBe(ids[1]);
    expect(cover()).toBe('new.heic');
  });
  it('shows the saved cover when the last failed draft is discarded after a partial upload', async () => {
    const { add, click, f, api, cover } = await setup(1);
    add('new', 'last');
    await click('.cover');
    vi.mocked(fetch)
      .mockResolvedValueOnce({ ok: true } as Response)
      .mockResolvedValueOnce({ ok: false } as Response);
    await expect(f.componentInstance.upload('item')).rejects.toThrow();
    f.detectChanges();
    await click('[aria-label="last.heic"]');
    await click('.trash');
    expect(f.componentInstance.pending()).toBe(false);
    expect(cover()).toBe('old-0');
    await click('[aria-label="new.heic"]');
    await click('.cover');
    expect(api.setPrimaryMedia).toHaveBeenCalledExactlyOnceWith('new.heic');
    expect(cover()).toBe('new.heic');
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
