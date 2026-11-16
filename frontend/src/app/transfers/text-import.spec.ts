import { makeTextImport, readTextImport } from './text-import';

function rows(text: string): Promise<string[][]> {
  const file = makeTextImport(text);
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = reject;
    reader.onload = () => {
      resolve(
        String(reader.result)
          .split('\r\n')
          .map((row) => row.split('\t').map((cell) => cell.slice(1, -1).replaceAll('""', '"'))),
      );
    };
    reader.readAsText(file);
  });
}

describe('plain-text model import', () => {
  it('prepares separate editable fields and keeps the original line', async () => {
    const source = 'ГАЗ-69, зелёный, купил за 2000 рублей';
    const [header, item] = await rows(source);
    expect(header).toEqual([
      'Name',
      'Colour',
      'Acquisition type',
      'Acquisition price',
      'Acquisition currency',
      'Original line',
    ]);
    expect(item).toEqual(['ГАЗ-69', 'зелёный', 'purchase', '2000', 'RUB', source]);
  });

  it('preserves zero, locale decimals and spaces in grouped prices', async () => {
    const [, localized, zero] = await rows(
      'УАЗ-469; цвет: тёмно-синий; купила за 1 200,50 евро\r\nLada Niva, blue, bought for €0\n',
    );
    expect(localized.slice(0, 5)).toEqual(['УАЗ-469', 'тёмно-синий', 'purchase', '1200.50', 'EUR']);
    expect(zero.slice(0, 5)).toEqual(['Lada Niva', 'blue', 'purchase', '0', 'EUR']);
  });

  it('leaves conflicting colours and ambiguous currencies blank for correction', async () => {
    const source = 'Ford Capri, red, blue, bought for $25';
    const [, item] = await rows(source);
    expect(item).toEqual(['Ford Capri', '', 'purchase', '25', '', source]);
    const [, noCurrency] = await rows('Москвич-412, купил за 300');
    expect(noCurrency.slice(0, 5)).toEqual(['Москвич-412', '', 'purchase', '300', '']);
  });

  it('keeps arbitrary prose and years intact instead of discarding parts', async () => {
    const source = 'Ford "Special", 1985, red and cream, inherited long ago';
    const [, first, second] = await rows(`\uFEFF${source}\nМосквич-408`);
    expect(first).toEqual([source, '', '', '', '', '']);
    expect(second).toEqual(['Москвич-408', '', '', '', '', '']);
  });

  it('does not reinterpret cells in existing pasted tabular data', async () => {
    const source = 'Name\tNotes\nМосквич-408\tзелёный, купил за 2000 рублей';
    expect(makeTextImport(source).name).toBe('pasted-list.csv');
    expect(await rows(source)).toEqual([
      ['Name', 'Notes'],
      ['Москвич-408', 'зелёный, купил за 2000 рублей'],
    ]);
  });

  it('rejects unsupported bytes and oversized inputs before uploading', async () => {
    const file = (bytes: Uint8Array) =>
      ({ size: bytes.byteLength, arrayBuffer: async () => bytes.buffer }) as File;
    await expect(readTextImport(file(new Uint8Array([0xff, 0xfe])))).rejects.toMatchObject({
      code: 'invalid',
    });
    expect(() => makeTextImport('Model\0name')).toThrow('invalid');
    expect(() => makeTextImport('x\n'.repeat(10_000))).toThrow('too-large');
    expect(() => makeTextImport(' \n')).toThrow('empty');
  });
});
