import { drawSummary } from './report-summary';
import { box, text, loadPicture, imagePdf } from './shelf-print';
import { reportTitle, ReportBlock, ReportView } from './report-view';

const paper = '#f5efe8',
  navy = '#243447',
  ink = '#192431',
  accent = '#a8393c';
const width = 1200,
  height = 1697,
  content = 1080;
export async function printReport(data: ReportView, signal: AbortSignal) {
  const [logo] = await Promise.all([
    loadPicture('brand/oma-verstas-primary-monochrome-light.svg', signal),
    document.fonts.load('400 24px "Russo One"', 'Отчёт Report'),
    document.fonts.load('500 20px "IBM Plex Sans Variable"', 'Отчёт Report'),
  ]);
  const canvas = document.createElement('canvas');
  canvas.width = width * 1.5;
  canvas.height = Math.round(height * 1.5);
  const pen = canvas.getContext('2d', { alpha: false });
  if (!pen) throw new Error('Canvas unavailable');
  const p = pen;
  p.scale(1.5, 1.5);
  const pages: Blob[] = [];
  let y = 0;
  function page() {
    signal.throwIfAborted();
    box(p, 0, 0, width, height, 0, paper);
    box(p, 0, 0, width, 170, 0, ink);
    box(p, 0, 170, width, 6, 0, accent);
    if (logo) p.drawImage(logo, 52, 24, 174, 116);
    text(p, reportTitle.toLocaleUpperCase(), logo ? 256 : 60, 85, 880, 43, paper, true);
    text(p, data.range, logo ? 256 : 60, 128, 880, 25, '#d3d6da');
    box(p, 60, 1606, content, 2, 0, '#c7c9cd');
    text(p, 'OMA VERSTAS', 60, 1650, 620, 23, navy, true);
    p.textAlign = 'right';
    text(p, String(pages.length + 1), 1140, 1650, 160, 24, accent, true);
    p.textAlign = 'left';
    y = 213;
  }
  async function finish() {
    signal.throwIfAborted();
    pages.push(
      await new Promise<Blob>((resolve, reject) =>
        canvas.toBlob(
          (b) => (b ? resolve(b) : reject(new Error('Report page unavailable'))),
          'image/jpeg',
          0.94,
        ),
      ),
    );
  }
  function cells(block: ReportBlock, values: string[], header: boolean) {
    let x = 60;
    values.forEach((value, i) => {
      const w = content * block.widths[i];
      const right = i >= block.numeric;
      p.textAlign = right ? 'right' : 'left';
      const margin = block.columns.length > 5 ? 7 : 15;
      const pos = right ? x + w - margin : x + margin;
      if (header) {
        p.fillStyle = paper;
        p.font = '500 20px "IBM Plex Sans Variable",sans-serif';
        p.fillText(value, pos, y + 32, w - margin * 2);
      } else if (right) {
        // Fit all digits, even for the largest supported currency values.
        p.fillStyle = ink;
        p.font = '600 22px "IBM Plex Sans Variable",sans-serif';
        p.fillText(value, pos, y + 40, w - margin * 2);
      } else {
        p.font = '500 21px "IBM Plex Sans Variable",sans-serif';
        text(
          p,
          value,
          pos,
          y + (p.measureText(value).width <= w - margin * 2 ? 40 : 27),
          w - margin * 2,
          21,
          navy,
          false,
          2,
        );
      }
      x += w;
    });
    p.textAlign = 'left';
  }
  function heading(block: ReportBlock) {
    text(p, block.title, 60, y + 32, content, 29, accent, true);
    y += 52;
    box(p, 60, y, content, 48, 9, navy);
    cells(block, block.columns, true);
    y += 48;
  }
  page();
  drawSummary(p, data);
  const details = data.blocks.filter(
    (block) => block !== data.summary.cash || block.rows.length > 3,
  );
  if (details.length) {
    await finish();
    page();
  }
  for (const block of details) {
    if (y + 166 > 1584) {
      await finish();
      page();
    }
    heading(block);
    for (const [index, row] of block.rows.entries()) {
      if (y + 66 > 1584) {
        await finish();
        page();
        heading(block);
      }
      if (index % 2 === 0) box(p, 60, y, content, 65, 0, '#ebe5dd');
      cells(block, row, false);
      y += 66;
    }
    y += 26;
  }
  await finish();
  signal.throwIfAborted();
  const pdf = imagePdf(pages, canvas.width, canvas.height);
  canvas.width = canvas.height = 0;
  return pdf;
}
