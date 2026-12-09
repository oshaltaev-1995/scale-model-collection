import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CataloguePagination } from './catalogue-pagination';

describe('CataloguePagination', () => {
  let fixture: ComponentFixture<CataloguePagination>;

  beforeEach(() => {
    TestBed.configureTestingModule({ imports: [CataloguePagination] });
    fixture = TestBed.createComponent(CataloguePagination);
    fixture.componentRef.setInput('page', 1);
    fixture.componentRef.setInput('pageCount', 24);
    fixture.detectChanges();
  });

  it('keeps endpoints and nearby pages available without rendering every page', () => {
    fixture.componentRef.setInput('page', 12);
    fixture.detectChanges();
    const buttons = [
      ...fixture.nativeElement.querySelectorAll('button:not(.step)'),
    ] as HTMLButtonElement[];
    expect(buttons.map((button) => button.textContent?.trim())).toEqual([
      '1',
      '11',
      '12',
      '13',
      '24',
    ]);
    expect(fixture.nativeElement.querySelectorAll('.ellipsis')).toHaveLength(2);
    expect(fixture.nativeElement.querySelector('[aria-current="page"]')?.textContent?.trim()).toBe(
      '12',
    );
  });

  it('disables the boundary and emits the chosen destination', () => {
    const destinations: number[] = [];
    fixture.componentInstance.pageChange.subscribe((page) => destinations.push(page));
    expect(fixture.nativeElement.querySelector('button[aria-label="Previous"]').disabled).toBe(
      true,
    );
    fixture.nativeElement.querySelector('button[aria-label="Next"]').click();
    expect(destinations).toEqual([2]);
    fixture.componentRef.setInput('page', 24);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('button[aria-label="Next"]').disabled).toBe(true);
  });
});
