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
});
