import {
  Component,
  EventEmitter,
  HostListener,
  inject,
  input,
  linkedSignal,
  OnDestroy,
  OnInit,
  Output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import {
  normalizeCollectorQuery,
  validCollectorQuery,
} from '../collectors/collector-directory-page.query';
import { DialogFocusDirective } from './dialog-focus.directive';

type SearchScope = 'models' | 'collectors';

@Component({
  selector: 'app-catalogue-search-dialog',
  imports: [DialogFocusDirective, FormsModule],
  templateUrl: './catalogue-search-dialog.html',
  styleUrl: './catalogue-search-dialog.scss',
})
export class CatalogueSearchDialog implements OnInit, OnDestroy {
  private readonly router = inject(Router);
  private readonly previousOverflow = document.body.style.overflow;
  private closed = false;

  readonly panelTop = input(105, { transform: (top: number) => Math.max(0, top) });
  readonly collectorsEnabled = input(false);
  readonly initialScope = input<SearchScope>('models');
  @Output() readonly dismissed = new EventEmitter<void>();

  protected readonly scope = linkedSignal<SearchScope>(() =>
    this.collectorsEnabled() ? this.initialScope() : 'models',
  );
  protected readonly modelPlaceholder = $localize`:@@catalogueSearchPlaceholder:Model or number`;
  protected readonly collectorPlaceholder = $localize`:@@collectorDirectorySearchPlaceholder:Name or @handle`;
  protected readonly queries = this.initialQueries();
  protected readonly invalid = signal(false);
  protected readonly submitting = signal(false);

  ngOnInit(): void {
    document.body.style.overflow = 'hidden';
  }

  ngOnDestroy(): void {
    this.closed = true;
    document.body.style.overflow = this.previousOverflow;
  }

  protected dismiss(): void {
    if (this.closed) return;
    this.closed = true;
    this.dismissed.emit();
  }

  protected selectScope(scope: SearchScope, field: HTMLInputElement): void {
    if (this.submitting() || !this.collectorsEnabled()) return;
    this.scope.set(scope);
    this.invalid.set(false);
    field.focus();
  }

  protected updateQuery(value: string): void {
    this.queries[this.scope()] = value;
    this.invalid.set(false);
  }

  protected clearQuery(field: HTMLInputElement): void {
    this.updateQuery('');
    field.focus();
  }

  protected async search(field: HTMLInputElement): Promise<void> {
    if (this.submitting() || this.closed) return;
    const collectors = this.collectorsEnabled() && this.scope() === 'collectors';
    const query = collectors
      ? normalizeCollectorQuery(this.queries.collectors)
      : this.queries.models.trim();
    if (collectors && !validCollectorQuery(query)) {
      this.invalid.set(true);
      field.focus();
      return;
    }
    this.submitting.set(true);
    // A resolved false also covers an unchanged search URL skipped by the router.
    const completed = await this.router
      .navigate([collectors ? '/collectors' : '/catalogue/search'], {
        queryParams: { q: query || null },
      })
      .then(
        () => true,
        () => false,
      );
    this.submitting.set(false);
    if (completed) this.dismiss();
  }

  @HostListener('document:keydown.escape', ['$event'])
  protected closeOnEscape(event: Event): void {
    event.preventDefault();
    this.dismiss();
  }

  private initialQueries(): Record<SearchScope, string> {
    const url = this.router.parseUrl(this.router.url);
    const segments = url.root.children['primary']?.segments ?? [];
    const first = segments[0]?.path;
    const page = first === 'ru' || first === 'en' ? segments[1]?.path : first;
    const value = url.queryParams['q'];
    const query = typeof value === 'string' ? value : '';
    return {
      models: page === 'catalogue' ? query : '',
      collectors: page === 'collectors' ? query : '',
    };
  }
}
