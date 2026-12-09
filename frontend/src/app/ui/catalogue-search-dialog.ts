import {
  Component,
  EventEmitter,
  HostListener,
  inject,
  input,
  OnDestroy,
  OnInit,
  Output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { DialogFocusDirective } from './dialog-focus.directive';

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
  @Output() readonly dismissed = new EventEmitter<void>();

  protected query = this.initialQuery();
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

  protected clearQuery(field: HTMLInputElement): void {
    this.query = '';
    field.focus();
  }

  protected async search(): Promise<void> {
    if (this.submitting() || this.closed) return;
    this.submitting.set(true);
    // A resolved false also covers an unchanged search URL skipped by the router.
    const completed = await this.router
      .navigate(['/catalogue/search'], { queryParams: { q: this.query.trim() || null } })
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

  private initialQuery(): string {
    const value = this.router.parseUrl(this.router.url).queryParams['q'];
    return typeof value === 'string' ? value : '';
  }
}
