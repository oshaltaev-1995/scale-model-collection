import { Component, DestroyRef, inject, Input, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';

@Component({
  selector: 'app-account-password-field',
  imports: [ReactiveFormsModule],
  template: `
    <label [for]="inputId">{{ label }}</label>
    <div class="password-control">
      <input
        [id]="inputId"
        [type]="visible() ? 'text' : 'password'"
        [formControl]="control"
        [autocomplete]="autocomplete"
        [attr.name]="inputId"
        [attr.maxlength]="maxLength"
        [attr.aria-describedby]="describedBy"
        [attr.aria-invalid]="invalid ? 'true' : null"
        [readOnly]="readonly"
      />
      <button
        type="button"
        [attr.aria-label]="visible() ? hideLabel : showLabel"
        [attr.aria-pressed]="visible()"
        (click)="visible.set(!visible())"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z" />
          <circle cx="12" cy="12" r="3" />
          @if (visible()) {
            <path d="m3 3 18 18" />
          }
        </svg>
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      min-width: 0;
      gap: 8px;
    }
    label {
      font-size: 16px;
      line-height: 1.4;
    }
    .password-control {
      position: relative;
      min-width: 0;
    }
    input {
      width: 100%;
      min-width: 0;
      min-height: 48px;
      border: 1px solid #b5bec8;
      border-radius: 8px;
      padding: 10px 52px 10px 16px;
      background: #fff;
      color: #192431;
      font: inherit;
      font-size: 18px;
    }
    button {
      position: absolute;
      inset: 2px 2px 2px auto;
      display: grid;
      place-items: center;
      width: 44px;
      min-height: 44px;
      border: 0;
      border-radius: 6px;
      padding: 10px;
      background: transparent;
      color: #243447;
      cursor: pointer;
    }
    svg {
      width: 24px;
      height: 24px;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.6;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    button:focus-visible {
      outline: 3px solid #a8393c;
      outline-offset: 2px;
    }
    input:focus-visible {
      border-color: #a8393c;
      outline: 1px solid #a8393c;
      outline-offset: 1px;
      box-shadow: none;
    }
  `,
})
export class AccountPasswordField implements OnInit {
  @Input({ required: true }) control!: FormControl<string>;
  @Input({ required: true }) inputId = '';
  @Input({ required: true }) label = '';
  @Input() autocomplete: 'current-password' | 'new-password' = 'current-password';
  @Input() readonly = false;
  @Input() maxLength: number | null = null;
  @Input() describedBy: string | null = null;
  @Input() invalid = false;
  protected readonly visible = signal(false);
  protected readonly showLabel = $localize`:@@accountShowPassword:Show password`;
  protected readonly hideLabel = $localize`:@@accountHidePassword:Hide password`;
  private readonly destroyRef = inject(DestroyRef);
  ngOnInit(): void {
    this.control.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((value) => {
      if (!value) this.visible.set(false);
    });
  }
}
