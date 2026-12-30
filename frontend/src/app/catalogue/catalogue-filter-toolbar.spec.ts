import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';

@Component({
  imports: [CatalogueFilterToolbar],
  template: `
    <app-catalogue-filter-toolbar [hasContextFilters]="showContext()">
      <label catalogueContextFilters for="ownership">
        Collection status
        <select id="ownership">
          <option value="owned">In my collection</option>
        </select>
      </label>
    </app-catalogue-filter-toolbar>
    <div id="model-results">Models remain outside the filters</div>
  `,
})
class ToolbarHost {
  readonly showContext = signal(false);
}

describe('CatalogueFilterToolbar', () => {
  let fixture: ComponentFixture<CatalogueFilterToolbar>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogueFilterToolbar, ToolbarHost],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueFilterToolbar);
    fixture.detectChanges();
    await fixture.whenStable();
  });

  afterEach(() => fixture.destroy());

  it('uses a scoped search label only when the caller identifies a section', () => {
    const label = () =>
      fixture.nativeElement.querySelector('label[for="catalogue-query"]') as HTMLElement;
    expect(label().textContent).toContain('Search Catalogue');
    fixture.componentRef.setInput('scopedSearch', true);
    fixture.detectChanges();
    expect(label().textContent).toContain('Search in this section');
    expect(label().textContent).not.toContain('Search Catalogue');
    fixture.componentRef.setInput('scopedSearch', false);
    fixture.detectChanges();
    expect(label().textContent).toContain('Search Catalogue');
  });

  async function enterSearch(value: string): Promise<void> {
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    input.value = value;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
  }

  it('labels the search with the caller prefix and emits the entered query separately from submission', async () => {
    const changed = vi.fn();
    const submitted = vi.fn();
    fixture.componentInstance.searchChange.subscribe(changed);
    fixture.componentInstance.submitted.subscribe(submitted);
    await enterSearch('  ГАЗ-24  ');
    expect(changed).toHaveBeenCalledExactlyOnceWith('  ГАЗ-24  ');
    expect(submitted).not.toHaveBeenCalled();
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    expect(submitted).toHaveBeenCalledOnce();

    fixture.componentRef.setInput('idPrefix', 'manufacturer');
    fixture.detectChanges();
    const input = fixture.nativeElement.querySelector('#manufacturer-query') as HTMLInputElement;
    expect(fixture.nativeElement.querySelector('label[for="manufacturer-query"]')).not.toBeNull();
    expect(input.maxLength).toBe(200);
  });

  it('shows a marque from an older link as context and changes sort without submitting the form', async () => {
    const sortChanged = vi.fn();
    const submitted = vi.fn();
    fixture.componentInstance.sortChange.subscribe(sortChanged);
    fixture.componentInstance.submitted.subscribe(submitted);
    fixture.componentRef.setInput('brandOptions', [
      { value: 'gaz', label: 'ГАЗ' },
      { value: 'uaz', label: 'УАЗ' },
    ]);
    fixture.componentRef.setInput('brandId', 'uaz');
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-searchable-picker')).toBeNull();
    expect(fixture.nativeElement.querySelector('.filter-status').textContent).toContain('УАЗ');

    const sort = fixture.nativeElement.querySelector('#catalogue-sort') as HTMLSelectElement;
    sort.value = 'article';
    sort.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(sortChanged).toHaveBeenCalledExactlyOnceWith('article');
    expect(submitted).not.toHaveBeenCalled();
  });

  it('keeps Clear filters in place and enables it only for active filters', () => {
    const cleared = vi.fn();
    const submitted = vi.fn();
    fixture.componentInstance.cleared.subscribe(cleared);
    fixture.componentInstance.submitted.subscribe(submitted);
    const clear = fixture.nativeElement.querySelector('.clear-filters') as HTMLButtonElement;
    expect(clear.disabled).toBe(true);
    clear.click();
    expect(cleared).not.toHaveBeenCalled();
    fixture.componentRef.setInput('activeFilters', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.clear-filters')).toBe(clear);
    expect(clear.disabled).toBe(false);
    clear.click();
    expect(cleared).toHaveBeenCalledOnce();
    expect(submitted).not.toHaveBeenCalled();
  });

  it('reports the native collapsed state without reopening on search updates', async () => {
    fixture.componentRef.setInput('expanded', true);
    fixture.detectChanges();
    await fixture.whenStable();
    const expandedChanged = vi.fn();
    fixture.componentInstance.expandedChange.subscribe(expandedChanged);
    const details = fixture.nativeElement.querySelector('details') as HTMLDetailsElement;
    expect(details.open).toBe(true);
    details.open = false;
    details.dispatchEvent(new Event('toggle'));
    fixture.detectChanges();
    expect(expandedChanged).toHaveBeenCalledExactlyOnceWith(false);
    fixture.componentRef.setInput('search', 'Moskvich');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(details.open).toBe(false);
    expect(details.querySelector('form')).not.toBeNull();
    expect(details.querySelector('.catalogue-illustration-note')).not.toBeNull();
    expect(expandedChanged).toHaveBeenCalledTimes(1);
  });

  it('shows illustration help on hover without disturbing the open filters', async () => {
    fixture.componentRef.setInput('expanded', true);
    fixture.detectChanges();
    await fixture.whenStable();
    const details = fixture.nativeElement.querySelector('details') as HTMLDetailsElement;
    const help = details.querySelector('.catalogue-info')!;
    const search = details.querySelector('input')!;
    search.focus();
    help.dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'mouse' }));
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(help.querySelector('[role="note"]')?.textContent).toContain('illustrations');
    });
    expect(document.activeElement).toBe(search);
    help.dispatchEvent(new PointerEvent('pointerleave', { pointerType: 'mouse' }));
    await vi.waitFor(() => {
      fixture.detectChanges();
      expect(help.querySelector('[role="note"]')).toBeNull();
    });
    expect(details.open).toBe(true);
  });

  it('keeps the custom chevron decorative and the native summary responsible for disclosure', async () => {
    const expandedChanged = vi.fn();
    fixture.componentInstance.expandedChange.subscribe(expandedChanged);
    const details = fixture.nativeElement.querySelector('details') as HTMLDetailsElement;
    const summary = details.querySelector('summary')!;
    expect(summary.textContent).toContain('Search and filters');
    expect(summary.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true');
    expect(summary.querySelector('button')).toBeNull();
    summary.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(details.open).toBe(true);
    await vi.waitFor(() => expect(expandedChanged).toHaveBeenCalledExactlyOnceWith(true));
    summary.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(details.open).toBe(false);
    await vi.waitFor(() => expect(expandedChanged).toHaveBeenLastCalledWith(false));
  });

  it('starts collapsed while preserving an active query and filter values', async () => {
    fixture.componentRef.setInput('search', 'Moskvich');
    fixture.componentRef.setInput('activeFilters', true);
    fixture.componentRef.setInput('sort', 'article');
    fixture.detectChanges();
    await fixture.whenStable();
    expect((fixture.nativeElement.querySelector('details') as HTMLDetailsElement).open).toBe(false);
    expect(
      (fixture.nativeElement.querySelector('input[type="search"]') as HTMLInputElement).value,
    ).toBe('Moskvich');
    expect((fixture.nativeElement.querySelector('select') as HTMLSelectElement).value).toBe(
      'article',
    );
    expect(
      (fixture.nativeElement.querySelector('.clear-filters') as HTMLButtonElement).disabled,
    ).toBe(false);
  });

  it('opens the details for an explicit focus request and reveals the search without an arbitrary delay', async () => {
    fixture.componentRef.setInput('expanded', false);
    fixture.detectChanges();
    await fixture.whenStable();
    const changed = vi.fn();
    fixture.componentInstance.expandedChange.subscribe(changed);
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    const focus = vi.spyOn(input, 'focus');
    const scroll = vi.fn();
    input.scrollIntoView = scroll;
    fixture.componentInstance.focusSearch();
    fixture.detectChanges();
    await fixture.whenStable();
    expect((fixture.nativeElement.querySelector('details') as HTMLDetailsElement).open).toBe(true);
    expect(changed).toHaveBeenCalledExactlyOnceWith(true);
    expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
    expect(document.activeElement).toBe(input);
    expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'center', behavior: 'auto' });
  });

  it('announces loading and offers an explicit retry if filter options fail', async () => {
    const retry = vi.fn();
    fixture.componentInstance.retryFilters.subscribe(retry);
    fixture.componentRef.setInput('filtersLoading', true);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('[role="status"]').textContent).toContain('Loading');
    fixture.componentRef.setInput('filtersLoading', false);
    fixture.componentRef.setInput('filtersError', 'Unable to load filter options.');
    fixture.detectChanges();
    await fixture.whenStable();
    const error = fixture.nativeElement.querySelector('[role="alert"]') as HTMLElement;
    expect(error.textContent).toContain('Unable to load filter options.');
    error.querySelector('button')!.click();
    expect(retry).toHaveBeenCalledOnce();
  });

  it('projects context filters only when requested and leaves model results outside collapsed details', () => {
    const hostFixture = TestBed.createComponent(ToolbarHost);
    hostFixture.detectChanges();
    expect(hostFixture.nativeElement.querySelector('#ownership')).toBeNull();
    hostFixture.componentInstance.showContext.set(true);
    hostFixture.detectChanges();
    const details = hostFixture.nativeElement.querySelector('details') as HTMLDetailsElement;
    expect(details.querySelector('#ownership')).not.toBeNull();
    details.open = false;
    details.dispatchEvent(new Event('toggle'));
    hostFixture.detectChanges();
    expect(details.contains(hostFixture.nativeElement.querySelector('#model-results'))).toBe(false);
    expect(hostFixture.nativeElement.querySelector('#model-results').textContent).toContain(
      'Models',
    );
    hostFixture.destroy();
  });
});
