import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import {
  inject,
  Component,
  ElementRef,
  EventEmitter,
  Input,
  Output,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';

import { InfoDisclosure } from '../ui/info-disclosure';
import { SearchablePickerOption } from '../ui/searchable-picker';

export type CatalogueFilterSort = 'catalogue' | 'title' | 'article';

@Component({
  selector: 'app-catalogue-filter-toolbar',
  imports: [FormsModule, InfoDisclosure],
  templateUrl: './catalogue-filter-toolbar.html',
  styleUrl: './catalogue-filter-toolbar.scss',
})
export class CatalogueFilterToolbar {
  private readonly mobile = inject(MOBILE_WORKSPACE);
  protected get compact() {
    return this.mobile && this.idPrefix === 'shelf';
  }
  @Input() idPrefix = 'catalogue';
  @Input() search = '';
  @Input() scopedSearch = false;
  @Input() searchScopeLabel = '';
  @Input() brandId = '';
  @Input() sort: CatalogueFilterSort = 'catalogue';
  @Input() brandOptions: SearchablePickerOption[] = [];
  @Input() filtersLoading = false;
  @Input() filtersError = '';
  @Input() activeFilters = false;
  @Input() expanded = false;
  @Input() hasContextFilters = false;
  @Input() hasManufacturerFilter = false;

  @Output() readonly scopedSearchChange = new EventEmitter<boolean>();
  @Output() readonly searchChange = new EventEmitter<string>();
  @Output() readonly sortChange = new EventEmitter<CatalogueFilterSort>();
  @Output() readonly expandedChange = new EventEmitter<boolean>();
  @Output() readonly submitted = new EventEmitter<void>();
  @Output() readonly cleared = new EventEmitter<void>();
  @Output() readonly retryFilters = new EventEmitter<void>();

  @ViewChild('filterDetails') private filterDetails?: ElementRef<HTMLDetailsElement>;
  @ViewChild('queryInput') private queryInput?: ElementRef<HTMLInputElement>;

  focusSearch(): void {
    const details = this.filterDetails?.nativeElement;
    const input = this.queryInput?.nativeElement;
    if (!details || !input) return;
    if (!details.open) {
      details.open = true;
      this.expanded = true;
      this.expandedChange.emit(true);
    }
    input.focus({ preventScroll: true });
    input.scrollIntoView({ block: 'center', behavior: 'auto' });
  }

  protected onToggle(event: Event): void {
    const open = (event.target as HTMLDetailsElement).open;
    if (open === this.expanded) return;
    this.expanded = open;
    this.expandedChange.emit(open);
  }

  protected updateSearch(value: string): void {
    this.search = value;
    this.searchChange.emit(value);
  }

  protected get activeBrandLabel(): string {
    return this.brandOptions.find((option) => option.value === this.brandId)?.label ?? '';
  }

  protected updateSort(value: CatalogueFilterSort): void {
    this.sort = value;
    this.sortChange.emit(value);
  }
}
