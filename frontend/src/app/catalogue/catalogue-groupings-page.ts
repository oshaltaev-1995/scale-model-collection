import {
  Component,
  ElementRef,
  Injector,
  afterNextRender,
  DestroyRef,
  HostListener,
  inject,
  LOCALE_ID,
  OnInit,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom, Observable } from 'rxjs';
import {
  AuthoringItemPage,
  AuthoringRecord,
  authoringDisplayName,
  CatalogueAuthoringService,
  CatalogueGroupingDetails,
  GroupingAction,
  CatalogueGroupingMember,
  CataloguePresentationGroup,
} from '../core/catalogue-authoring.service';
import { SARATOV_HISTORICAL_LINEAGE_GROUP } from '../core/catalogue.service';
import { RequestAttempt } from '../core/request-attempt';
import { CatalogueEditorFeedback } from './catalogue-editor-feedback';
import { GroupingActions } from './grouping-actions';
import { groupingLabel } from './grouping-label';
import { localizedCountNoun } from '../core/localized-count';
import {
  EditorLeaveState,
  EditorUnsavedChangesDialog,
  safeCatalogueEditorReturn,
} from '../ui/editor-unsaved-changes';
import { InfoDisclosure } from '../ui/info-disclosure';
import { CataloguePagination } from './catalogue-pagination';

type Group = CataloguePresentationGroup;
type Member = CatalogueGroupingMember;
@Component({
  selector: 'app-catalogue-groupings-page',
  imports: [
    FormsModule,
    GroupingActions,
    CatalogueEditorFeedback,
    RouterLink,
    InfoDisclosure,
    CataloguePagination,
    EditorUnsavedChangesDialog,
  ],
  templateUrl: './catalogue-groupings-page.html',
  styleUrl: './catalogue-groupings-page.scss',
})
export class CatalogueGroupingsPage implements OnInit {
  private readonly api = inject(CatalogueAuthoringService);
  private readonly params = inject(ActivatedRoute).snapshot.queryParamMap;
  private readonly requestedGroup = this.params.get('edit');
  protected readonly returnUrl = this.params.has('return')
    ? inject(Router).parseUrl(safeCatalogueEditorReturn(this.params.get('return')))
    : null;
  private readonly locale = inject(LOCALE_ID);
  protected readonly ru = this.locale.startsWith('ru');
  protected readonly leaveState = new EditorLeaveState();
  protected readonly groups = signal<Group[]>([]);
  protected readonly current = signal<Group | null>(null);
  protected readonly members = signal<Member[]>([]);
  protected readonly loaded = signal(false);
  protected readonly busy = signal(false);
  private readonly root: ElementRef<HTMLElement> = inject(ElementRef);
  private readonly injector = inject(Injector);
  protected readonly stateNotice = signal('');
  protected readonly problem = signal('');
  protected readonly saved = signal(false);
  protected readonly notice = signal('');
  protected readonly results = signal<AuthoringItemPage | null>(null);
  protected readonly searching = signal(false);
  protected readonly searchError = signal('');
  protected readonly pageCount = Math.ceil;
  protected readonly historical = SARATOV_HISTORICAL_LINEAGE_GROUP;
  protected readonly pageSize = 20;
  protected readonly page = signal(1);
  protected readonly moving = signal('');
  protected target = 1;
  protected readonly memberNoun = localizedCountNoun;
  protected query = '';
  protected title = '';
  protected otherTitle = '';
  protected description = '';
  protected otherDescription = '';
  protected translations = false;
  private readonly creation = new RequestAttempt();
  private searchVersion = 0;
  private baseline = '';
  private readonly destroy = inject(DestroyRef);
  private undo?: Member;
  constructor() {
    this.destroy.onDestroy(() => this.leaveState.destroy());
  }
  ngOnInit() {
    void this.load();
  }
  private snapshot() {
    return JSON.stringify([this.title, this.description, this.otherTitle, this.otherDescription]);
  }
  protected dirty() {
    return !!this.baseline && this.snapshot() !== this.baseline;
  }
  canDeactivate() {
    return this.busy() ? false : this.leaveState.request(this.dirty());
  }
  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent) {
    if (this.dirty() || this.busy()) event.preventDefault();
  }
  protected name(group: Group) {
    return groupingLabel(group.key, this.ru ? group.display_name_ru : group.display_name_en);
  }
  protected modelName(record: AuthoringRecord) {
    return authoringDisplayName(record, this.locale);
  }
  protected hasPublishedModel() {
    return this.members().some((m) => m.editorial_state === 'published');
  }
  protected hasMember(id: string) {
    return this.members().some((m) => m.id === id);
  }
  protected async load() {
    if (this.busy() || !(await this.leaveState.request(this.dirty()))) return;
    this.busy.set(true);
    this.problem.set('');
    try {
      const groups = await firstValueFrom(this.api.presentationGroups(undefined, true));
      this.groups.set(groups);
      // A section link must never open the first unrelated grouping for editing.
      const key = this.current()?.key ?? this.requestedGroup;
      const selected = key ? groups.find((group) => group.key === key) : groups[0];
      if (key && !selected) {
        this.loaded.set(false);
        this.problem.set(
          $localize`:@@catalogueErrorNotFound:This Catalogue record is unavailable.`,
        );
        return;
      }
      await this.show(selected ?? null);
    } catch (e) {
      this.fail(e);
    } finally {
      this.busy.set(false);
    }
  }
  protected async choose(group: Group | null) {
    if (this.busy() || !(await this.leaveState.request(this.dirty()))) return;
    this.busy.set(true);
    this.problem.set('');
    try {
      await this.show(group);
    } catch (e) {
      this.fail(e);
    } finally {
      this.busy.set(false);
    }
  }
  private async show(group: Group | null) {
    this.moving.set('');
    this.searchChanged('');
    this.members.set([]);
    this.page.set(1);
    this.notice.set('');
    this.undo = undefined;
    this.current.set(group);
    this.stateNotice.set('');
    this.loaded.set(false);
    if (group) await this.refresh(group);
    this.populate(this.current());
    this.loaded.set(true);
  }
  private populate(group: Group | null) {
    this.saved.set(false);
    this.creation.clear();
    this.title = group ? (this.ru ? group.display_name_ru : group.display_name_en) : '';
    this.otherTitle = group ? (this.ru ? group.display_name_en : group.display_name_ru) : '';
    if (this.otherTitle === this.title) this.otherTitle = '';
    this.description = (this.ru ? group?.description_ru : group?.description_en) ?? '';
    this.otherDescription = (this.ru ? group?.description_en : group?.description_ru) ?? '';
    this.translations = false;
    this.baseline = this.snapshot();
  }
  private update(group: Group) {
    this.current.set(group);
    this.groups.update((rows) =>
      rows.some((g) => g.key === group.key)
        ? rows.map((g) => (g.key === group.key ? group : g))
        : [...rows, group],
    );
  }
  private async refresh(group: Group) {
    const first = await firstValueFrom(this.api.groupingMembers(group.key, 1));
    const all = [...first.items];
    for (let i = 2; i <= Math.ceil(first.total / first.page_size); i++) {
      const next = await firstValueFrom(this.api.groupingMembers(group.key, i));
      if (next.group.lock_version !== first.group.lock_version)
        throw new HttpErrorResponse({ status: 409 });
      all.push(...next.items);
    }
    this.update(first.group);
    this.members.set(all);
  }
  protected archived() {
    return this.current()?.editorial_state === 'archived';
  }

  protected async changeState(action: GroupingAction) {
    const group = this.current();
    if (!group || this.busy() || this.dirty()) return;
    this.busy.set(true);
    this.problem.set('');
    this.stateNotice.set('');
    try {
      await firstValueFrom(this.api.changeGroupingState(group, action));
      const rows = await firstValueFrom(this.api.presentationGroups(undefined, true));
      this.groups.set(rows);
      await this.show(
        rows.find((row) => row.key === group.key) ??
          rows.find((row) => row.editorial_state !== 'archived') ??
          rows[0] ??
          null,
      );
      this.stateNotice.set(
        action === 'archive'
          ? $localize`:@@setArchived:Grouping archived. All models remain in the catalogue.`
          : action === 'restore'
            ? $localize`:@@setRestored:Grouping restored.`
            : $localize`:@@setDeleted:Grouping deleted. All models remain in the catalogue.`,
      );
      afterNextRender(
        () => {
          const notice = this.root.nativeElement.querySelector<HTMLElement>('.state-notice');
          notice?.focus({ preventScroll: true });
          notice?.scrollIntoView?.({ block: 'center' });
        },
        { injector: this.injector },
      );
    } catch (e) {
      this.fail(e);
    } finally {
      this.busy.set(false);
    }
  }

  protected async save() {
    if (this.archived() || this.busy() || !this.title.trim() || !this.dirty()) return;
    const title = this.title.trim(),
      other = this.otherTitle.trim() || title;
    const desc = this.description.trim() || null,
      alt = this.otherDescription.trim() || null;
    const details: CatalogueGroupingDetails = {
      display_name_ru: this.ru ? title : other,
      display_name_en: this.ru ? other : title,
      description_ru: this.ru ? desc : alt,
      description_en: this.ru ? alt : desc,
    };
    this.busy.set(true);
    this.problem.set('');
    this.stateNotice.set('');
    this.saved.set(false);
    this.notice.set('');
    this.undo = undefined;
    try {
      const group = this.current();
      const command = group
        ? details
        : {
            ...details,
            client_request_id: this.creation.idFor('grouping', JSON.stringify(details)),
          };
      const saved = await firstValueFrom(this.api.saveGrouping(command, group));
      this.update(saved);
      this.populate(saved);
      this.saved.set(true);
    } catch (e) {
      this.fail(e);
    } finally {
      this.busy.set(false);
    }
  }
  protected searchChanged(value: string) {
    this.query = value;
    this.searchVersion++;
    this.searching.set(false);
    this.results.set(null);
    this.searchError.set('');
  }
  protected async search(page = 1) {
    const q = this.query.trim();
    if (!q || this.busy()) return;
    const version = ++this.searchVersion;
    this.searching.set(true);
    this.searchError.set('');
    try {
      const results = await firstValueFrom(this.api.listItemsPage({ q, page, pageSize: 6 }));
      if (version === this.searchVersion) this.results.set(results);
    } catch (e) {
      if (version === this.searchVersion) this.searchError.set(this.api.errorMessage(e));
    } finally {
      if (version === this.searchVersion) this.searching.set(false);
    }
  }
  protected place(id: string, position?: number) {
    const group = this.current();
    if (
      !group ||
      (position !== undefined &&
        (!Number.isInteger(position) || position < 1 || position > group.item_count + 1))
    )
      return;
    void this.change(this.api.updatePresentationMembership(group, id, position), position);
  }
  protected remove(member: Member) {
    const group = this.current();
    if (group)
      void this.change(this.api.removePresentationMembership(group, member.id), undefined, member);
  }
  protected canUndo() {
    return !!this.undo;
  }
  protected restore() {
    if (this.undo) this.place(this.undo.id, this.undo.position);
  }
  private async change(request: Observable<Group>, position?: number, removed?: Member) {
    if (this.archived() || this.busy() || this.dirty()) return;
    this.busy.set(true);
    this.problem.set('');
    this.saved.set(false);
    this.notice.set('');
    this.undo = undefined;
    this.moving.set('');
    try {
      const group = await firstValueFrom(request);
      await this.refresh(group);
      const max = Math.max(1, Math.ceil(this.members().length / this.pageSize));
      this.page.set(
        position ? Math.ceil(position / this.pageSize) : removed ? Math.min(max, this.page()) : max,
      );
      this.undo = removed;
      this.notice.set(
        removed
          ? $localize`:@@setsRemoved:Model removed from this grouping.`
          : position
            ? $localize`:@@setsOrdered:Order saved.`
            : $localize`:@@setsAdded:Model added to this grouping.`,
      );
    } catch (e) {
      this.fail(e);
    } finally {
      this.busy.set(false);
    }
  }
  private fail(e: unknown) {
    this.saved.set(false);
    this.notice.set('');
    this.problem.set(
      (e as { status?: number })?.status === 409
        ? $localize`:@@catalogueAuthoringConflict:This record changed in another session. Reload it before saving again.`
        : this.api.errorMessage(e),
    );
  }
}
