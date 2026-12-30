import { ActionHintsDirective } from '../ui/action-hints.directive';
import { Component, DestroyRef, HostListener, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { NativeConnection } from '../core/native-connection';
import { NavigationScrollService } from '../core/navigation-scroll.service';
import { ThemeService } from '../core/theme.service';
import { DesktopWorkspace } from '../desktop/workspace';

@Component({
  hostDirectives: [ActionHintsDirective],
  selector: 'app-root',
  // The shared native reset leaves safe-area insets to the three mobile regions.
  host: { class: 'native-runtime' },
  imports: [RouterLink, RouterLinkActive, RouterOutlet],
  templateUrl: './mobile-app.html',
})
export class MobileApp {
  protected readonly connection = inject(NativeConnection);
  protected readonly workspace = inject(DesktopWorkspace);
  protected readonly theme = inject(ThemeService);
  constructor() {
    const scroll = inject(NavigationScrollService);
    scroll.start();
    const viewport = window.visualViewport;
    const onResize = () =>
      document.documentElement.classList.toggle(
        'phone-keyboard',
        !!viewport && viewport.scale === 1 && innerHeight - viewport.height > 100,
      );
    viewport?.addEventListener('resize', onResize);
    inject(DestroyRef).onDestroy(() => {
      scroll.stop();
      viewport?.removeEventListener('resize', onResize);
    });
    void this.connection.start();
  }

  @HostListener('window:pageshow')
  closeOnRestore() {
    document.querySelector<HTMLDialogElement>('dialog.phone-menu[open]')?.close();
  }
}
