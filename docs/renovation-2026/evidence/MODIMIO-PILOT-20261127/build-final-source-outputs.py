#!/usr/bin/env python3
"""Read-only proof reconciliation; write four bounded source outputs only after actual NET closeout."""
import csv,datetime,hashlib,io,json,pathlib,re
W=pathlib.Path(__file__).resolve().parent
OUT=['MODIMIO_IMPORT_GAP_REPORT.md','MODIMIO_MATCH_MATRIX.csv','MODIMIO_REISSUE_DECISIONS.csv','MODIMIO_UNIFIED_DATASET_SNAPSHOT.json']
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def req(ok,msg):
 if not ok:raise RuntimeError(msg)
def load(name):return json.loads((W/name).read_text())
def dumps(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
def pin(name):return {'path':name,'sha256':SHA(W/name)}
def csv_bytes(rows,fields):
 s=io.StringIO(newline='');wr=csv.DictWriter(s,fieldnames=fields,lineterminator='\n');wr.writeheader();wr.writerows(rows);return ('\ufeff'+s.getvalue()).encode()
def sanitized(x):
 if isinstance(x,dict):return {k:sanitized(v)for k,v in x.items()}
 if isinstance(x,list):return [sanitized(v)for v in x]
 if isinstance(x,str):
  root=str(W.parent.parent)+'/'
  if x.startswith(root):return x[len(root):]
  return x
 return x
def main():
 req(not any((W/n).exists()for n in OUT+['source-output-validation.json']),'Refuse to overwrite source output or validation')
 net=load('final-public-verification-actual.json');l=load('production-mutation-ledger.json');frozen=load('ledger-for-final-verification.json');cfg=load('final-verifier-binding.json');plan=load('publication-plan-final232.json');src=load('source-review.json');owner=load('owner-final232-readback.json');intake=load('input-integrity.json');struct=load('structural-validation.json')
 req(net['status']=='PASS_PUBLIC_SCOPE','Actual final public PASS required')
 req([net[k]for k in ['published_new_items','actual_media_count','unique_originals','image_gaps','generation_calls']]==[232,5,5,227,0],'Actual final232/5/5/227/0 scope differs')
 req(net['global_public_total']==2791 and net['global_primary_media_references']==1356 and net['old_published_items_preserved']==2559 and net['old_primary_media_references_preserved']==1351,'Actual public preservation counts differ')
 req(net['verification_code_sha256']==SHA(W/'capture_and_verify_public.py'),'Actual NET runner SHA differs')
 req(net['binding_sha256']==SHA(W/'final-verifier-binding.json'),'Actual NET input-binding SHA differs')
 req(l['state']=='COMPLETE_PRODUCTION_PUBLIC_SCOPE_VERIFIED','Root COMPLETE closeout required')
 req(l['final_public_verification']=={'path':'final-public-verification-actual.json','sha256':SHA(W/'final-public-verification-actual.json'),'verification_code_sha256':net['verification_code_sha256']},'Root closeout must bind exact actual NET path/bytes/code')
 req(cfg['status']=='SEALED_ACTUAL_FINAL_INPUTS' and cfg['media_count']==cfg['native_count']==5 and cfg['generation_calls']==0,'Final actual bindings differ')
 for name,expected in cfg['pin_sha256'].items():req(SHA(W/name)==expected,'Actual frozen input changed: '+name)
 req(cfg['pin_sha256']['ledger-for-final-verification.json']==SHA(W/'ledger-for-final-verification.json'),'Frozen ledger pin differs')
 req(cfg['pin_sha256']['owner-final232-readback.json']==SHA(W/'owner-final232-readback.json'),'Owner final pin differs')
 req(cfg['pin_sha256']['publication-plan-final232.json']==SHA(W/'publication-plan-final232.json')=='81cfb4a5bf5dd6537732056381270de30e674c9058dc7cca1618eadbc709f418','Effective sealed plan differs')
 req(l['new_items']==frozen['new_items'] and l['media']==frozen['media'] and l['generation_calls']==frozen['generation_calls']==0,'Actual closeout item/media scope changed since final NET')
 req(SHA(W/'source-review.json')=='8f4e524c24920bfee256423337a33f0f8f291be5b0b2c1868c146ca6e08dcb4d','Reviewed source facts changed')
 req(intake['status']=='PASS' and intake['members']==13 and len(intake['validated_hashes'])==12 and intake['archive_scripts_executed']is False,'Source archive intake differs')
 P=W/'research-input/MODIMIO_RESEARCH_2026-11-18'
 for p in intake['validated_hashes']:req(SHA(P/p['file'])==p['sha256'],'Original source member changed: '+p['file'])
 req(struct['status']=='PASS_STRUCTURAL_ONLY_LIVE_RELEASE_IDENTITY_REVIEW_REQUIRED' and struct['archive_scripts_executed']is False,'Structural source validation not established')
 raw=list(csv.DictReader((P/'MODIMIO_MAIN_ISSUES_235.csv').open(encoding='utf-8-sig')));raw_re=list(csv.DictReader((P/'MODIMIO_REISSUES_11_CANDIDATES.csv').open(encoding='utf-8-sig')))
 req(len(raw)==len(src['rows'])==235 and len(raw_re)==len(src['reissues'])==11,'Original235+11 coverage differs')
 raw_by={r['issue_key']:r for r in raw};req(all(r['source_raw']==raw_by[r['source_issue_key']]for r in src['rows']),'Raw235 source fields changed')
 req(all(r['raw_source_row']==b for r,b in zip(src['reissues'],raw_re)),'Raw11 reissue fields changed')
 req({r['source_issue_key']for r in src['rows']if r['disposition']=='HOLD_ANNOUNCED_NOT_RELEASED'}=={'LG129','NA086','SNA020'},'Future issue holds differ')
 req(all(r['proposed_action']=='HOLD_ADDITIONAL_BASE_ITEM'for r in src['reissues']),'Unexpected reissue publication expansion')
 ids={r['candidate_id']:r['id']for r in l['new_items']};items={r['candidate_id']:r for r in plan['items']};req(len(ids)==len(items)==232 and set(ids)==set(items)and len(set(ids.values()))==232,'Actual232 mapping differs')
 req(owner['actual_browser_authenticated_GET']is True and owner['exact_fields_checked']==232 and owner['mismatches']==[]and set(owner['UUIDs'])==set(ids.values()),'Actual complete Owner232 witness required')
 fields=owner['checked_fields'];req(len(fields)==19,'Owner19 field list required');vec=sorted([[ids[c]]+[r['catalogue_fields'][k]for k in fields]for c,r in items.items()],key=lambda r:r[0]);ph=hashlib.sha256(json.dumps(vec,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();req(ph==owner['actual_owner_projection_sha256']==owner['expected_exact_sealed_plan_projection_sha256']==net['owner19_projection_sha256'],'Owner19 actual/expected projection differs')
 mp=load(cfg['media_plan_filename']);req(len(mp['items'])==len(l['media'])==5,'Final five-media scope differs');approved={r['candidate_id']:r for r in mp['items']};req(set(approved)==set(l['media']),'Media approved/actual keys differ')
 for c,p in approved.items():
  a=l['media'][c];req(a['target_item_id']==p['target_actual_uuid']==ids[c] and a['original_sha256']==p['source_original_sha256'] and a['state']=='published'and a['actual_owner_original_sha_witness']is True,'Actual media target/original witness differs')
  req(p['content_kind']=='prototype_illustration'and p['prototype_granularity']=='base_vehicle'and p['rights_basis']=='generated'and p['new_generation_allowed']is False,'Image content/rights/permission differs')
 req(len({r['original_sha256']for r in l['media'].values()})==5,'Five unchanged originals required')
 req(sum(r['catalogue_fields']['article_number']is not None for r in items.values())==16,'Verified16article scope differs')
 facts={r['candidate_id']:r for r in src['rows']};photos={};photo_input_pins=[]
 for name,classification in [('official-physical-first-photo-index.json','PUBLISHER_FIRST_IMAGE_UNCLASSIFIED_MAY_BE_MAGAZINE_COVER_NOT_BODY_PROOF'),('official-model-photo-index.json','PUBLISHER_SECOND_OBSERVED_IMAGE_BODY_CLASSIFICATION_REQUIRES_VISUAL_REVIEW')]:
  p=W/name
  if p.exists():
   photo_input_pins.append(pin(name))
   for r in load(name)['rows']:
    if r.get('path')and r.get('sha256'):
     req(SHA(W/r['path'])==r['sha256'],'Factual photo original SHA differs')
     photos.setdefault(r['issue_key'],[]).append({k:r.get(k)for k in ['observed_photo_url','path','sha256','bytes','dimensions','format']}|{'evidence_role':classification,'no_pixel_publication_or_generator_input':True})
 for r in load('focused-photos-facts-only/photo-receipts.json'):
  if r['key'].startswith('NA079'):
   req(SHA(W/r['path'])==r['sha256'],'NA079 factual photo SHA differs');photos.setdefault('NA079',[]).append({'observed_photo_url':r['url'],'path':r['path'],'sha256':r['sha256'],'dimensions':[r['width'],r['height']],'evidence_role':'PERSONALLY_VIEWED_RETAIL_FINISHED_MINIATURE','no_pixel_publication_or_generator_input':True})
 cards=[]
 for c,r in items.items():
  s=facts[c];a=l['media'].get(c);card=dict(candidate_id=c,actual_uuid=ids[c],source_issue_key=r['source_issue_key'],catalogue_fields=r['catalogue_fields'],factual_evidence=s['current_sources'],physical_release_facts=r['physical_release_facts'],observed_official_photo_URL_metadata=r['official_observed_photo_references'],factual_photo_metadata=photos.get(r['source_issue_key'],[]),factual_photo_coverage_limit='Schedule/product identity proof is separate from per-photo body/packaging QA; some primary images are journal covers.',actual_media=None)
  if a:card['actual_media']={k:a[k]for k in ['media_id','original_sha256','selection_fingerprint','publication_fingerprint','state']}|{'source_item_id':approved[c]['source_item_id'],'source_media_id':approved[c]['source_media_id'],'content_kind':'prototype_illustration','prototype_granularity':'base_vehicle','native_transforms':[],'reuse_scope_evidence':{k:approved[c][k]for k in ['physical_QA_ru','scope_limits_ru','root_review_ru','alt_text','source_description']if k in approved[c]}}
  cards.append(card)
 match=[]
 for s in src['rows']:
  c=s['candidate_id'];r=items.get(c);a=l['media'].get(c);match.append(dict(source_issue_key=s['source_issue_key'],source_candidate_id=c,series_namespace=s['series_namespace'],issue_number=s['issue_number'],raw_name=s['source_raw']['name_from_prior_register'],action='PUBLISHED_VERIFIED'if r else'HOLD_ANNOUNCED',actual_uuid=ids.get(c)or'',name_ru=r['catalogue_fields']['display_name_ru']if r else'',name_en=r['catalogue_fields']['display_name_en']if r else'',article_number=(r['catalogue_fields']['article_number']or'')if r else'',expected_code_raw_not_factory=s['article_expected_pattern_raw_not_verified'],release_date=(r['catalogue_fields']['release_date']or'')if r else'',release_date_semantics=s['proposed_release_date_semantics']or'',official_web_sale_date=s['official_web_sale_date']or'',official_kiosk_sale_date=s['official_kiosk_sale_date']or'',actual_media_id=a['media_id']if a else'',actual_original_sha256=a['original_sha256']if a else'',source_urls=' | '.join(dict.fromkeys(p['url']for p in s['current_sources']if p.get('url')))))
 reissues=[]
 for s in src['reissues']:
  base=next(r for r in src['rows']if r['source_issue_key']==s['base_issue_key']);reissues.append(dict(observation_namespace='MODIMIO-REISSUE-OBSERVATION',observation_id=s['candidate_id'],base_issue_key=s['base_issue_key'],related_actual_base_uuid=ids[base['candidate_id']],action='HOLD_ADDITIONAL_BASE_ITEM',raw_merchant_codes=s['raw_source_row']['seller_claimed_codes'],factory_article='',created_additional_item=False,source_url=s['raw_source_row']['seller_source_url'],reason=('Current main-host product and actual miniature photo found; number49/50 conflict remains, no separate factory model-number proof. See preserved transport chronology/addendum.'if s['candidate_id']=='RE-007'else s['reason'])))
 req(len(match)==235 and len(reissues)==11 and len(cards)==232,'Source output row coverage differs')
 snapshot=dict(schema='MODIMIO_UNIFIED_SOURCE_SNAPSHOT_V1',status='VERIFIED_ACTUAL_PUBLIC_SCOPE',asof_local_date='2026-11-27',counts={'numbered_source_rows':235,'reissue_observations':11,'source_observations':246,'published_cards':232,'announced_holds':3,'held_additional_reissue_items':11,'actual_media_bindings':5,'distinct_original_PNGs':5,'image_gaps':227,'verified_articles':16,'null_articles':216,'generation_calls':0},input_proof_pins=[pin(n)for n in ['source-review.json','reissue-current-final-addendum.json','publication-plan-final232.json','owner-final232-readback.json','ledger-for-final-verification.json','production-mutation-ledger.json','final-verifier-binding.json','final-public-verification-actual.json']]+photo_input_pins,cards=cards,numbered_source_observations=src['rows'],reissue_observations=src['reissues'],reissue_later_current_addendum=load('reissue-current-final-addendum.json'),series_actual_bindings=load('series-actual-publication.json')['series'],no_foreign_photo_pixels=True,no_new_generation=True,scope_limit='Complete only for the235numbered rows and11providedreissueobservations. Does not assert allMODIMIOhistoricalvariants or exhaustive cross-product native media suitability. Raw source IDs/expected pattern codes are not factory article assignments.')
 report='''# MODIMIO: результат сверки и публикации\n\nПроверено и опубликовано 232 карточки: 128 выпусков «Легендарных грузовиков СССР», 85 основных выпусков «Наших автобусов» и 19 автобусных спецвыпусков. Для спецвыпусков создана отдельная серия с собственной нумерацией. Все 19 полей каждой карточки сверены в Owner; независимая публичная проверка RU/EN прошла.\n\nУчтены все 235 номерных строк исходного пакета и 11 отдельных наблюдений о переизданиях — всего 246 наблюдений. Три анонса не публиковались: АГВ-3М № 129, ЯА-2 № 86 и спецвыпуск № 20 КАвЗ-32784. В текущих графиках дата сайта перенесена на 9 декабря 2026 года, примерная дата киосков — на 15 декабря. Архивные даты сохранены как прежние наблюдения.\n\nПо 11 переизданиям дополнительные карточки не создавались. Торговые суффиксы, другая окраска или печать сами по себе не подтверждают отдельный заводской номер модели. Для ЛАЗ-697Н найден действующий товар на основном домене продавца и фотография готовой миниатюры, однако расхождение № 49/50 в тексте осталось. Первоначальная ошибка сертификата другого домена сохранена в истории проверки.\n\nУ 16 карточек артикулы дословно подтверждены индивидуальными страницами издателя; у остальных 216 они оставлены пустыми. Дата выпуска означает начало продаж на сайте издателя. Только для КрАЗ-6446 № 86 и Икаруса-250.59 № 18 использована подтверждённая дата киосков; обе разновидности дат сохранены отдельно. У Волжанина-6270 № 79 дата и артикул пустые: готовая миниатюра и выпуск подтверждены независимыми источниками, официальный график этот номер пропускает. Ошибочные перекрёстные поля марки в двух товарах издателя не перенесены автоматически.\n\nОпубликованы 5 существующих собственных иллюстраций прототипов из 5 неизменённых PNG-оригиналов. Они обозначены как изображения базового автомобиля: точная окраска и мелкие детали миниатюры не обещаются. Ещё 227 карточек остаются без изображения. Новая генерация не выполнялась. Сторонние фотографии и обложки используются только как источники фактов и не загружаются в каталог как иллюстрации.\n\nПубличная сверка подтвердила 2791 карточку, из которых 1356 имеют основное изображение. Все прежние 2559 карточек, их поля RU/EN и привязки медиа сохранены. Это проверка конкретного реестра, а не заявление о полноте всей истории MODIMIO или всех вариантов окраски.\n'''
 payload={OUT[0]:report.encode(),OUT[1]:csv_bytes(match,list(match[0])),OUT[2]:csv_bytes(reissues,list(reissues[0])),OUT[3]:dumps(sanitized(snapshot))}
 privacy=re.compile(r'/Users/|[?&](?:x-amz-[^=&#\s]+|x-goog-[^=&#\s]+|token|signature|authorization|access_token)=',re.I)
 for name,b in payload.items():
  t=b.decode('utf-8-sig');req('\r'not in t,'Output must use LF');req(not privacy.search(t),'Private path/signed grant in output '+name);req(not re.search(r'data:image/|BEGIN [A-Z ]*PRIVATE KEY',t),'Unexpected binary/secret in output')
 outputs=[]
 for name,b in payload.items():(W/name).write_bytes(b);outputs.append({'path':name,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)})
 validation=dict(schema='MODIMIO_SOURCE_OUTPUT_VALIDATION_V1',status='PASS_ACTUAL_PUBLIC_SCOPE_SOURCE235_REISSUE11_CARDS232_MEDIA5',at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),builder_sha256=SHA(pathlib.Path(__file__)),final_net=pin('final-public-verification-actual.json'),complete_ledger=pin('production-mutation-ledger.json'),frozen_ledger=pin('ledger-for-final-verification.json'),owner=pin('owner-final232-readback.json'),counts=snapshot['counts'],output_rows={'match_matrix':235,'reissue_decisions':11,'snapshot_cards':232,'snapshot_numbered_observations':235,'snapshot_reissue_observations':11},privacy_scan_pass=True,utf8_LF_pass=True,csv_UTF8_BOM=True,foreign_binary_copied=False,global_census_copied=False,outputs=outputs)
 (W/'source-output-validation.json').write_bytes(dumps(validation));print(json.dumps({'status':validation['status'],'outputs':outputs,'validation_sha256':SHA(W/'source-output-validation.json')},ensure_ascii=False))
if __name__=='__main__':main()
