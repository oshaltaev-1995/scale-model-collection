import { ValidatorFn } from '@angular/forms';

// New passwords follow the API's NFC code-point count. An existing password
// is sent exactly as entered and has no minimum beyond being nonempty.
export function passwordLength(signIn: boolean): ValidatorFn {
  return ({ value }: { value: string }) => {
    const length = Array.from(signIn ? value : value.normalize('NFC')).length;
    if (length > 128) return { tooLong: true };
    return !signIn && length > 0 && length < 15 ? { remaining: 15 - length } : null;
  };
}
