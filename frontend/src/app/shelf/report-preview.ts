import { Component, input } from '@angular/core';
import type { ReportView } from './report-view';

@Component({
  selector: 'app-report-preview',
  templateUrl: './report-preview.html',
  styleUrl: './report-preview.scss',
})
export class ReportPreview {
  readonly view = input.required<ReportView>();
}
