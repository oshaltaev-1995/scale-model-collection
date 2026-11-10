import { DOCUMENT } from '@angular/common';
import { inject, Injectable } from '@angular/core';

export interface DisplayHistoricalDate {
  start: string | null;
  end: string | null;
  precision: 'exact_day' | 'month' | 'year' | 'range' | 'approximate' | 'unknown';
  display_text: string | null;
}

@Injectable({ providedIn: 'root' })
export class DisplayFormatService {
  private readonly document = inject(DOCUMENT);
  private readonly locale = this.document.documentElement.lang === 'ru' ? 'ru-RU' : 'en-GB';

  money(amount: string | number | null, currency: string | null): string {
    if (amount === null || !currency) return '';
    const input = String(amount);
    const parsed = input.match(/^(-?)(\d+)(?:\.(\d+))?$/u);
    if (!parsed) return `${input} ${currency}`;

    const sign = parsed[1];
    const integer = parsed[2].replace(/^0+(?=\d)/u, '');
    const fraction = (parsed[3] ?? '').replace(/0+$/u, '');
    const parts = new Intl.NumberFormat(this.locale).formatToParts(1000.1);
    const group = parts.find((part) => part.type === 'group')?.value ?? ',';
    const decimal = parts.find((part) => part.type === 'decimal')?.value ?? '.';
    const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/gu, group);
    const value = `${sign}${grouped}${fraction ? `${decimal}${fraction}` : ''}`;
    return `${value} ${currency}`;
  }

  historicalDate(value: DisplayHistoricalDate | null): string {
    if (!value) return $localize`:@@dateNotRecorded:Date not recorded`;
    if (value.display_text && !this.isStructuredDateRendering(value)) return value.display_text;
    if (value.precision === 'unknown') return $localize`:@@dateUnknown:Unknown`;
    if (!value.start) return $localize`:@@dateNotRecorded:Date not recorded`;
    if (value.precision === 'year') return value.start.slice(0, 4);
    if (value.precision === 'month') {
      return this.formatDate(value.start, { month: 'long', year: 'numeric' });
    }
    if (value.precision === 'range' && value.end) {
      return `${this.formatDate(value.start)} – ${this.formatDate(value.end)}`;
    }
    return this.formatDate(value.start);
  }

  period(value: string): string {
    if (/^\d{4}-\d{2}$/u.test(value)) {
      return this.formatDate(`${value}-01`, { month: 'long', year: 'numeric' });
    }
    return value;
  }

  dateTime(value: string | null): string {
    if (!value) return '';
    const date = new Date(value);
    return Number.isNaN(date.getTime())
      ? value
      : new Intl.DateTimeFormat(this.locale, {
          dateStyle: 'medium',
          timeStyle: 'short',
        }).format(date);
  }

  private formatDate(
    value: string,
    options: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long', year: 'numeric' },
  ): string {
    const date = new Date(`${value.slice(0, 10)}T00:00:00Z`);
    return Number.isNaN(date.getTime())
      ? value
      : new Intl.DateTimeFormat(this.locale, { ...options, timeZone: 'UTC' }).format(date);
  }

  private isStructuredDateRendering(value: DisplayHistoricalDate): boolean {
    if (!value.start || !value.display_text) return false;
    const normalize = (text: string) =>
      text.toLocaleLowerCase().replace(/[.,]/gu, '').replace(/\s+/gu, ' ').trim();
    const text = normalize(value.display_text);
    const date = new Date(`${value.start.slice(0, 10)}T00:00:00Z`);
    if (Number.isNaN(date.getTime())) return false;
    if (value.precision === 'year') {
      return new RegExp(`^${value.start.slice(0, 4)}(?: (?:г|год|year))?$`, 'u').test(text);
    }
    if (value.precision !== 'exact_day' && value.precision !== 'month') return false;
    const options: Intl.DateTimeFormatOptions =
      value.precision === 'month'
        ? { month: 'long', year: 'numeric', timeZone: 'UTC' }
        : { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' };
    const standard = ['en-GB', 'ru-RU'].map((locale) =>
      normalize(new Intl.DateTimeFormat(locale, options).format(date)),
    );
    if (value.precision === 'exact_day') {
      standard.push(
        normalize(value.start.slice(0, 10)),
        normalize(value.start.slice(0, 10).split('-').reverse().join('.')),
      );
    }
    return standard.includes(text);
  }
}
