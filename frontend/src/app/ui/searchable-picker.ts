import {
  Component,
  ElementRef,
  EventEmitter,
  HostListener,
  inject,
  Input,
  Output,
  signal,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';

import { vehicleSearch } from '../core/marque-search';
import { localizedCountNoun } from '../core/localized-count';
import { InfoDisclosure } from './info-disclosure';

export interface SearchablePickerOption {
  value: string;
  label: string;
  description?: string;
}

@Component({
  imports: [FormsModule, InfoDisclosure],
  selector: 'app-searchable-picker',
  styleUrl: './searchable-picker.scss',
  templateUrl: './searchable-picker.html',
})
export class SearchablePicker {
  private readonly element = inject<ElementRef<HTMLElement>>(ElementRef);
  @Input({ required: true }) label = '';
  @Input() placeholder = '';
  @Input() emptyLabel = $localize`:@@searchablePickerEmpty:No matching options`;
  @Input() options: SearchablePickerOption[] = [];
  @Input() value = '';
  @Input() disabled = false;
  @Input() required = false;
  @Input() requiredHint = '';
  @Input() remote = false;
  @Input() loading = false;
  @Input() hasMore = false;
  @Input() showSelectedSummary = false;
  @Output() readonly valueChange = new EventEmitter<string>();
  @Output() readonly queryChange = new EventEmitter<string>();
  @Output() readonly loadMore = new EventEmitter<void>();
  @ViewChild('queryInput') private queryInput?: ElementRef<HTMLInputElement>;

  protected readonly open = signal(false);
  protected readonly activeIndex = signal(0);
  protected query = '';
  private readonly uid = `picker-${crypto.randomUUID()}`;
  protected readonly inputId = `${this.uid}-input`;
  protected readonly listId = `${this.uid}-list`;
  protected readonly selectionId = `${this.uid}-selection`;

  protected selectedLabel(): string {
    return this.options.find((option) => option.value === this.value)?.label ?? '';
  }

  protected filteredOptions(): SearchablePickerOption[] {
    if (this.remote) return this.options;
    const query = this.query.trim().toLocaleLowerCase();
    if (!query) return this.options;
    const matches = vehicleSearch(query);
    return this.options.filter((option) =>
      matches(`${option.label} ${option.description ?? ''}`.toLocaleLowerCase()),
    );
  }

  protected optionCountLabel(): string {
    const count = this.filteredOptions().length;
    return `${count} ${localizedCountNoun(count, 'variant')}`;
  }

  protected show(): void {
    if (this.disabled) return;
    this.query = '';
    this.activeIndex.set(
      Math.max(
        0,
        this.filteredOptions().findIndex((row) => row.value === this.value),
      ),
    );
    this.open.set(true);
    if (this.remote) this.queryChange.emit(this.query);
  }

  protected updateQuery(): void {
    this.open.set(true);
    this.activeIndex.set(0);
    if (this.remote) this.queryChange.emit(this.query);
  }

  protected requestMore(event: MouseEvent): void {
    event.preventDefault();
    event.stopPropagation();
    this.loadMore.emit();
  }

  protected select(option: SearchablePickerOption): void {
    this.value = option.value;
    this.valueChange.emit(option.value);
    this.query = '';
    this.open.set(false);
    queueMicrotask(() => this.queryInput?.nativeElement.focus());
  }

  protected clear(): void {
    this.value = '';
    this.valueChange.emit('');
    this.query = '';
    this.open.set(false);
  }

  protected keydown(event: KeyboardEvent): void {
    const options = this.filteredOptions();
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!this.open()) this.open.set(true);
      const delta = event.key === 'ArrowDown' ? 1 : -1;
      this.activeIndex.set(Math.max(0, Math.min(options.length - 1, this.activeIndex() + delta)));
    } else if (event.key === 'Enter' && this.open() && options[this.activeIndex()]) {
      event.preventDefault();
      this.select(options[this.activeIndex()]);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      this.open.set(false);
      this.query = '';
    }
  }

  protected optionId(index: number): string {
    return `${this.uid}-option-${index}`;
  }

  @HostListener('document:click', ['$event'])
  protected outsideClick(event: Event): void {
    const host = this.element.nativeElement;
    if (!host.contains(event.target as Node)) this.open.set(false);
  }
}
