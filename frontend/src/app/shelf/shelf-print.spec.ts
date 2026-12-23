import { imagePdf } from './shelf-print';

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
