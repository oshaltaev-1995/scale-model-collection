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

  it('selects УАЗ on Enter even when ЛуАЗ comes first in the unfiltered list', () => {
    fixture.componentRef.setInput('options', [
      { value: 'luaz', label: 'ЛуАЗ' },
      { value: 'kuaz', label: 'КуАЗ' },
      { value: 'uaz', label: 'УАЗ' },
    ]);
    const selected: string[] = [];
    fixture.componentInstance.valueChange.subscribe((value) => selected.push(value));
    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    input.dispatchEvent(new FocusEvent('focus'));
    for (const text of ['У', 'УА', 'УАЗ']) {
      input.value = text;
      input.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    }
    const options = fixture.nativeElement.querySelectorAll('[role="option"]');
    expect(options).toHaveLength(1);
    expect(options[0].textContent.trim()).toBe('УАЗ');
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
    expect(selected).toEqual(['uaz']);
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
    const mark = fixture.nativeElement.querySelector('.required-trigger .required-mark');
    expect(mark.textContent.trim()).toBe('*');
    expect(mark.getAttribute('aria-hidden')).toBe('true');
    expect(fixture.nativeElement.textContent).not.toContain('Required');
    expect(input.getAttribute('aria-required')).toBe('true');
    expect(input.required).toBe(false);

    fixture.componentRef.setInput('requiredHint', 'Select a series from the list.');
    fixture.detectChanges();
    input.focus();
    fixture.detectChanges();
    const trigger = mark.closest('button');
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    expect(input.getAttribute('aria-expanded')).toBe('false');
    expect(fixture.nativeElement.querySelector('[role=note]').textContent).toContain(
      'Select a series from the list.',
    );
    expect(input.value).toBe('');
    expect(fixture.nativeElement.querySelectorAll('.info-trigger')).toHaveLength(1);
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

  it('avoids a duplicate visible selection while retaining its accessible description', () => {
    fixture.componentRef.setInput('value', 'saratov');
    fixture.detectChanges();

    const input = fixture.nativeElement.querySelector('input') as HTMLInputElement;
    const summary = fixture.nativeElement.querySelector('.picker-selection') as HTMLElement;
    expect(summary.classList.contains('sr-only')).toBe(true);
    expect(input.getAttribute('aria-describedby')).toBe(summary.id);
    expect(summary.textContent).toContain('Saratov historical line');

    fixture.componentRef.setInput('showSelectedSummary', true);
    fixture.detectChanges();
    expect(summary.classList.contains('sr-only')).toBe(false);
    expect(input.placeholder).toBe('Saratov historical line');
    expect(input.getAttribute('aria-describedby')).toBe(summary.id);
  });
});
