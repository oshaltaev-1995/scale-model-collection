"""Build content-only evidence from completed UI publication and independent GETs."""
import csv, datetime, hashlib, io, json, pathlib, shutil, sys
from collections import Counter
from zoneinfo import ZoneInfo

R = pathlib.Path('/Users/olegshaltaev/Code/scale-model-collection')
W = pathlib.Path(__file__).resolve().parent
E = R/'docs/renovation-2026/evidence/DEAGOSTINI-FOUR-SERIES-20261208'
sys.path.insert(0,str(R/'backend/src'))
from scale_model_collection.catalogue_illustration_visual_standard import inspect_visual_standard_raster, VISUAL_STANDARD_CHECKSUM

def read(p): return json.loads(p.read_text())
def write(p,d): p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

plan = read(W/'publication-plan.json')
receipts = {r['receipt']['item_id']:r['receipt'] for r in read(W/'owner5.json')}
v = read(W/'verification/publication-verification.json')
comparisons = {loc:read(W/('verification/global-comparison.json' if loc=='en' else 'verification/global-comparison-ru.json')) for loc in ('en','ru')}
assert len(plan)==len(receipts)==v['pass_count']==269 and v['status']=='pass' and v['final']
assert not v['flagged_count'] and not v['receipt_errors']
assert all(c['status']=='pass' and c['before_total']==c['after_total']==4046 and c['non_target_count']==3777 for c in comparisons.values())
original = read(W/'master-raster-audit.json')
originals = {r['n']:r for r in original['items']}
native_cache = {r['n']:r for r in read(W/'qa/native-selected-raster-precheck.json')} if (W/'qa/native-selected-raster-precheck.json').exists() else {}
qaA = {r['n']:r for r in read(W/'qa/A-visual-review.json')}
qaD = {r['n']:r for r in read(W/'qa/D-visual-review.json')['rows']}
native, selected = [], []
for p in plan:
    assert sha(pathlib.Path(p['path']))==p['sha256']==receipts[p['item_id']]['original_sha256']
    if '/native-fixes/' in p['path']:
        reviewpath = W/'qa'/('native43-review-A.json' if p['n']==43 else f'native{p["n"]}-review-D.json')
        review=read(reviewpath)
        assert review['status']=='pass'
        assert review.get('selected_sha256',review.get('sha256'))==p['sha256']
        cached=native_cache.get(p['n'])
        raster=cached['raster'] if cached and cached['sha256']==p['sha256'] else inspect_visual_standard_raster(pathlib.Path(p['path'])).model_dump(mode='json')
        native.append(dict(n=p['n'],item_id=p['item_id'],series=p['series'],issue=p['issue'],name=p['expected_name'],path=p['path'],sha256=p['sha256'],independent_review=str(reviewpath.relative_to(W)),raster=raster))
    else:
        review=(qaA if p['n']<=134 else qaD)[p['n']]
        assert review['status']=='pass', f'Visual gate {p["n"]}: {review["status"]}'
        assert p['sha256']==originals[p['n']]['sha256']
        raster=originals[p['n']]['raster']
    assert raster['exact_canvas'] and raster['opaque_canvas'] and raster['background_compliant'] and raster['clipping']=='pass'
    selected.append(dict(n=p['n'],item_id=p['item_id'],sha256=p['sha256'],raster=raster))
write(W/'selected-native-corrections.json',native)
write(W/'selected-master-raster-audit.json',dict(visual_standard_checksum=VISUAL_STANDARD_CHECKSUM,counts=dict(total=269,native=len(native),exact_canvas=269,opaque=269,background_raster_compliant=269,clipping_pass=269,advisory=dict(Counter(r['raster']['passenger_car_target'] for r in selected))),items=selected,limit='Raster measurements support subject QA; they do not prove vehicle identity or historical reference dispatch.'))

E.mkdir(parents=True,exist_ok=True)
for src in ['intake-audit.json','master-raster-audit.json','sha256-full-inventory.json','production-preflight.json','mapping-reviewed.json','observed-pageof.json','publication-plan.json','selected-native-corrections.json','selected-master-raster-audit.json','owner5.json','owner5-witnesses.json','receipt-revisions.json','superseded-owner5.json','metadata-root-preflight.json','metadata-planned-updates.json','verification/authorized-metadata-ledger.json','verification/authorized-image-classification-ledger.json','qa/A-reference-sha-index.json','qa/A-visual-review.json','qa/D-source-index.json','qa/D-visual-review.json','qa/D-metadata-proposals.json','qa/final-evidence-review-B.json','qa/final-trucks251-269-review-B.json','qa/n198-granularity-review-B.json']:
    source=W/src
    if source.exists():
        dest=E/source.name
        # Compact large machine-readable records; never include image binaries or signed URLs.
        if source.suffix=='.json': dest.write_text(json.dumps(read(source),ensure_ascii=False,separators=(',',':'))+'\n')
        else: shutil.copyfile(source,dest)
for source in (W/'qa').glob('native*-review-*.json'): shutil.copyfile(source,E/source.name)
shutil.copyfile(W/'verification/ui-public-smoke.json',E/'ui-public-smoke.json')
for source in (W/'native-fixes').iterdir():
    if source.suffix not in ('.json','.txt'): continue
    dest=E/'generation';dest.mkdir(exist_ok=True);shutil.copyfile(source,dest/source.name)
code=E/'verification-code';code.mkdir(exist_ok=True)
for source in ['safe_intake.py','audit_masters.py','run_preflight.py','capture_before.py','capture-owner.py','verification/watch_publication.py','build-final-report.py']:
    shutil.copyfile(W/source,code/pathlib.Path(source).name)

register=[]
beforegran={r['id']:(r.get('primary_image') or {}).get('prototype_granularity') for r in read(W/'verification/global-before.json')['items']}
for p in plan:
    rec=receipts[p['item_id']]
    register.append(dict(n=p['n'],item_id=p['item_id'],series=p['series'],issue=p['issue'],name=p['expected_name'],old_media_id=p['expected_media_id'],new_media_id=rec['media_id'],selected_master=str(pathlib.Path(p['path']).relative_to(R)),master_sha256=p['sha256'],native_correction='/native-fixes/' in p['path'],background_only_source_claim=p['background_only'],old_prototype_granularity=beforegran[p['item_id']],prototype_granularity=p['prototype_granularity'],selection_fingerprint=rec['selection_fingerprint'],publication_fingerprint=rec['publication_fingerprint']))
buf=io.StringIO(newline='');writer=csv.DictWriter(buf,fieldnames=list(register[0]),lineterminator='\n');writer.writeheader();writer.writerows(register)
(E/'publication-register.csv').write_text(buf.getvalue(),encoding='utf-8-sig')
write(E/'public-body-verification.json',[{k:r[k] for k in ('n','item_id','receipt_media_id','receipt_original_sha256','selection_fingerprint','publication_fingerprint','checked_at','derivatives','checks','issues','status')} for r in v['items']])
before=read(W/'verification/global-before.json');after=read(W/'verification/global-after.json')
bm={r['id']:r for r in before['items']};am={r['id']:r for r in after['items']}
assert set(bm)==set(am) and sum(bool(r['primary_media_id']) for r in after['items'])==4046
targets={r['item_id'] for r in plan}
write(E/'global-binding-comparison.json',[dict(item_id=uid,targeted=uid in targets,before_media_id=bm[uid]['primary_media_id'],after_media_id=am[uid]['primary_media_id']) for uid in sorted(bm)])
for loc,c in comparisons.items():write(E/f'global-comparison-{loc}.json',c)
snapshot_paths=['before-global4046.json','verification/global-before.json','verification/global-before-ru.json','verification/global-after.json','verification/global-after-ru.json']
write(E/'full-snapshot-sha256.json',[dict(local_path=str((W/p).relative_to(R)),sha256=sha(W/p)) for p in snapshot_paths])
refsA=read(W/'qa/A-reference-sha-index.json');refsD=[r for row in read(W/'qa/D-source-index.json') for r in row['references']]
refs=refsA+refsD;downloaded=[r for r in refs if r.get('status')=='downloaded']
ledger=read(W/'verification/authorized-metadata-ledger.json')
maxprocess=max(d['actual_vs_process_image_decoded_mae'] for r in v['items'] for d in r['derivatives'].values())
maxpng=max(d['actual_vs_png_resize_mae'] for r in v['items'] for d in r['derivatives'].values())
summary=dict(status='PASS',completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),completed_at_local=datetime.datetime.now(ZoneInfo('Europe/Helsinki')).isoformat(),published_images=269,series=dict(Counter(p['series'] for p in plan)),archive_reviewed_claim=307,source_unchanged_not_independently_reaudited=38,source_subject_corrections=242,source_background_only=27,selected_builtin_masters=len(native),builtin_attempts=len(list((W/'native-fixes').glob('*result.json'))),metadata_cards_corrected=len({r['item_id'] for r in ledger}),public_webp_bodies=538,global_cards=4046,global_cards_with_primary=4046,non_target_bindings_compared=3777,decoded_mae_process_max=maxprocess,decoded_mae_png_resize_max=maxpng,provided_master_checksums_matched=269,own_archive_inventory_files=1159,actual_reference_records_downloaded=len(downloaded),reference_records_unavailable=len(refs)-len(downloaded),reference_records_matching_declared_sha=sum(bool(r.get('declared_sha256')) and r.get('declared_sha256')==r.get('sha256') for r in downloaded),external_PRO_dispatch_independently_attested=False,source_zip_sha256='c70f2855bd591f5536d80480ee65a4141c10ae3c7381b7a387581e4cc5539abb',deployments=0,app_source_changes=0,old_media_deleted=0)
write(E/'verification-summary.json',summary)
fix_table='\n'.join(f'| {r["series"]} | {r["issue"]} | {r["name"]} |' for r in native)
(E/'RESTORE.md').write_text('''# Сохранённые материалы и возврат привязок

Исходный архив сохранён по пути `/Users/olegshaltaev/Desktop/Каталог/исправления/OMA_VERSTAS_DeAgostini_4_series_2026-12-08.zip`.
SHA-256: `c70f2855bd591f5536d80480ee65a4141c10ae3c7381b7a387581e4cc5539abb`.
В `publication-register.csv` записаны UUID, старые и новые media ID, пути и SHA выбранных мастеров.
Бинарные PNG, фактически полученные предметные фото и публичные WebP остаются в `work/deagostini-four-series-20261208/`.
Исходный ZIP и прежние медиа не удалялись. Evidence в Git содержит реестры, происхождение, полные промпты, контрольные суммы и подтверждения; это не самодостаточная резервная копия бинарных файлов.

Для возврата одной привязки открыть обычный Owner-редактор той же карточки, выбрать прежнего кандидата без повторной загрузки, проверить соответствие актуальным данным и опубликовать через интерфейс. Не перезаписывать общий asset.
Для трёх исправленных карточек прежние значения полей указаны в `authorized-metadata-ledger.json`; после возврата идентификационных полей может потребоваться новая приёмка изображения. Завершать возврат публичной RU/EN-проверкой.
Для n198 сохранено настоящее подтверждение единственной публикации. Повторная загрузка тех же байтов заблокирована как дубликат и не опубликована; superseded-подтверждений нет. Новая индивидуальная иллюстрация принята как exact_modification по отдельной независимой сверке выпуска вместо прежнего vehicle_family; решение и границы записаны в authorized-image-classification-ledger.json.
''')
report=f'''# DeAgostini: четыре серии, партия от 8 декабря 2026

Публикация завершена 9 декабря 2026, Europe/Helsinki.

На проде опубликованы **269 индивидуальных замен**. Все 269 карточек независимо сверены с фактически полученными фотографиями конкретных выпусков. У всех **4046 карточек каталога сохранена публичная привязка основного изображения**. Код приложения и деплой не менялись; UUID, номера выпусков и неизменяемые служебные имена идентичности сохранены. Отображаемые названия двух карточек уточнены отдельно. Старые медиа не удалялись.

| Серия | Заменено |
| --- | ---: |
| Автомобиль на службе | 80 |
| Автолегенды СССР и соцстран | 108 |
| Автолегенды. Новая эпоха | 36 |
| Автолегенды СССР. Грузовики | 45 |

Архив содержит аудит 307 карточек: 242 предметные замены, 27 замен фона и 38 сохранённых обложек. Последние 38 заново сплошным предметным аудитом здесь не проверялись. ZIP прошёл CRC; совпали все **269 предоставленных контрольных сумм мастеров**. Отдельно самостоятельно рассчитан реестр всех 1159 файлов, включая сам список сумм; это другой вид проверки.

До изменений сверены все 269 UUID в RU/EN и фактически получены обе прежние производные. У 257 строк исходный SHA относится к gallery, у 12 — к detail; устаревших исходных привязок не обнаружено. Для 153 строк архив не содержал прежний media ID — его восстановили по согласованным публичным UUID, detail/list и фактическим SHA, а не угадывали по названию.

Исходные 269 PNG — RGB, непрозрачные 1536 × 1024, без обрезки; 201 попал в оба рекомендованных диапазона легковой машины, 68 получил предметную оценку с сохранением естественных пропорций. Эти исходные количества не выдаются за замеры доработанных мастеров. Для всех окончательно выбранных файлов техническая проверка пройдена; замеры сохранены в `selected-master-raster-audit.json`. Фон принят как визуально равномерный тёплый ivory; математически постоянный RGB не заявляется.

Для сравнения фактически скачано {len(downloaded)} записей фотографий, {len(refs)-len(downloaded)} запросов источников недоступны. У {summary['reference_records_matching_declared_sha']} полученных файлов совпал предоставленный SHA; для остальных сохранён SHA реально полученного файла, равенство исходным байтам ПРО не заявляется. Историческая передача фотографий во внешнюю генерацию ПРО независимо не подтверждена. Все 269 пар просмотрены, сложные элементы — в увеличении; индивидуальный просмотр каждого дополнительного файла не заявляется. Видимые признаки подтверждены в пределах ракурсов и разрешения, скрытые мелкие детали не аттестованы.

Перед публикацией **{len(native)} мастеров** точечно доработаны встроенным ImageGen с фактически приложенными фотографиями и повторной независимой приёмкой:

| Серия | Выпуск | Модель |
| --- | ---: | --- |
{fix_table}

Исправлены линза и надписи «Latvija 10» инкассаторского РАФа, зеркальная капотная надпись РАФ‑2914, жёлтые метки БА‑27М, деревянная рукоять БРДМ‑2У, эмблема Москвича, бортовая надпись ВАЗ‑2131, пятиспицевые парные диски «Патриота», встречные VESTA на крыше и предупреждение «ОГНЕОПАСНО». Мелкий передний логотип РАФ‑Labbé принят со стилистическим типографским ограничением. Роли, SHA входов, полные промпты, нативные выходы и отклонённая попытка сохранены. Программные перекраска, отражение, растяжение и замена фона не применялись.

В данных трёх карточек уточнены: Москвич‑400‑420 ОРУД №6 ([современный выпуску обзор DIECAST43](https://diecast43.livejournal.com/196368.html)); СемАР‑3234 №246 и обрезанный диапазон 2005–2007 ([вторичный каталог](https://moyakollektsiya.ru/model/semar-3234-avtolegendy-sssr-i-soczstran-%E2%84%96246-oranzhevoe-marshrutnoe-taksi-143/), годы не подтверждены страницами журнала); прототип ВИС‑294611 №253 при сохранении журнального названия «ВИС‑234611» и с публичным пояснением расхождения ([описание современного выпуску обзора](https://www.youtube.com/watch?v=9Te7LJdtsPo)). Прежние и новые значения RU/EN сохранены в реестре разрешённых изменений.

Для каждой замены прочитаны пять буквальных Owner-полей, затем выполнены независимые публичные GET RU/EN и загружены **538 настоящих WebP**: gallery 960 × 640 и detail 1536 × 1024. Максимальная ошибка декодированных производных относительно локального `process_image`: **{maxprocess:.6f}**, относительно масштабированного PNG: **{maxpng:.6f}**. Это доказательство доставки и привязок, отдельно от предметной проверки.

У n198 уровень новой иллюстрации принят как `exact_modification` после отдельной независимой сверки конкретного выпуска «Лада Priora» №11, вместо `vehicle_family` прежнего изображения. Это новое индивидуальное изображение, не повышение точности старого общего fallback. Попытка повторно загрузить те же байты заблокирована как дубликат и не опубликована; обхода проверки или новой публикации не было. У n245 сохранён исходный `base_vehicle`, у остальных — их прежний уровень. Общая сверка RU/EN подтвердила 4046 UUID и сохранение **3777 нецелевых media-привязок**; добавленных или пропавших карточек нет. Метаданные изменены только по разрешённому реестру трёх карточек. Нецелевые тела изображений и личные связи пользователей непосредственно не проверялись.

Контрольный просмотр публичной карточки РАФ‑Labbé в Chrome подтвердил загрузку новой иллюстрации 1536 × 1024. На этой же странице блок «Доступно для обмена» вернул ошибку и после одного повторного запроса. Причина и наличие ошибки до этой партии не установлены; она отмечена отдельно в `ui-public-smoke.json`, код приложения в рамках публикации изображений не менялся.

[Реестр публикации](../evidence/DEAGOSTINI-FOUR-SERIES-20261208/publication-register.csv) · [Проверка](../evidence/DEAGOSTINI-FOUR-SERIES-20261208/verification-summary.json) · [Сохранённые материалы](../evidence/DEAGOSTINI-FOUR-SERIES-20261208/RESTORE.md).
'''
out=R/'docs/renovation-2026/reports/2026-12-08-DEAGOSTINI-FOUR-SERIES-REPLACEMENTS.md';out.write_text(report)
inventory=[dict(path=str(p.relative_to(E)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(E.rglob('*')) if p.is_file() and p.name!='evidence-sha256.json']
write(E/'evidence-sha256.json',dict(files=inventory,report_path=str(out.relative_to(R)),report_sha256=sha(out)))
print(json.dumps(summary,ensure_ascii=False))
