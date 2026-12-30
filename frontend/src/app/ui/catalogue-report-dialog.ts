import {
  AfterViewInit,
  Component,
  ElementRef,
  inject,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { Router } from '@angular/router';
import { CatalogueReportContext, REPORT_ADDRESS } from '../core/catalogue-report';
import { LocaleService } from '../core/locale.service';

@Component({
  selector: 'app-catalogue-report-dialog',
  templateUrl: './catalogue-report-dialog.html',
  styleUrl: './catalogue-report-dialog.scss',
})
export class CatalogueReportDialog implements AfterViewInit {
  readonly dismiss = output<void>();
  private readonly panel = viewChild.required<ElementRef<HTMLDialogElement>>('panel');
  protected readonly address = REPORT_ADDRESS;
  protected readonly draft = inject(CatalogueReportContext).draft(
    inject(Router).url,
    inject(LocaleService).current,
  );
  protected readonly copyStatus = signal<'copied' | 'manual' | null>(null);

  ngAfterViewInit(): void {
    this.panel().nativeElement.showModal();
  }

  protected async copyAddress(address: HTMLElement): Promise<void> {
    try {
      await navigator.clipboard.writeText(this.address);
      this.copyStatus.set('copied');
    } catch {
      if (!address.isConnected) return;
      const selection = window.getSelection();
      selection?.selectAllChildren(address);
      this.copyStatus.set('manual');
    }
  }
}
