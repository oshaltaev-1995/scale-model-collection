import type { ShelfCard, ShelfSection } from '../core/collection.service';

interface ShelfSource {
  section: ShelfSection;
  title: string;
  total: number;
  fetchPage: (page: number, size: number) => Promise<{ items: ShelfCard[]; total: number }>;
}

interface PrintOptions {
  language: 'ru' | 'en';
  list: boolean;
  signal: AbortSignal;
  onProgress: (count: number) => void;
}

// Each A4 page is an independent high-resolution print of the web design.
// Only JPEG bytes and numeric references reach the PDF, never private URL tokens.
const width = 1200,
  height = 1697,
  density = 1.65;
const paper = '#f5efe8',
  navy = '#243447',
  ink = '#192431',
  accent = '#a8393c',
  muted = '#526170';
const sans = '"IBM Plex Sans Variable", sans-serif',
  heading = '"Russo One", sans-serif';
type Pen = CanvasRenderingContext2D;

export function imagePdf(pages: Blob[], w: number, h: number) {
  const parts: Blob[] = [];
  const offsets = [0];
  let length = 0;
  function put(...data: BlobPart[]) {
    const block = new Blob(data);
    parts.push(block);
    length += block.size;
  }
  function object(...data: BlobPart[]) {
    offsets.push(length);
    put(`${offsets.length - 1} 0 obj\n`, ...data, '\nendobj\n');
  }
  // Tauri sniffs the first bytes of JavaScript assets for binary formats.
  // Emit the magic bytes at runtime so WebKit receives this module as JavaScript.
  put(Uint8Array.of(0x25, 0x50, 0x44, 0x46), '-1.4\n%âãÏÓ\n');
  object('<< /Type /Catalog /Pages 2 0 R >>');
  object(
    `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, i) => pageRef(i)).join(' ')}] >>`,
  );
  function pageRef(i: number) {
    return `${3 + i * 3} 0 R`;
  }
  const a4 = '595.2756 841.8898';
  const draw = `q\n595.2756 0 0 841.8898 0 0 cm\n/Sheet Do\nQ\n`;
  for (const page of pages) {
    const id = offsets.length;
    object(
      `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${a4}] /Resources << /XObject << /Sheet ${id + 1} 0 R >> >> /Contents ${id + 2} 0 R >>`,
    );
    object(
      `<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${page.size} >>\nstream\n`,
      page,
      '\nendstream',
    );
    object(`<< /Length ${draw.length} >>\nstream\n${draw}endstream`);
  }
  const start = length;
  put(
    `xref\n0 ${offsets.length}\n0000000000 65535 f \n`,
    offsets
      .slice(1)
      .map((n) => String(n).padStart(10, '0') + ' 00000 n \n')
      .join(''),
    `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`,
  );
  return new Blob(parts, { type: 'application/pdf' });
}

export async function loadPicture(url: string, signal: AbortSignal) {
  signal.throwIfAborted();
  const img = new Image();
  img.crossOrigin = 'anonymous';
  img.referrerPolicy = 'no-referrer';
  const stop = () => {
    img.removeAttribute('src');
  };
  signal.addEventListener('abort', stop, { once: true });
  const timer = setTimeout(stop, 15000);
  try {
    img.src = url;
    await img.decode();
    return img;
  } catch {
    signal.throwIfAborted();
    return null;
  } finally {
    signal.removeEventListener('abort', stop);
    clearTimeout(timer);
  }
}

export function box(p: Pen, x: number, y: number, w: number, h: number, r: number, colour: string) {
  p.fillStyle = colour;
  p.beginPath();
  p.roundRect(x, y, w, h, r);
  p.fill();
}
export function text(
  p: Pen,
  value: string,
  x: number,
  y: number,
  w: number,
  size: number,
  colour: string,
  display = false,
  lines = 1,
) {
  if (!value) return;
  p.fillStyle = colour;
  p.font = display ? `400 ${size}px ${heading}` : `500 ${size}px ${sans}`;
  let rest = value.replace(/\s+/gu, ' ').trim();
  for (let n = 0; rest && n < lines; n++) {
    if (p.measureText(rest).width <= w) {
      p.fillText(rest, x, y);
      break;
    }
    const last = n === lines - 1;
    const suffix = last ? '…' : '';
    const chars = Array.from(rest);
    let lo = 1,
      hi = chars.length;
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2);
      if (p.measureText(chars.slice(0, mid).join('') + suffix).width <= w) lo = mid;
      else hi = mid - 1;
    }
    const slice = chars.slice(0, lo).join('');
    const space = slice.lastIndexOf(' ');
    const line = !last && space > slice.length / 2 ? slice.slice(0, space) : slice;
    p.fillText(line.trimEnd() + suffix, x, y);
    rest = rest.slice(line.length).trimStart();
    y += size * 1.17;
  }
}

function picture(p: Pen, img: HTMLImageElement | null, x: number, y: number, w: number, h: number) {
  box(p, x, y, w, h, 10, '#f3ead8');
  if (img) {
    const scale = Math.min(w / img.naturalWidth, h / img.naturalHeight);
    const iw = img.naturalWidth * scale,
      ih = img.naturalHeight * scale;
    p.save();
    p.clip();
    p.drawImage(img, x + (w - iw) / 2, y + (h - ih) / 2, iw, ih);
    p.restore();
  } else {
    p.save();
    p.translate(x + w / 2, y + h / 2);
    p.scale(h / 76, h / 76);
    p.strokeStyle = '#97a0aa';
    p.lineWidth = 1.8;
    p.lineJoin = 'round';
    p.stroke(new Path2D('M-16 13V-5L0-14 16-5V13M-10 10v-6l3-6H7l3 6v6zM-10 4h20M-7 11v3m14-3v3'));
    p.restore();
  }
}

function drawCopy(
  p: Pen,
  row: ShelfCard,
  img: HTMLImageElement | null,
  index: number,
  opts: PrintOptions,
) {
  const { language, list } = opts;
  const choice = row.catalogue_selection;
  const info = [
    row.scale,
    row.model_number,
    row.issue_number ? '#' + row.issue_number : null,
    choice?.colour?.[language] ?? row.colour,
  ]
    .filter(Boolean)
    .join(' · ');
  const variant = [choice?.generation?.[language], choice?.execution?.[language]]
    .filter(Boolean)
    .join(' · ');
  const maker = row.manufacturer?.trim() || $localize`:@@shelfUnknown:Manufacturer not specified`;
  const credit =
    img && row.display_image?.attribution_required ? row.display_image.public_attribution : '';
  if (list) {
    const y = 212 + index * 115;
    picture(p, img, 60, y + 8, 147, 98);
    text(p, maker, 233, y + 29, 519, 18, accent);
    text(p, row.name, 233, y + (maker ? 61 : 46), 519, 24, ink, true, 2);
    text(p, info, 776, y + 37, 364, 19, ink, false, 2);
    text(p, variant, 776, y + 82, 364, 16, muted, false, 2);
    if (credit) text(p, credit, 233, y + 108, 519, 13, muted);
    box(p, 60, y + 114, 1080, 1, 0, '#cbd0d4');
  } else {
    const x = 60 + (index % 3) * 368,
      y = 225 + Math.floor(index / 3) * 462;
    p.save();
    box(p, x, y, 344, 438, 21, navy);
    p.clip();
    picture(p, img, x, y, 344, 228);
    text(p, maker, x + 18, y + 262, 308, 18, '#d3d6da');
    text(p, row.name, x + 18, y + (maker ? 297 : 274), 308, 24, paper, true, 2);
    text(p, info, x + 18, y + 360, 308, 18, paper);
    text(p, variant, x + 18, y + 389, 308, 16, '#d3d6da', false, 2);
    if (credit) text(p, credit, x + 18, y + 427, 308, 13, '#d3d6da');
    p.restore();
  }
}

export async function renderShelfPdf(opts: PrintOptions & ShelfSource) {
  return renderPdf(opts, [opts], opts.section);
}

export async function renderShelvesPdf(opts: PrintOptions & { shelves: ShelfSource[] }) {
  return renderPdf(opts, opts.shelves, 'all');
}

// Restart pagination on each shelf so its first model always opens a new sheet.
async function* shelfBatches(shelves: ShelfSource[], size: number, signal: AbortSignal) {
  for (const shelf of shelves) {
    const { title, total } = shelf;
    for (let start = 0; start < total; start += size) {
      signal.throwIfAborted();
      const batch = await shelf.fetchPage(1 + start / size, size);
      signal.throwIfAborted();
      if (batch.total !== total || batch.items.length !== Math.min(total - start, size))
        throw new Error('Shelf changed');
      yield { title, total, items: batch.items };
    }
  }
}

async function renderPdf(opts: PrintOptions, shelves: ShelfSource[], scope: ShelfSection | 'all') {
  const { signal, language, list } = opts;
  signal.throwIfAborted();
  const perPage = list ? 12 : 9,
    count = shelves.reduce((sum, shelf) => sum + Math.ceil(shelf.total / perPage), 0);
  if (!count) throw new Error('No models to print');
  const pages: Blob[] = [];
  const date = new Date();
  const stamp = date.toLocaleDateString(language === 'ru' ? 'ru-RU' : 'en-GB', {
    day: '2-digit',
    month: 'long',
    year: 'numeric',
  });
  const [logo] = await Promise.all([
    loadPicture('brand/oma-verstas-primary-monochrome-light.svg', signal),
    document.fonts.load('400 24px ' + heading, 'Коллекция Collection'),
    document.fonts.load('500 18px ' + sans, 'Коллекция Collection'),
  ]);
  const sheet = document.createElement('canvas');
  sheet.width = Math.round(width * density);
  sheet.height = Math.round(height * density);
  const p = sheet.getContext('2d', { alpha: false });
  if (!p) throw new Error('Canvas unavailable');
  p.scale(density, density);
  p.imageSmoothingQuality = 'high';
  const seen = new Set<string>();
  let missing = 0;
  // Fetch a multiple of the page capacity. Bound live decoded images to one sheet.
  const batchSize = list ? 48 : 45;
  for await (const batch of shelfBatches(shelves, batchSize, signal)) {
    for (let offset = 0; offset < batch.items.length; offset += perPage) {
      signal.throwIfAborted();
      const rows = batch.items.slice(offset, offset + perPage);
      for (const row of rows) {
        if (seen.has(row.id)) throw new Error('Shelf changed');
        seen.add(row.id);
      }
      const images = await Promise.all(
        rows.map((row) => {
          const art = row.display_image;
          return art?.url && (!art.attribution_required || art.public_attribution)
            ? loadPicture(art.url, signal)
            : null;
        }),
      );
      signal.throwIfAborted();
      box(p, 0, 0, width, height, 0, paper);
      box(p, 0, 0, width, 176, 0, ink);
      box(p, 0, 176, width, 6, 0, accent);
      if (logo) p.drawImage(logo, 52, 30, 174, 116);
      text(p, batch.title.toLocaleUpperCase(), logo ? 260 : 60, 105, 635, 46, paper, true);
      p.textAlign = 'right';
      text(p, stamp, 1140, 80, 265, 21, paper);
      text(
        p,
        (language === 'ru' ? 'Всего моделей' : 'Total models') + ' · ' + batch.total,
        1140,
        115,
        265,
        20,
        '#d3d6da',
      );
      p.textAlign = 'left';
      rows.forEach((row, i) => {
        if (row.display_image && !images[i]) missing++;
        drawCopy(p, row, images[i], i, opts);
      });
      box(p, 60, 1616, 1080, 2, 0, '#cbd0d4');
      text(p, 'OMA VERSTAS', 60, 1660, 330, 21, ink, true);
      p.textAlign = 'right';
      text(p, `${pages.length + 1}  /  ${count}`, 1140, 1660, 220, 21, muted);
      p.textAlign = 'left';
      pages.push(
        await new Promise<Blob>((resolve, reject) =>
          sheet.toBlob(
            (b) => (b ? resolve(b) : reject(new Error('Page unavailable'))),
            'image/jpeg',
            0.93,
          ),
        ),
      );
      signal.throwIfAborted();
      opts.onProgress(seen.size);
    }
  }
  signal.throwIfAborted();
  const file = imagePdf(pages, sheet.width, sheet.height);
  sheet.width = sheet.height = 0;
  return {
    file,
    missing,
    name: `Oma-Verstas-${scope}-${list ? 'list' : 'grid'}-${date.toLocaleDateString('sv-SE')}.pdf`,
  };
}
