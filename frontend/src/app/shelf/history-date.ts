import { Component, inject, input, LOCALE_ID } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HistoricalDate } from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';

type Mode = 'exact_day' | 'month' | 'year' | 'original';
export function draftDate(original?: HistoricalDate | null) {
  const precision = original?.precision;
  const mode: Mode =
    !original || precision === 'exact_day' || (precision === 'unknown' && !original.display_text)
      ? 'exact_day'
      : precision === 'year' || precision === 'month'
        ? precision
        : 'original';
  return {
    original,
    mode,
    day: mode === 'exact_day' ? (original?.start ?? '') : '',
    year: original?.start?.slice(0, 4) ?? '',
    month:
      precision === 'month' || precision === 'exact_day'
        ? (original?.start?.slice(5, 7) ?? '')
        : '',
    incomplete: false,
  };
}
export type DateDraft = ReturnType<typeof draftDate>;

export function changePrecision(d: DateDraft, mode: Mode) {
  if (d.mode === 'exact_day' && !d.incomplete) {
    d.year = d.day.slice(0, 4);
    d.month = d.day.slice(5, 7);
  }
  if (mode === 'exact_day' && (d.year !== d.day.slice(0, 4) || d.month !== d.day.slice(5, 7))) {
    d.day = '';
  }
  // An empty finer field must not silently erase the previous, less precise date.
  d.incomplete = mode === 'exact_day' && !d.day && !!(d.year || d.month || d.mode === 'original');
  d.mode = mode;
}

// null means intentionally blank. undefined marks an unfinished or invalid date.
export function readDate(d: DateDraft): HistoricalDate | null | undefined {
  const { mode, year, month, day, original } = d;
  if (mode === 'original') return original;
  if (d.incomplete) return undefined;
  let start: string,
    end: string | null = null;
  if (mode === 'exact_day') {
    if (!day) return original?.precision === 'unknown' && !original.display_text ? original : null;
    if (!/^\d{4}-\d{2}-\d{2}$/u.test(day) || day.startsWith('0000')) return undefined;
    const parsed = new Date(day + 'T00:00:00Z');
    if (!Number.isFinite(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== day)
      return undefined;
    start = day;
  } else {
    if (!year && (mode === 'year' || !month)) return null;
    if (!/^\d{4}$/u.test(year) || year === '0000') return undefined;
    if (mode === 'year') {
      start = year + '-01-01';
      end = year + '-12-31';
    } else {
      if (!/^(0[1-9]|1[0-2])$/u.test(month)) return undefined;
      start = year + '-' + month + '-01';
      const last = new Date(start + 'T00:00:00Z');
      last.setUTCMonth(last.getUTCMonth() + 1, 0);
      end = last.toISOString().slice(0, 10);
    }
  }
  if (original?.precision === mode && original.start === start) return original;
  return { precision: mode, start, end, display_text: null };
}

@Component({
  selector: 'app-history-date',
  imports: [FormsModule],
  templateUrl: './history-date.html',
  styleUrl: './history-date.scss',
})
export class HistoryDate {
  readonly draft = input.required<DateDraft>();
  readonly label = input.required<string>();
  protected readonly format = inject(DisplayFormatService);
  private readonly language = inject(LOCALE_ID);
  protected readonly months = Array.from({ length: 12 }, (_, i) => ({
    id: String(i + 1).padStart(2, '0'),
    title: new Intl.DateTimeFormat(this.language, { month: 'long', timeZone: 'UTC' }).format(
      Date.UTC(2000, i, 1),
    ),
  }));
  protected readonly opts = { standalone: true };
  protected readonly change = changePrecision;
  protected readonly read = readDate;
  protected setDay(d: DateDraft, field: HTMLInputElement) {
    d.day = field.value;
    d.incomplete = field.validity.badInput;
  }
  protected clear(d: DateDraft) {
    Object.assign(d, draftDate(), {
      original: d.original,
      mode: d.mode === 'original' ? 'exact_day' : d.mode,
    });
  }
}
