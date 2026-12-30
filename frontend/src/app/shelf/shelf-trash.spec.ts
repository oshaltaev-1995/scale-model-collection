import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';
import { ShelfTrash } from './shelf-trash';

describe('Trash confirmation', () => {
  it('cancels without deleting and submits only the selected copy once', () => {
    const fixture = TestBed.createComponent(ShelfTrash);
    const rows = ['one', 'two'].map((id) => ({
      id,
      name: 'GAZ-24',
      recovery: {
        deleted_at: '2026-12-01T10:00:00Z',
        purge_after: '2026-12-31T10:00:00Z',
        deletion_generation_id: id,
      },
    }));
    fixture.componentRef.setInput('rows', rows);
    fixture.componentRef.setInput('busy', '');
    const onPurge = vi.fn();
    fixture.componentInstance.purge.subscribe(onPurge);
    fixture.detectChanges();
    const host = fixture.nativeElement as HTMLElement;
    const dialog = host.querySelector('dialog')!;
    dialog.showModal = () => {
      dialog.open = true;
    };
    dialog.close = () => {
      dialog.open = false;
      dialog.dispatchEvent(new Event('close'));
    };
    const remove = host.querySelectorAll<HTMLButtonElement>('li .accent');
    remove[0].click();
    fixture.detectChanges();
    expect(dialog.open).toBe(true);
    dialog.querySelector<HTMLButtonElement>('.outline')!.click();
    fixture.detectChanges();
    expect(onPurge).not.toHaveBeenCalled();
    remove[1].click();
    fixture.detectChanges();
    const confirm = dialog.querySelector<HTMLButtonElement>('.accent')!;
    confirm.click();
    confirm.click();
    expect(onPurge).toHaveBeenCalledExactlyOnceWith(rows[1]);
    expect(dialog.open).toBe(false);
    fixture.componentRef.setInput('busy', 'two');
    fixture.detectChanges();
    expect(
      [...host.querySelectorAll<HTMLButtonElement>('li button')].every((el) => el.disabled),
    ).toBe(true);
  });
});
