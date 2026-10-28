import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SearchablePicker } from './searchable-picker';

describe('SearchablePicker', () => {
  let fixture: ComponentFixture<SearchablePicker>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [SearchablePicker] }).compileComponents();
    fixture = TestBed.createComponent(SearchablePicker);
    fixture.componentRef.setInput('label', 'Series');
    fixture.componentRef.setInput('options', [
      { value: 'saratov', label: 'Saratov historical line' },
      { value: 'ans', label: 'Автомобиль на службе' },
    ]);
    fixture.detectChanges();
  });

  it('filters without losing an accessible combobox/listbox relationship', () => {
    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    input.dispatchEvent(new FocusEvent('focus'));
    input.value = 'автомобиль';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(input.getAttribute('role')).toBe('combobox');
    expect(input.getAttribute('aria-controls')).toBe(
      fixture.nativeElement.querySelector('[role="listbox"]').id,
    );
    expect(fixture.nativeElement.querySelectorAll('[role="option"]')).toHaveLength(1);
    expect(fixture.nativeElement.textContent).toContain('Автомобиль на службе');
  });

  it('selects the active option from the keyboard', () => {
    const selected: string[] = [];
    fixture.componentInstance.valueChange.subscribe((value) => selected.push(value));
    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    input.dispatchEvent(new FocusEvent('focus'));
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown' }));
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
    fixture.detectChanges();
    expect(selected).toEqual(['ans']);
  });

  it('uses complete Russian plural rules in the option count announcement', () => {
    document.documentElement.lang = 'ru';
    fixture.componentRef.setInput('options', [
      { value: 'deagostini', label: 'DeAgostini' },
      { value: 'nap', label: 'Наш автопром' },
      { value: 'saratov', label: 'Саратовская линия' },
    ]);
    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    input.dispatchEvent(new FocusEvent('focus'));
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[role="status"]').textContent).toContain(
      '3 варианта',
    );
    document.documentElement.lang = 'en';
  });

  it('exposes a visible and programmatic required state without invalidating the search query', () => {
    fixture.componentRef.setInput('required', true);
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    expect(fixture.nativeElement.textContent).toContain('Required');
    expect(input.getAttribute('aria-required')).toBe('true');
    expect(input.required).toBe(false);
  });

  it('does not allow a disabled selection to be cleared', () => {
    const changes: string[] = [];
    fixture.componentInstance.valueChange.subscribe((value) => changes.push(value));
    fixture.componentRef.setInput('value', 'saratov');
    fixture.componentRef.setInput('disabled', true);
    fixture.detectChanges();

    const clear = fixture.nativeElement.querySelector('.picker-clear') as HTMLButtonElement;
    expect(clear.disabled).toBe(true);
    clear.click();
    expect(changes).toEqual([]);
  });

  it('emits remote queries and bounded load-more requests without filtering server results', () => {
    const queries: string[] = [];
    let more = 0;
    fixture.componentInstance.queryChange.subscribe((value) => queries.push(value));
    fixture.componentInstance.loadMore.subscribe(() => more++);
    fixture.componentRef.setInput('remote', true);
    fixture.componentRef.setInput('hasMore', true);
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    input.dispatchEvent(new FocusEvent('focus'));
    input.value = 'server search';
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(queries).toEqual(['', 'server search']);
    expect(fixture.nativeElement.querySelectorAll('[role="option"]')).toHaveLength(2);
    (fixture.nativeElement.querySelector('.picker-more') as HTMLButtonElement).click();
    expect(more).toBe(1);
  });

  it('retains the default selected summary and allows a narrow accessible compact mode', () => {
    fixture.componentRef.setInput('value', 'saratov');
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    const summary = fixture.nativeElement.querySelector('.picker-selection') as HTMLElement;
    expect(summary.classList.contains('sr-only')).toBe(false);
    expect(input.getAttribute('aria-describedby')).toBe(summary.id);
    expect(summary.textContent).toContain('Saratov historical line');

    fixture.componentRef.setInput('showSelectedSummary', false);
    fixture.detectChanges();
    expect(summary.classList.contains('sr-only')).toBe(true);
    expect(input.placeholder).toBe('Saratov historical line');
    expect(input.getAttribute('aria-describedby')).toBe(summary.id);
  });
});
