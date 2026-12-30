import { DestroyRef, Injectable, inject } from '@angular/core';
import { catalogueMakerLabel } from './catalogue.service';
import type {
  CatalogueExecution,
  CatalogueExecutionColour,
  CatalogueGeneration,
  CatalogueItemReference,
} from './catalogue.service';
import type { AppLocale } from './locale.service';

export const REPORT_ADDRESS = 'support@omaverstas.com';

interface ReportSelection {
  item: CatalogueItemReference | null;
  generation?: CatalogueGeneration;
  execution?: Pick<CatalogueExecution, 'id' | 'name' | 'designation'> | null;
  colour?: Pick<CatalogueExecutionColour, 'id' | 'name'> | null;
}

// Read the live, validated selection only when the visitor opens the dialog.
@Injectable({ providedIn: 'root' })
export class CatalogueReportContext {
  private source?: () => ReportSelection;

  register(source: () => ReportSelection): void {
    this.source = source;
    inject(DestroyRef).onDestroy(() => {
      if (this.source === source) this.source = undefined;
    });
  }

  draft(route: string, locale: AppLocale) {
    const path = route.split(/[?#]/u, 1)[0];
    const site = 'https://omaverstas.com/' + locale;
    const selection = this.source?.();
    const item = selection?.item;
    let model = '';
    let variant = '';
    let link = '';
    // Never copy the browser URL verbatim. It may contain a private return path,
    // a search term, a session-specific parameter or a recovery token.
    if (
      item &&
      selection &&
      (path === '/catalogue/items/' + item.id || path === '/catalogue/items/' + item.id + '/guide')
    ) {
      const { generation, execution, colour } = selection;
      const url = new URL(site + path);
      if (generation) url.searchParams.set('generation', generation.key);
      if (execution) url.searchParams.set('execution', execution.id);
      if (execution && colour) url.searchParams.set('colour', colour.id);
      model = [item.name, catalogueMakerLabel(item)]
        .filter(Boolean)
        .join(', ')
        .replace(/\s+/gu, ' ')
        .trim();
      const stage = [generation?.label, generation?.period].filter(Boolean).join(' ');
      variant = [stage, execution?.name || execution?.designation, colour?.name]
        .filter(Boolean)
        .join(' · ');
      link = url.href;
    } else if (
      [
        '/',
        '/catalogue',
        '/catalogue/search',
        '/contacts',
        '/support-project',
        '/terms',
        '/privacy-policy',
        '/community-guidelines',
        '/apps',
      ].includes(path) ||
      /^\/catalogue\/(?:sections|manufacturers|series)\/[\w-]+$/u.test(path)
    ) {
      link = site + path;
    }
    const subject = [$localize`:@@reportSubject:Catalogue error`, model]
      .filter(Boolean)
      .join(' — ');
    const body = [model, variant, link].filter(Boolean).join('\r\n');
    const href =
      'mailto:' +
      REPORT_ADDRESS +
      '?subject=' +
      encodeURIComponent(subject) +
      (body ? '&body=' + encodeURIComponent(body + '\r\n\r\n') : '');
    return { model, variant, href };
  }
}
