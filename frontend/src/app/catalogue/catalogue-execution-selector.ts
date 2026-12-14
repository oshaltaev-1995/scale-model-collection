import { Component, computed, ElementRef, input, output, ViewChild } from '@angular/core';

import { CatalogueExecution } from '../core/catalogue.service';

/** A public browsing choice; personal catalogue links keep their base Item identity. */
@Component({
  selector: 'app-catalogue-execution-selector',
  templateUrl: './catalogue-execution-selector.html',
  styleUrl: './catalogue-execution-selector.scss',
})
export class CatalogueExecutionSelector {
  @ViewChild('executionSelect') private executionSelect?: ElementRef<HTMLSelectElement>;
  readonly executions = input.required<CatalogueExecution[]>();
  readonly selectedExecutionId = input('');
  readonly selectedColourId = input('');
  readonly loading = input(false);
  readonly failed = input(false);
  readonly executionChanged = output<string>();
  readonly colourChanged = output<string>();
  readonly cleared = output<void>();
  readonly retried = output<void>();

  protected readonly selectedExecution = computed(
    () => this.executions().find((row) => row.id === this.selectedExecutionId()) ?? null,
  );
  protected readonly selectedColour = computed(
    () =>
      this.selectedExecution()?.colours.find((row) => row.id === this.selectedColourId()) ?? null,
  );
  protected readonly selectedDetails = computed(() => {
    const execution = this.selectedExecution();
    return [execution?.modification, execution?.equipment].filter(Boolean).join(' · ');
  });

  protected executionName(execution: CatalogueExecution): string {
    return (
      execution.name || execution.designation || $localize`:@@catalogueExecutionLabel:Execution`
    );
  }

  protected selectExecution(event: Event): void {
    this.executionChanged.emit((event.target as HTMLSelectElement).value);
  }

  protected clearSelection(): void {
    this.cleared.emit();
    this.executionSelect?.nativeElement.focus();
  }
}
