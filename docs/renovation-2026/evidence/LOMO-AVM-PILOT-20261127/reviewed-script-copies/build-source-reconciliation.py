"""Guarded local source/actual-ledger reconciliation. No HTTP or application writes.

Run only after all96actual UUIDs+Owner fields and final media are persisted.
This source validation is separate from anonymous final public verification.
"""
import collections,csv,datetime,hashlib,json,pathlib,shutil
W=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(n):return json.loads((W/n).read_text())
proposal=load('combined96-exact-field-review-proposal.json')
assert sha(W/'combined96-exact-field-review-proposal.json')=='2ce67f79ec9cc15b0c3f88fd46a2b2a996f4ab00bf5bcebd9cf845814e572962'
plan=load('publication-plan.json');items={r['candidate_id']:r for r in plan['items']};assert len(items)==plan['count']==96
assert {r['candidate_id']:r['catalogue_fields'] for r in proposal['items']}=={c:r['catalogue_fields'] for c,r in items.items()}
assert sha(W/'publication-plan-batch-01.json')=='c356f5cecad6b73f7fcdcd99e1617d4b4927d7f1d134447b5d394071112e17ea'
batchrows=[]
for n in [1,2,3]:
 b=load(f'publication-plan-batch-{n:02d}.json');batchrows.extend(b['items'])
assert len(batchrows)==96 and len({r['candidate_id'] for r in batchrows})==96
assert {r['candidate_id']:r['catalogue_fields'] for r in batchrows}=={c:r['catalogue_fields'] for c,r in items.items()}
source=load('source-relational-xlsx-validation.json');assert source['status']=='PASS_SOURCE_BYTES_AND_CSV_WORKBOOK_RELATIONS'
assert len(source['checksums'])==11
for r in source['checksums']:assert sha(W/'research-input'/r['name'])==r['expected_sha256']
assert source['workbook']['sheet_count']==7 and source['workbook']['formula_cells']==[] and all(source['workbook']['projections'].values()) and all(source['relations'].values())
ledger=load('production-mutation-ledger.json');actual={r['candidate_id']:r for r in ledger['new_items']}
assert set(actual)==set(items),'Require exact96actual ledger UUIDs; never infer completed publication.'
assert len({r['id'] for r in actual.values()})==96
assert all(r['state']=='published' and r.get('actual_owner_19_field_readback_verified') for r in actual.values())
for cid,r in items.items():
 if r.get('existing_uuid'):assert r['existing_uuid']==actual[cid]['id']
media=ledger['media'];assert isinstance(media,dict) and set(media)<=set(items)
for cid,m in media.items():assert m['state']=='published' and m['target_item_id']==actual[cid]['id'] and m.get('actual_owner_original_sha_witness')
media_scope=load('root-final-media-visual-adoption.json');expected_media={r['candidate_id']:r for r in media_scope['rows']}
assert set(media)==set(expected_media),'Source outputs require ALL final adopted image bindings actually published, not an interim zero/partial media count.'
for cid,r in expected_media.items():
 assert media[cid]['original_sha256']==r.get('source_original_sha256',r.get('original_sha256'))
if media_scope.get('media_plan_file'):
 assert sha(W/media_scope['media_plan_file'])==media_scope['media_plan_sha256']
assert ledger['generation_calls']==0
archive=list(csv.DictReader((W/'research-input/LOMO_AVM_MASTER_REGISTER_111.csv').open(encoding='utf-8-sig')));raw={r['record_id']:r for r in archive};assert len(raw)==111
cross=proposal['source_observation_crosswalk'];assert {r['source_observation_id'] for r in cross}==set(raw)
assert collections.Counter(r['disposition'] for r in cross)=={'CREATE_REPRESENTATIVE_SOURCE':95,'NO_SECOND_CARD_COLOUR_OBSERVATION':3,'NO_SECOND_CARD_ALIAS_OR_POSSIBLE_CROSSWALK':5,'HOLD_UNRESOLVED_EVIDENCE':4,'EXCLUDE_THIS_ROAD_COHORT':4}
rows=[]
for r in cross:
 cid=r['target_candidate_id'];a=raw[r['source_observation_id']];assert r['raw_observation']==a
 if cid:assert cid in items
 rows.append(dict(source_partition='ORIGINAL_ARCHIVE111',source_record_id=r['source_observation_id'],raw_code_not_automatic_factory_article=a['code_raw'],raw_model_name_ru=a['model_name_ru'],source_url=a['source_url'],source_action=a['catalog_action'],decision=r['disposition'],target_candidate_id=cid or '',possible_match_not_confirmed_alias=r['possible_match_candidate_id'] or '',actual_item_uuid=actual[cid]['id'] if cid else '',record_state=actual[cid]['state'] if cid else '',factory_article_number=items[cid]['catalogue_fields']['article_number'] or '' if cid else '',actual_media_uuid=media[cid]['media_id'] if cid in media else '',reason=r['reason']))
live=load('live-mkpo-zis5-field-review-draft.json');cid='LIVE-MKPO-ZIS5';r=live['actual_product']
rows.append(dict(source_partition='ADDITIONAL_CONCRETE_LIVE_RELEASE',source_record_id=cid,raw_code_not_automatic_factory_article=r['code_raw'],raw_model_name_ru=r['title'],source_url=r['url'],source_action='BOUNDED111_CODE_COLLISION_DISCOVERY',decision='CREATE_SEPARATE_CONCRETE_RELEASE',target_candidate_id=cid,possible_match_not_confirmed_alias='',actual_item_uuid=actual[cid]['id'],record_state=actual[cid]['state'],factory_article_number='',actual_media_uuid=media[cid]['media_id'] if cid in media else '',reason='Actual MKPO miniature and independent catalogue-transcribed576configuration; not silent replacement of archive039staffbus and not a factory article assertion.'))
families=list(csv.DictReader((W/'research-input/LOMO_AVM_PROTOTYPE_FAMILIES_FOR_FUTURE_RESEARCH.csv').open(encoding='utf-8-sig')));history=list(csv.DictReader((W/'research-input/LOMO_AVM_HISTORICAL_VARIANTS.csv').open(encoding='utf-8-sig')))
assert len(families)==39 and len(history)==7
for n,r in enumerate(families,1):rows.append(dict(source_partition='HISTORICAL_FAMILY_CONTEXT39',source_record_id=f'FAMILY-{n:03d}',raw_code_not_automatic_factory_article='',raw_model_name_ru=r['family'],source_url=r['source_url'],source_action='DO_NOT_GENERATE_SKU',decision='CONTEXT_ONLY_NOT_A_CARD',target_candidate_id='',possible_match_not_confirmed_alias='',actual_item_uuid='',record_state='',factory_article_number='',actual_media_uuid='',reason='Uncoded historical family, no automatic release or completion inference.'))
for n,r in enumerate(history,1):rows.append(dict(source_partition='HISTORICAL_VARIANT_CONTEXT7',source_record_id=f'HISTORY-{n:03d}',raw_code_not_automatic_factory_article='',raw_model_name_ru=r['model_family'],source_url=r['url'],source_action=r['decision'],decision='CONTEXT_ONLY_NO_TYPED_DATES_OR_EXTRA_CARD',target_candidate_id='',possible_match_not_confirmed_alias='',actual_item_uuid='',record_state='',factory_article_number='',actual_media_uuid='',reason='Raw period='+r['period']+'; '+r['observation']+'; no public release date/prototype years inferred.'))
assert len(rows)==158 and len({(r['source_partition'],r['source_record_id']) for r in rows})==158
def csvsave(n,data):
 with (W/n).open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(data[0]));writer.writeheader();writer.writerows(data)
csvsave('LOMO_AVM_MATCH_MATRIX.csv',rows)
notnew=[r for r in rows if r['source_partition']=='ORIGINAL_ARCHIVE111' and r['decision']!='CREATE_REPRESENTATIVE_SOURCE'];assert len(notnew)==16
csvsave('LOMO_AVM_HOLD_AND_NO_SECOND_CARD_DECISIONS.csv',notnew)
donors=[]
for cid,r in sorted(items.items()):
 m=media.get(cid);f=r['catalogue_fields'];donors.append(dict(candidate_id=cid,actual_item_uuid=actual[cid]['id'],display_name_ru=f['display_name_ru'],display_name_en=f['display_name_en'],record_state=actual[cid]['state'],factory_article_number=f['article_number'] or '',colour_name=f['colour_name'] or '',actual_media_uuid=m['media_id'] if m else '',original_sha256=m['original_sha256'] if m else '',source_item_uuid=m.get('source_item_id','') if m else '',source_media_uuid=m.get('source_media_id','') if m else '',image_status='EXISTING_OWN_ILLUSTRATION_ACTUALLY_PUBLISHED' if m else 'NO_PUBLISHED_IMAGE',new_generation_allowed=False))
csvsave('LOMO_AVM_IMAGE_DONOR_MATRIX.csv',donors)
articles={cid:r['catalogue_fields']['article_number'] for cid,r in items.items() if r['catalogue_fields']['article_number'] is not None};assert articles=={'LOMO-001':'401','LOMO-010':'451','LOMO-105':'097','LOMO-106':'080'}
nullbrands=sum(r['catalogue_fields']['brand_id'] is None for r in items.values());assert nullbrands==8
originals={m['original_sha256'] for m in media.values()}
report=f'''# ЛОМО / ЛОМО-АВМ: источники и фактическая публикация

По фактическому журналу Owner опубликовано 96 карточек. Первые 12 UUID сохранены. К карточкам привязано {len(media)} существующих собственных иллюстраций из {len(originals)} оригиналов; без изображения остаётся {96-len(media)} карточек. Новые иллюстрации моделей не генерировались.

Исходный реестр содержит 111 наблюдений: 85 первоначальных дорожных кандидатов и 26 записей для отдельной сверки. После проверки 95 наблюдений представляют самостоятельные принятые карточки; три цветовых наблюдения и пять алиасов или возможных магазинных соответствий не создают повторных карточек. Четыре наблюдения остаются HOLD, четыре исключены из этой дорожной партии. Ещё одна фактически подтверждённая модель МКПО найдена при проверке коллизии кода 576 и добавлена отдельно: 95 + 1 = 96 карточек.

Архивные 39 исторических семейств и семь записей об эволюции моделей сохранены как контекст. Они не стали самостоятельными SKU. Матрица содержит 158 строк: 111 исходных наблюдений, одну дополнительную конкретную модель, 39 семейств и семь исторических записей. Это не число выпусков производителя. Проверены 11 контрольных сумм, все семь листов XLSX и шесть табличных соответствий CSV; формул нет. Только написание логического признака True/TRUE в таблице семейств приведено к общему виду для сравнения; исходные файлы не изменены.

Сохранены четыре подтверждённых числовых обозначения моделей: 401, 451, 097 и 080. Остальные 92 заводских артикула оставлены пустыми. Розничные префиксы LM/LOMO не превращены автоматически в заводские номера. У восьми карточек неподтверждённая привязка к автомобильной марке оставлена пустой. Годы, даты, номера выпусков и серии не придуманы; aliases — пустые массивы.

Три цвета автобуса «Сочи» объединены в одну базовую карточку; синий и жёлтый полуприцепы с берёзовыми брёвнами — в одну базовую карточку. Первоначальные цвета и коды сохранены в матрице. Другие документированные исполнения с самостоятельными номерами сохранены раздельно. Временное обозначение источника не является CatalogueItem UUID. У трёх цистерн 006/089/090 подтверждена дополнительная задняя ось и отдельный прицепной ход: публичные названия обозначают автопоезд, а не обычную трёхосную цистерну.

HOLD: 039 — второй штабной автобус с конфликтующим розничным кодом 576; 076 — нет подтверждённого фото конкретной миниатюры 004-02; 062 — не разрешены противоречие масштаба компонента и идентичность двухкоробочного набора; 107 — вместо фото миниатюры показан магазинный placeholder. Это не утверждения, что модели никогда не выпускались. Из текущей партии исключены конная паровая помпа, отдельный насос и две железнодорожные модели. Современные конечные изделия ЛОМО на донорах АИСТ и Элекон сохранены под изготовителем конечной модели.

Эта сверка подтверждает источники и журнал Owner; анонимная проверка публичного каталога выполняется отдельно. Состояние журнала при сверке: `{ledger['state']}`. Полнота всего исторического каталога ЛОМО не заявляется. Чужие фотографии использованы только как фактические свидетельства и не загружались в публичный каталог или генератор.

Исходный архив: `{source['source_archive']['name']}`, SHA-256 `{source['source_archive']['sha256']}`. Утверждённый план: `{sha(W/'publication-plan.json')}`.
'''
(W/'LOMO_AVM_IMPORT_GAP_REPORT.md').write_text(report)
outputnames=['LOMO_AVM_MATCH_MATRIX.csv','LOMO_AVM_HOLD_AND_NO_SECOND_CARD_DECISIONS.csv','LOMO_AVM_IMAGE_DONOR_MATRIX.csv','LOMO_AVM_IMPORT_GAP_REPORT.md']
previous=W/'source-output-validation.json'
if previous.exists():
 historydir=W/'source-output-validation-history';historydir.mkdir(exist_ok=True);target=historydir/(sha(previous)+'.json')
 if not target.exists():shutil.copyfile(previous,target)
validation=dict(schema='LOMO_AVM_SOURCE_OUTPUT_VALIDATION_V1',status='PASS_SOURCE_RELATIONS_AND_ACTUAL_OWNER_LEDGER_ONLY',at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),ledger_sha256=sha(W/'production-mutation-ledger.json'),ledger_state=ledger['state'],effective_plan_sha256=sha(W/'publication-plan.json'),source_archive_sha256=source['source_archive']['sha256'],source_checksums11_pass=True,workbook_sheets7_csv_projections6_pass=True,first_batch_immutable_sha256=sha(W/'publication-plan-batch-01.json'),final_media_scope_sha256=sha(W/'root-final-media-visual-adoption.json'),actual_published_UUIDs=[actual[c]['id'] for c in sorted(actual)],actual_published_count=96,actual_media_count=len(media),unique_original_count=len(originals),image_gaps=96-len(media),source_counts=dict(original111=111,representative_source_records95=95,additional_live_release1=1,colour_observations_no_second_card3=3,alias_or_possible_crosswalk_no_second_card5=5,hold4=4,outside_current_road_scope4=4,historical_families39=39,historical_variants7=7,total_source_context_rows158=158),output_rows=dict(LOMO_AVM_MATCH_MATRIX=158,LOMO_AVM_HOLD_AND_NO_SECOND_CARD_DECISIONS=16,LOMO_AVM_IMAGE_DONOR_MATRIX=96),outputs={n:dict(sha256=sha(W/n),bytes=(W/n).stat().st_size) for n in outputnames},public_verification_is_separate=True,no_full_historical_catalogue_completeness_claim=True,generation_calls=0,production_mutations=False)
previous.write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(status=validation['status'],validation_sha256=sha(previous),actual_count96=96,media=len(media),gaps=96-len(media),source_rows158=158),ensure_ascii=False))
