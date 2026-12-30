import { ActionHintsDirective } from '../ui/action-hints.directive';
import { NativeConnection } from '../core/native-connection';
import { NavigationScrollService } from '../core/navigation-scroll.service';
import { Component, DestroyRef, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { LocaleService } from '../core/locale.service';

import { DesktopWorkspace } from './workspace';

@Component({
  hostDirectives: [ActionHintsDirective],
  selector: 'app-root',
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  styleUrls: ['../ui/public-shell.scss', './desktop-app.scss'],
  templateUrl: './desktop-app.html',
})
export class DesktopApp {
  protected readonly locale = inject(LocaleService);
  protected readonly connection = inject(NativeConnection);
  protected readonly workspace = inject(DesktopWorkspace);
  constructor() {
    const scroll = inject(NavigationScrollService);
    scroll.start();
    inject(DestroyRef).onDestroy(() => scroll.stop());
    void this.connection.start();
  }
}
