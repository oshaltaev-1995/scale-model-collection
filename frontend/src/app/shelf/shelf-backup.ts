import { Zip, ZipPassThrough } from 'fflate';
import { firstValueFrom, fromEvent, takeUntil, timer } from 'rxjs';
import { CollectionService, LedgerEntry } from '../core/collection.service';
import { TransferService } from '../core/transfer.service';
import { renderShelfPdf } from './shelf-print';
import { sections, sectionTitles } from './shelf-sections';

// Preserve the server's complete, verifiable portable archive byte-for-byte.
// No unzipping, re-encoding photos or turning user-supplied names into paths.
export async function makeBackup(
  api: CollectionService,
  transfers: TransferService,
  language: 'ru' | 'en',
  rows: LedgerEntry[],
  report: Blob,
  signal: AbortSignal,
  progress: (s: string) => void,
) {
  signal.throwIfAborted();
  const untilAbort = takeUntil(fromEvent(signal, 'abort'));
  const job = await firstValueFrom(
    transfers.createExport('all', null, 'portable_backup', language),
  );
  const files = new Map<string, Blob>([['report.pdf', report]]);
  for (const section of sections) {
    signal.throwIfAborted();
    const expected = new Set(rows.filter((r) => r.section === section).map((r) => r.id));
    const total = expected.size;
    if (!total) continue;
    progress(sectionTitles[section] + ' · 0 / ' + total);
    const pdf = await renderShelfPdf({
      section,
      title: sectionTitles[section],
      language,
      list: true,
      total,
      signal,
      fetchPage: async (page, size) => {
        const pageData = await firstValueFrom(api.shelf(page, size, section));
        if (pageData.items.some((item) => !expected.delete(item.id)))
          throw new Error('Shelf changed');
        return pageData;
      },
      onProgress: (n) => progress(sectionTitles[section] + ' · ' + n + ' / ' + total),
    });
    files.set(section + '.pdf', pdf.file);
  }
  progress($localize`:@@ledgerPreparing:Preparing the backup and original photos…`);
  let status = job;
  const deadline = Date.now() + 15 * 60 * 1000;
  while (status.status === 'queued' || status.status === 'running') {
    signal.throwIfAborted();
    if (Date.now() > deadline) throw new Error('Backup timed out');
    await firstValueFrom(timer(1500).pipe(untilAbort));
    status = await firstValueFrom(transfers.getExport(job.id));
  }
  if (status.status !== 'ready' || !status.byte_size) throw new Error('Backup unavailable');
  signal.throwIfAborted();
  const grant = await firstValueFrom(transfers.downloadGrant(job.id));
  const response = await fetch(grant.url, {
    signal,
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!response.ok) throw new Error('Download failed');
  const archive = await response.blob();
  if (archive.size !== status.byte_size) throw new Error('Incomplete backup');
  files.set('backup.zip', archive);
  progress($localize`:@@ledgerZipping:Adding the reports to the ZIP…`);
  return bundle(files, signal);
}

export async function bundle(files: Map<string, Blob>, signal: AbortSignal) {
  // fflate uses ZIP32. Never write wrapped size fields.
  if ([...files.values()].reduce((sum, f) => sum + f.size, 0) > 0xffff0000)
    throw new Error('Too large for ZIP32');
  const parts: Blob[] = [];
  const zip = new Zip((error, chunk) => {
    if (error) throw error;
    parts.push(new Blob([chunk as Uint8Array<ArrayBuffer>]));
  });
  for (const [name, file] of files) {
    const entry = new ZipPassThrough(name);
    zip.add(entry);
    for (let offset = 0; offset < file.size; offset += 1024 * 1024) {
      signal.throwIfAborted();
      const chunk = await file.slice(offset, offset + 1024 * 1024).arrayBuffer();
      entry.push(new Uint8Array(chunk));
    }
    entry.push(new Uint8Array(), true);
  }
  zip.end();
  return new Blob(parts, { type: 'application/zip' });
}
