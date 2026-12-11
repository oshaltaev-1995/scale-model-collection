import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FormControl } from '@angular/forms';

import { AccountPasswordField } from './password-field';

describe('AccountPasswordField', () => {
  let fixture: ComponentFixture<AccountPasswordField>;
  let control: FormControl<string>;
  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [AccountPasswordField] }).compileComponents();
    fixture = TestBed.createComponent(AccountPasswordField);
    control = new FormControl('', { nonNullable: true });
    fixture.componentRef.setInput('control', control);
    fixture.componentRef.setInput('inputId', 'private-password');
    fixture.componentRef.setInput('label', 'Current password');
    fixture.detectChanges();
  });
  it('associates the label with a unique input and exposes an accessible visibility toggle', () => {
    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector('input')!;
    const button = root.querySelector('button')!;
    expect(root.querySelector('label')?.htmlFor).toBe('private-password');
    expect(root.querySelectorAll('#private-password')).toHaveLength(1);
    expect(input.type).toBe('password');
    expect(button.getAttribute('aria-label')).toBe('Show password');
    button.click();
    fixture.detectChanges();
    expect(input.type).toBe('text');
    expect(button.getAttribute('aria-pressed')).toBe('true');
    expect(button.getAttribute('aria-label')).toBe('Hide password');
  });
  it('restores masked presentation when a successful form reset clears the secret', () => {
    control.setValue('synthetic-password');
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('input')?.type).toBe('text');
    control.reset();
    fixture.detectChanges();
    expect(root.querySelector('input')?.value).toBe('');
    expect(root.querySelector('input')?.type).toBe('password');
  });
});
