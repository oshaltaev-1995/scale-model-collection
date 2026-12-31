import type { ShelfCard, ShelfSection } from '../core/collection.service';
import { imagePdf, renderShelfPdf, renderShelvesPdf } from './shelf-print';

describe('A4 collection snapshots', () => {
  it('uses byte offsets for all sheets and does not treat image data as PDF syntax', async () => {
    const pages = [
      new Blob([new Uint8Array([0xff, 0xd8, 0x00, 0xd9])]),
      new Blob(['endstream\nё']),
    ];
    const pdf = imagePdf(pages, 1980, 2800);
    expect(pdf.type).toBe('application/pdf');
    const data = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(pdf);
    });
    const text = String.fromCharCode(...new Uint8Array(data));
    expect(text.startsWith('%PDF-1.4\n')).toBe(true);
    expect(text.match(/\/MediaBox \[0 0 595\.2756 841\.8898\]/g)).toHaveLength(2);
    expect(text).toContain('/Kids [3 0 R 6 0 R]');
    const index = Number(/startxref\n(\d+)/.exec(text)?.[1]);
    const records = text.slice(index).split('\n');
    expect(records.slice(0, 2)).toEqual(['xref', '0 9']);
    for (let id = 1; id <= 8; id++) {
      const offset = Number(records[id + 2].slice(0, 10));
      expect(text.slice(offset)).toMatch(new RegExp('^' + id + ' 0 obj'));
    }
    for (const [i, page] of pages.entries()) {
      const offset = Number(records[6 + i * 3].slice(0, 10));
      const stream = text.indexOf('stream\n', offset) + 7;
      expect(text.slice(offset, stream)).toContain('/Length ' + page.size + ' >>');
      expect(text.slice(stream + page.size)).toMatch(/^\nendstream/);
    }
  });
});

describe('Printing across shelves', () => {
  const sheets: string[][] = [];

  beforeEach(() => {
    sheets.length = 0;
    let lines: string[] = [];
    const pen = {
      scale: vi.fn(),
      beginPath: vi.fn(),
      roundRect: vi.fn(),
      clip: vi.fn(),
      fill: vi.fn(),
      drawImage: vi.fn(),
      save: vi.fn(),
      restore: vi.fn(),
      translate: vi.fn(),
      stroke: vi.fn(),
      measureText: () => ({ width: 10 }),
      fillText: (line: string) => lines.push(line),
    };
    vi.stubGlobal('Path2D', class {});
    vi.stubGlobal(
      'Image',
      class {
        decode = () => Promise.resolve();
      },
    );
    vi.stubGlobal('document', {
      fonts: { load: vi.fn() },
      createElement: () => ({
        getContext: () => pen,
        toBlob: (done: BlobCallback) => {
          sheets.push(lines);
          lines = [];
          done(new Blob(['page']));
        },
      }),
    });
  });

  afterEach(() => vi.unstubAllGlobals());

  function source(section: ShelfSection, total: number) {
    const items = Array.from(
      { length: total },
      (_, i) =>
        ({
          id: section + i,
          name: 'Model ' + i,
          manufacturer: 'Maker',
          catalogue_item_id: 'same-catalogue-model',
          display_image: i === 0 ? { url: null } : null,
        }) as ShelfCard,
    );
    const fetchPage = vi.fn(async (page: number, size: number) => ({
      items: items.slice((page - 1) * size, page * size),
      total,
    }));
    return { section, title: section, total, fetchPage };
  }

  function options() {
    return {
      language: 'en' as const,
      list: false,
      signal: new AbortController().signal,
      onProgress: vi.fn(),
    };
  }

  it('requests only the display preview for a catalogue item in an archived list', async () => {
    const urls: string[] = [];
    vi.stubGlobal(
      'Image',
      class {
        naturalWidth = 960;
        naturalHeight = 640;
        set src(value: string) {
          urls.push(value);
        }
        decode = () => Promise.resolve();
      },
    );
    const shelf = source('collection', 1);
    const row = (await shelf.fetchPage(1, 1)).items[0];
    row.display_image = {
      source: 'catalogue',
      url: 'gallery.webp',
      zoom_url: 'zoom.webp',
      attribution_required: false,
    } as ShelfCard['display_image'];
    await renderShelfPdf({ ...options(), ...shelf, list: true });
    expect(urls.filter((url) => url.endsWith('.webp'))).toEqual(['gallery.webp']);
  });

  it('starts each shelf on a new sheet, skips empty ones and counts copies across shelves', async () => {
    const opts = options();
    const empty = source('duplicates', 0);
    const output = await renderShelvesPdf({
      ...opts,
      shelves: [source('collection', 10), empty, source('archive', 2)],
    });
    expect(output.file.type).toBe('application/pdf');
    expect(output.name).toMatch(/^Oma-Verstas-all-grid-.*\.pdf$/);
    expect(output.missing).toBe(2);
    expect(empty.fetchPage).not.toHaveBeenCalled();
    expect(opts.onProgress.mock.calls).toEqual([[9], [10], [12]]);
    expect(sheets.map((sheet) => [sheet[0], sheet[2], sheet.at(-1)])).toEqual([
      ['COLLECTION', 'Total models · 10', '1 / 3'],
      ['COLLECTION', 'Total models · 10', '2 / 3'],
      ['ARCHIVE', 'Total models · 2', '3 / 3'],
    ]);
  });

  it('restarts list queries at page one and keeps numbering continuous', async () => {
    const shelves = [source('collection', 49), source('duplicates', 1), source('archive', 1)];
    const opts = options();
    await renderShelvesPdf({ ...opts, list: true, shelves });
    expect(shelves[0].fetchPage.mock.calls).toEqual([
      [1, 48],
      [2, 48],
    ]);
    expect(shelves[1].fetchPage.mock.calls).toEqual([[1, 48]]);
    expect(shelves[2].fetchPage.mock.calls).toEqual([[1, 48]]);
    expect(opts.onProgress.mock.calls).toEqual([[12], [24], [36], [48], [49], [50], [51]]);
    expect(sheets.at(-1)?.at(-1)).toBe('7 / 7');
  });

  it('retains the single-shelf filename and page count used in backups', async () => {
    const output = await renderShelfPdf({ ...options(), ...source('duplicates', 1), list: true });
    expect(output.name).toMatch(/^Oma-Verstas-duplicates-list-.*\.pdf$/);
    expect(sheets[0].at(-1)).toBe('1 / 1');
  });

  it('rejects empty documents and detects a copy moved between shelf reads', async () => {
    const first = source('collection', 1);
    await expect(
      renderShelvesPdf({ ...options(), shelves: [source('archive', 0)] }),
    ).rejects.toThrow('No models');
    expect(sheets).toHaveLength(0);
    await expect(
      renderShelvesPdf({
        ...options(),
        shelves: [first, { ...source('archive', 1), fetchPage: first.fetchPage }],
      }),
    ).rejects.toThrow('Shelf changed');
  });

  it('stops before fetching the next shelf on cancellation', async () => {
    const job = new AbortController();
    const last = source('archive', 1);
    await expect(
      renderShelvesPdf({
        ...options(),
        signal: job.signal,
        onProgress: () => job.abort(),
        shelves: [source('collection', 1), last],
      }),
    ).rejects.toMatchObject({ name: 'AbortError' });
    expect(last.fetchPage).not.toHaveBeenCalled();
  });
});
