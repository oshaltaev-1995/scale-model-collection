import { DOCUMENT } from '@angular/common';
import { TestBed } from '@angular/core/testing';

import { DisplayFormatService } from './display-format.service';

describe('DisplayFormatService', () => {
  function service(lang: 'en' | 'ru'): DisplayFormatService {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [{ provide: DOCUMENT, useValue: { documentElement: { lang } } }],
    });
    return TestBed.inject(DisplayFormatService);
  }

  it('removes meaningless decimal zeroes without dropping meaningful fractions', () => {
    const display = service('en');
    expect(display.money('125.0000', 'EUR')).toBe('125 EUR');
    expect(display.money('125.2500', 'EUR')).toBe('125.25 EUR');
    expect(display.money('12345678901234567890.1250', 'EUR')).toBe(
      '12,345,678,901,234,567,890.125 EUR',
    );
  });

  it('formats structured dates for each active locale and preserves collector text', () => {
    const exact = {
      start: '2026-08-25',
      end: null,
      precision: 'exact_day' as const,
      display_text: null,
    };
    expect(service('en').historicalDate(exact)).toBe('25 August 2026');
    expect(service('ru').historicalDate(exact)).toContain('25 августа 2026');
    expect(
      service('ru').historicalDate({
        ...exact,
        precision: 'approximate',
        display_text: 'ок. 1985',
      }),
    ).toBe('ок. 1985');
  });

  it('formats job timestamps with the active locale instead of exposing raw ISO text', () => {
    const iso = '2026-08-29T12:34:00Z';
    const en = service('en').dateTime(iso);
    const ru = service('ru').dateTime(iso);

    expect(en).toContain('2026');
    expect(ru).toContain('2026');
    expect(en).not.toBe(iso);
    expect(ru).not.toBe(iso);
  });
});
