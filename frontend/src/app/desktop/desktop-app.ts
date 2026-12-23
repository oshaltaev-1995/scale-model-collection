import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { LocaleService } from '../core/locale.service';

import { DesktopWorkspace } from './workspace';

@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  styleUrls: ['../ui/public-shell.scss', './desktop-app.scss'],
  templateUrl: './desktop-app.html',
})
export class DesktopApp {
  protected readonly locale = inject(LocaleService);
  protected readonly workspace = inject(DesktopWorkspace);
  constructor() {
    void this.workspace.start();
  }
}
