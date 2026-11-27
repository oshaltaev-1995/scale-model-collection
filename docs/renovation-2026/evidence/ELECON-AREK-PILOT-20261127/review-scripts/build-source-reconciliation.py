"""Reconcile adopted source evidence to actual ledger rows, without HTTP or mutations.

Run after actual creation is complete. This validates source relations only;
anonymous public verification remains an independent, separate receipt.
"""
import collections,csv,datetime,hashlib,json,pathlib,shutil
W=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(n):return json.loads((W/n).read_text())
plan=load('publication-plan.json')
assert sha(W/'publication-plan.json')=='83ad89e180dda1d718d90a4252964bc2bfbe2df97b3d4f8a3d5c20a1ea1624b5'
assert plan['count']==62 and len(plan['items'])==62
first=W/'publication-plan-batch-01.json'
pre=load('final62-local-preflight.json');assert pre['status']=='PASS_EXACT_ROOT_DERIVATION'
for batch,expected in [(1,'dff08983699b09f562d3c0cfc224450065bb271fbfeeafe3c37cf66df230afb0'),(2,pre['batches']['2']['plan_sha256']),(3,pre['batches']['3']['plan_sha256'])]:
 assert sha(W/f'publication-plan-batch-{batch:02d}.json')==expected
source=load('source-intake-relational-xlsx-audit.json')
for r in source['checksums']:assert sha(W/'research-input'/r['name'])==r['expected_sha256']
assert len(source['checksums'])==7 and all(source['workbook']['exact_csv_projections'].values())
cross=load('effective62-source-crosswalk.json');assert sha(W/'effective62-source-crosswalk.json')==pre['source_crosswalk_sha256']
items={r['candidate_id']:r for r in plan['items']};assert len(items)==62
ledger=load('production-mutation-ledger.json');actual={r['candidate_id']:r for r in ledger['new_items']}
assert set(actual)==set(items),'Actual ledger must cover exact adopted62; source reconciliation cannot invent UUIDs.'
assert all(r['state']=='published' and r.get('actual_owner_19_field_readback_verified') for r in actual.values())
assert len({r['id'] for r in actual.values()})==62
for cid,row in items.items():
 if row['existing_uuid']:assert actual[cid]['id']==row['existing_uuid']
media=ledger['media'];assert isinstance(media,dict)
assert set(media)<=set(items)
assert all(m['state']=='published' and m['target_item_id']==actual[cid]['id'] and m.get('actual_owner_original_sha_witness') for cid,m in media.items())
generation_calls=ledger.get('generation_calls',0);assert generation_calls==0
media_count=len(media);unique_originals={m['original_sha256'] for m in media.values()}

rows=[]
def add(kind,key,url,title,article,candidates,decision,reason,photo_sha='',capture_sha=''):
 cs=sorted(set(candidates));assert set(cs)<=set(items)
 rows.append(dict(source_partition=kind,source_record_key=key,source_url=url,raw_title=title,raw_source_article_not_factory_assignment=article,decision=decision,adopted_base_candidate_ids=';'.join(cs),actual_item_uuids=';'.join(actual[c]['id'] for c in cs),factory_article_number='',source_native_photo_sha256=photo_sha,source_capture_sha256=capture_sha,reason=reason))
for r in cross['source150']:
 raw=r['raw_source_observation'];cs=r['provisional_config_candidates']
 add('ORIGINAL_ARCHIVE150',r['source_observation_id'],raw['source_url'],raw['description'],raw['article'],cs,'BASE_EVIDENCE_CORRESPONDENCE' if cs else 'SOURCE_CONTEXT_OR_UNRESOLVED_EXECUTION_NOT_NEW_ITEM',r['correspondence_type']+'; original status/action preserved in source archive; source-record ID is not CatalogueItem identity.')
retail_photos=load('retail-product-photo-captures-all.json')['rows'];photo_lookup={p['key']:p for p in retail_photos}
for r in cross['current_retail284']:
 cs=['ELECON-BASE-'+r['candidate_configuration_key']] if r['candidate_configuration_key'] else []
 ps=r.get('photo_keys',[])
 add('CURRENT_RETAIL',r['source']+':'+r['source_record_key'],r['url'],r['raw_title'],r['raw_article'],cs,'ADOPTED_BASE_EVIDENCE_SPECIFIC_EXECUTION_UNVERIFIED' if cs else r['decision'],r.get('review_note') or 'Retail observation, not a dedicated factory model number or automatic colour release.',photo_lookup[ps[0]]['sha256'] if ps else '',photo_lookup[ps[0]]['source_html_sha256'] if ps else '')
for r in cross['current_gallery_main584']:
 cid=r['proposed_cohort_candidate_id'];cs=[cid] if cid else []
 add('CURRENT_GALLERY_MAIN584',r['gallery_numeric_id_not_model_identity'],r['gallery_url'],r['raw_title'],'',cs,r['cohort_correspondence_status'],r['reason']+' '+r['cohort_correspondence_warning'],r['native_photo']['sha256'])
gallery_context=load('modelecon-harvest/gallery-context-full.json')['items']
outside=[r for r in gallery_context if r['source_scope']!='MAIN_FIVE_COLLECTOR_GALLERIES_FACTORY_STATUS_UNVERIFIED']
assert len(outside)==284
for r in outside:
 add('CURRENT_GALLERY_OUTSIDE_FACTORY_SCOPE',r['item_url'].rstrip('/').rsplit('/',1)[-1],r['item_url'],r['actual_detail_title'],'',[],'EXCLUDE_SOURCE_CONVERSION_OR_AUTHOR_PROJECT',r['source_scope']+'; not factory base approval; no never-made inference.',capture_sha=r['actual_detail_html_sha256'])
with (W/'research-input/ELECON_AREK_FAMILIES.csv').open(encoding='utf-8-sig',newline='') as f:families=list(csv.DictReader(f))
historic_related={
1:['KAMAZ5511-DUMP'],2:['KAMAZ5320-FLATBED','KAMAZ5320-CANVAS'],3:['KAMAZ5410-TRACTOR','KAMAZ5410-ROADTRAIN-FLATBED','KAMAZ5410-ROADTRAIN-CANVAS'],4:['ODAZ9370-FLATBED','ODAZ9370-CANVAS'],5:['KAMAZ53212-FLATBED','KAMAZ53212-CANVAS'],6:['KAMAZ53212-MILK-TANKER'],7:['KAMAZ5325-FLATBED','KAMAZ5325-CANVAS'],8:['KAMAZ4310-FLATBED','KAMAZ4310-CANVAS'],9:['KAMAZ4310-RALLY-BOX'],10:['KAMAZ4310-RALLY-BOX'],11:['KAMAZ53213-AP5'],12:[],13:['KAMAZ43105-CANVAS'],14:[],15:['KAMAZ43101-010-CANVAS'],16:['KAMAZ43101-028-CANVAS'],17:['KAMAZ55105-AGRICULTURAL-DUMP'],18:['KAMAZ4925-RALLY'],19:['KAMAZ4326-FLATBED','KAMAZ4326-CANVAS'],20:['KAMAZ4350-CANVAS'],21:['KAMAZ4911-RALLY'],22:['AMOF15-FLATBED'],23:['AMOF15-TANKER'],24:['AMOF15-VAN'],25:['ZIL131-FLATBED','ZIL131-CANVAS'],26:['ZIL131-FUEL-TANKER'],27:['ZIL131-FIRE'],28:['URAL5557-AGRICULTURAL-DUMP'],29:['URAL55571-DUMP'],30:['URAL4320-FLATBED','URAL4320-CANVAS','URAL4320-KUNG'],31:['URAL43206-FLATBED','URAL43206-CANVAS'],32:['URAL4320-GRAD'],33:['URAL44202-ROADTRAIN-FLATBED','URAL44202-ROADTRAIN-CANVAS'],34:['MAZ7310-FLATBED'],35:['MAZ7310-AIRPORT-FIRE']}
for n,r in enumerate(families,1):
 related=['ELECON-BASE-'+k for k in historic_related[n]]
 note=' Related adopted base configurations only, not a claim of a dedicated factory number or exact historical execution.'
 if n==12:note=' Historical AR-2(43105)-215 assertion is retained. Exact ready-miniature body cannot be independently bound to a distinct AR-2base in this pass; ordinary fire/assistance KUNG wording is not silently converted to AR-2.'
 if n==14:note=' Historical unsuffixed43101family assertion is retained. Do not infer an extra generic base on top of the independently supported010/028configurations.'
 add('HISTORICAL35_CONTEXT',f'HIST-{n:03d}',r['source'],r['model']+' — '+r['body_or_note'],'',related,'HISTORICAL_RANGE_CORROBORATION_NOT_SKU' if related else 'HISTORICAL_FAMILY_CONTEXT_WITHOUT_DISTINCT_BOUND_BASE',r['row_type']+'; raw claimed year='+r['year_claim']+'; no public release date or prototype years inferred.'+note)
assert len(rows)==1337
assert len({(r['source_partition'],r['source_record_key']) for r in rows})==1337

def csvsave(name,data,cols=None):
 with (W/name).open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.DictWriter(f,fieldnames=cols or list(data[0]));wr.writeheader();wr.writerows(data)
csvsave('ELECON_AREK_MATCH_MATRIX.csv',rows)
hold=[r for r in rows if r['source_partition'] in ['CURRENT_RETAIL','CURRENT_GALLERY_MAIN584','CURRENT_GALLERY_OUTSIDE_FACTORY_SCOPE'] and not r['adopted_base_candidate_ids']]
assert len(hold)==341
csvsave('ELECON_AREK_HOLD_DECISIONS.csv',hold)
donors=[]
for cid,row in items.items():
 m=media.get(cid);f=row['catalogue_fields']
 donors.append(dict(candidate_id=cid,actual_item_uuid=actual[cid]['id'],display_name_ru=f['display_name_ru'],display_name_en=f['display_name_en'],record_state=actual[cid]['state'],actual_media_uuid=m['media_id'] if m else '',actual_original_sha256=m['original_sha256'] if m else '',donor_source_item_uuid=m.get('source_item_id','') if m else '',donor_source_media_uuid=m.get('source_media_id','') if m else '',image_status='EXISTING_OWN_ILLUSTRATION_ACTUALLY_PUBLISHED' if m else 'NO_PUBLISHED_IMAGE',new_generation_allowed=False,factory_article_number='',colour_name=''))
assert len(donors)==62
csvsave('ELECON_AREK_IMAGE_DONOR_MATRIX.csv',donors)
report=f'''# Элекон (АРЕК): сверка источников и публикации

По фактическому реестру Owner опубликованы **62 карточки** базовых конфигураций. Первые 11 UUID сохранены; повторное создание не выполнялось. К ним привязано **{media_count} существующих собственных иллюстраций** из {len(unique_originals)} оригиналов; без опубликованного изображения остаётся {62-media_count} карточек. Новые иллюстрации моделей не генерировались.

Архив содержит 150 исходных наблюдений: 78 розничных, 4 коллекционерских и 68 типов галерейных названий. Это не 150 различных выпусков. Проверены 7 контрольных сумм, все 6 листов XLSX и соответствующие CSV; формул нет. В текущих розничных источниках рассмотрены 255 карточек готовых миниатюр и отдельно исключены 29 записей деталей.

В пяти основных галереях фактически получены 584 индивидуальных URL: 493 КамАЗ, 26 ЗИЛ, 14 Урал, 5 МАЗ и 46 АМО. Отдельные разделы содержат 45 конверсий и 239 авторских проектов. Все 868 наблюдённых индивидуальных страниц ответили HTTP 200. Исторический счётчик 627 не сошёлся с текущим обходом; полнота всего исторического каталога производителя не заявляется. Галерейный URL и его конечный номер не являются заводским SKU.

Матрица содержит 1337 строк разных источников и контекстов: 150 исходных наблюдений, 284 текущие розничные записи, 868 текущих галерейных URL и 35 исторических семейств. Эти числа не складываются в количество выпусков. Таблица HOLD/EXCLUDE содержит 341 текущую источниковую запись без утверждённой привязки к базовой карточке, включая детали, конверсии и авторские проекты; это не 341 «невыпущенная модель».

Коды ELK сохранены как магазинные. Заводские артикулы всех 62 карточек оставлены пустыми: точного подтверждения привязки кода нет. Не подтверждённые цвета, годы, даты, номера выпусков и серии также пусты; aliases — пустые массивы. Два предложения, отличавшиеся обтекателем, объединены с основными конфигурациями. Индексы контейнерного тягача и суффикс -01 у самосвала с двумя запасными колёсами в публичных полях сужены по утверждённому решению; исходные названия сохранены в свидетельствах.

Подтверждение этой сверки относится к источникам и фактическому журналу Owner. Независимая анонимная проверка публичной выдачи выполняется отдельно. Текущее состояние журнала: `{ledger['state']}`. Не установленные специальные исполнения, заводское происхождение печати, часы, спорные надстройки и торговые наборы не превращены автоматически в новые базовые карточки.

Исходный архив: `{source['source_archive']['name']}`, SHA-256 `{source['source_archive']['sha256']}`. Утверждённый план: `{sha(W/'publication-plan.json')}`. Иллюстрации представляют реальные прототипы; чужие розничные и коллекционерские фото использованы только как фактические свидетельства.
'''
(W/'ELECON_AREK_IMPORT_GAP_REPORT.md').write_text(report)
outputs=['ELECON_AREK_MATCH_MATRIX.csv','ELECON_AREK_HOLD_DECISIONS.csv','ELECON_AREK_IMAGE_DONOR_MATRIX.csv','ELECON_AREK_IMPORT_GAP_REPORT.md']
previous=W/'source-output-validation.json'
if previous.exists():
 history=W/'source-output-validation-history';history.mkdir(exist_ok=True)
 target=history/(sha(previous)+'.json')
 if not target.exists():shutil.copyfile(previous,target)
validation=dict(schema='ELECON_SOURCE_OUTPUT_VALIDATION_V1',status='PASS_SOURCE_RELATIONS_AND_ACTUAL_OWNER_LEDGER_ONLY',at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),ledger_sha256=sha(W/'production-mutation-ledger.json'),ledger_state=ledger['state'],effective_plan_sha256=sha(W/'publication-plan.json'),source_archive_sha256=source['source_archive']['sha256'],source_checksums7_pass=True,workbook_sheets6_and_csv_projections_pass=True,first_batch_immutable_sha256=sha(first),actual_published_UUIDs=[actual[c]['id'] for c in sorted(actual)],actual_published_count=62,actual_media_count=media_count,unique_original_count=len(unique_originals),image_gaps=62-media_count,source_counts=dict(original150=150,retail_current284=284,retail_miniature_candidates255=255,parts_excluded29=29,main_gallery584=584,separate_conversions45=45,separate_author_projects239=239,historical_family_context35=35,total_source_context_rows1337=1337,hold_exclude_current_source_observations341=341),output_rows=dict(ELECON_AREK_MATCH_MATRIX=1337,ELECON_AREK_HOLD_DECISIONS=341,ELECON_AREK_IMAGE_DONOR_MATRIX=62),outputs={n:dict(sha256=sha(W/n),bytes=(W/n).stat().st_size) for n in outputs},public_verification_is_separate=True,no_claim_of_full_historical_factory_catalogue=True,generation_calls=0,production_mutations=False)
previous.write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(validation_sha256=sha(previous),status=validation['status'],actual62=62,media=media_count,gaps=62-media_count,output_rows=validation['output_rows']),ensure_ascii=False))
