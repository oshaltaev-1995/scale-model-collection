import { box, text } from './shelf-print';
import { ReportView } from './report-view';

const highlights = $localize`:@@ledgerHighlights:Period summary`;
const mainMakers = $localize`:@@ledgerLeaders:Acquisitions by manufacturer`;
const difference = $localize`:@@ledgerChange:Acquisitions minus departures`;
const navy = '#243447',
  paper = '#f5efe8',
  red = '#a8393c',
  muted = '#526170';
const content = 1080;
export function drawSummary(p: CanvasRenderingContext2D, data: ReportView) {
  const { cash, leaders, signed, positions, acquired, asOf, language } = data.summary;
  const share = new Intl.NumberFormat(language, { style: 'percent', maximumFractionDigits: 1 });
  function right(
    value: string,
    x: number,
    y: number,
    max: number,
    size: number,
    colour: string,
    weight = 600,
  ) {
    p.textAlign = 'right';
    p.fillStyle = colour;
    p.font = weight + ' ' + size + 'px "IBM Plex Sans Variable",sans-serif';
    p.fillText(value, x, y, max);
    p.textAlign = 'left';
  }
  text(p, highlights, 60, 261, content, 42, navy, true);
  box(p, 60, 300, content, 150, 20, navy);
  data.cards.forEach(([label, value], i) => {
    const x = 60 + i * 270;
    if (i) box(p, x, 328, 1, 94, 0, '#556477');
    text(p, label, x + 26, 347, 221, 24, paper);
    text(p, String(value), x + 26, 415, 221, 52, paper, true);
  });
  let y = 616;
  if (positions) {
    right(positions.scope, 1140, 259, 540, 23, muted, 500);
    p.textAlign = 'center';
    positions.columns.forEach(({ label, value }, i) => {
      const x = 240 + 360 * i;
      if (i) box(p, x - 180, 485, 1, 68, 0, '#c7c9cd');
      text(p, label, x, 500, 343, 23, muted);
      p.font = '400 38px "Russo One",sans-serif';
      p.fillStyle = navy;
      p.fillText(value, x, 550, 333);
    });
    p.textAlign = 'left';
    y = 662;
    if (positions.hint) {
      text(p, positions.hint, 60, 597, content, 21, muted);
      y += 40;
    }
  } else {
    text(p, difference, 60, 501, 940, 24, muted);
    right(signed, 1140, 501, 155, 30, navy);
  }
  text(p, cash.title, 60, y - 32, content, 32, red, true);
  if (cash.rows.length) {
    box(p, 60, y, content, 54, 10, '#e6e1d9');
    cash.columns.forEach((value, i) => right(value, 396 + 360 * i, y + 35, 327, 20, navy));
    y += 54;
    for (const row of cash.rows.slice(0, 3)) {
      row.forEach((value, i) => right(value, 396 + 360 * i, y + 39, 320, 30, navy));
      y += 57;
      box(p, 60, y, content, 1, 0, '#d3d2cc');
    }
    if (cash.rows.length > 3) {
      text(
        p,
        $localize`:@@ledgerMoreCurrencies:Three most used currencies shown. All currencies are listed on the next page.`,
        60,
        y + 32,
        content,
        21,
        muted,
      );
      y += 40;
    }
  } else {
    text(
      p,
      $localize`:@@ledgerNoMoney:No purchase or sale amounts recorded for this period.`,
      60,
      y + 29,
      content,
      24,
      muted,
    );
    y += 55;
  }
  y += 62;
  if (leaders.length) {
    text(p, mainMakers, 60, y, content, 32, red, true);
    y += 26;
    for (const { maker, count } of leaders) {
      text(p, maker, 60, y + 33, 455, 23, navy);
      box(p, 540, y + 15, 423, 16, 8, '#deddd6');
      box(p, 540, y + 15, Math.max(3, (423 * count) / acquired), 16, 8, navy);
      right(String(count) + '  ·  ' + share.format(count / acquired), 1140, y + 32, 158, 22, navy);
      y += 44;
    }
  } else {
    text(
      p,
      data.empty
        ? $localize`:@@ledgerEmpty:No transactions recorded for this period.`
        : $localize`:@@ledgerNoEntries:No acquisitions recorded for this period.`,
      60,
      y,
      content,
      25,
      muted,
    );
  }
  const bottom = Math.max(y + 34, 1310);
  box(p, 60, bottom, content, 67, 12, navy);
  text(p, data.stock.join('     /     '), 84, bottom + 43, 860, 24, paper);
  right(asOf, 1114, bottom + 43, 162, 22, paper);
  data.notes.forEach((note, i) => text(p, note, 60, bottom + 103 + i * 28, content, 22, muted));
}
