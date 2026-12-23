import { changePrecision, draftDate, readDate } from './history-date';
import { historyChanges, historyDraft, validHistory } from './copy-history';
import { HistoricalDate } from '../core/collection.service';

describe('Optional collector dates', () => {
  it('does not create a purchase for whitespace in optional fields', () => {
    const v = historyDraft();
    v.source = '   ';
    v.price = ' ';
    expect(historyChanges(v, false)).toBeUndefined();
    v.packaging = 'Box';
    expect(historyChanges(v, true)).toEqual({ packaging: 'Box' });
  });
  it('keeps the year through precision switches without supplying an imaginary day', () => {
    const d = draftDate();
    changePrecision(d, 'year');
    d.year = '1975';
    const year = { precision: 'year', start: '1975-01-01', end: '1975-12-31', display_text: null };
    expect(readDate(d)).toEqual(year);
    changePrecision(d, 'exact_day');
    expect(readDate(d)).toBeUndefined();
    changePrecision(d, 'year');
    expect(readDate(d)).toEqual(year);
    changePrecision(d, 'month');
    expect(readDate(d)).toBeUndefined();
    d.month = '04';
    expect(readDate(d)).toMatchObject({
      precision: 'month',
      start: '1975-04-01',
      end: '1975-04-30',
    });
  });
  it.each([
    ['1900', '28'],
    ['1976', '29'],
    ['2000', '29'],
    ['2100', '28'],
  ])('uses the calendar in February %s', (year, end) => {
    const d = draftDate();
    changePrecision(d, 'month');
    d.year = year;
    d.month = '02';
    expect(readDate(d)?.end).toBe(year + '-02-' + end);
  });
  it('rejects broken dates and leaves a cleared draft completely optional', () => {
    const v = historyDraft();
    for (const bad of ['1975-02-29', '1975-13-01', '1975-12', '10000-01-01']) {
      v.acquired.day = bad;
      expect(validHistory(v, false)).toBe(false);
    }
    changePrecision(v.acquired, 'year');
    for (const bad of ['0000', 'abc', '19', '19xx', '19000']) {
      v.acquired.year = bad;
      expect(validHistory(v, false)).toBe(false);
    }
    v.acquired.year = '';
    expect(historyChanges(v, false)).toBeUndefined();
  });
  it('allows overlapping bounds, rejects an impossible order and retains the original note', () => {
    const original: HistoricalDate = {
      precision: 'approximate',
      start: '1976-02-01',
      end: '1976-05-01',
      display_text: 'spring 1976',
    };
    const v = historyDraft();
    v.acquired = draftDate(original);
    v.left = draftDate({
      precision: 'year',
      start: '1976-01-01',
      end: '1976-12-31',
      display_text: null,
    });
    expect(validHistory(v, true)).toBe(true);
    expect(historyChanges(v, true)?.acquisition?.date).toEqual(original);
    v.left.year = '1975';
    expect(validHistory(v, true)).toBe(false);
    expect(validHistory(v, true, true)).toBe(false);
    expect(validHistory(v, false)).toBe(true);
  });
});
