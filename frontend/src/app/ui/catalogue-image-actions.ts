import { Component, input, output } from '@angular/core';

/** Image-surface zoom and sibling corner actions; personal-photo actions stay gated elsewhere. */
@Component({
  selector: 'app-catalogue-image-actions',
  templateUrl: './catalogue-image-actions.html',
  styleUrl: './catalogue-image-actions.scss',
})
export class CatalogueImageActions {
  readonly expanded = input(false);
  readonly zoomed = output<Event>();
}
