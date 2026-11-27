#!/usr/bin/env python3
"""MODIMIO final anonymous capture. No HTTP until reviewed actual bindings exist."""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from io import BytesIO
from pathlib import Path
from PIL import Image
W=Path(__file__).resolve().parent
FINAL_BINDING_SHA256='213454f99a6522f27c22e7fa7c15a3e5099d794579d20a2a6b169aaa8a3e4793'
ADAPTER_REVIEWED=True
sha=lambda b:hashlib.sha256(b).hexdigest()
now=lambda:datetime.now(timezone.utc).isoformat()
def load_guard():
    path=W/'verify_public_result.py'
    if sha(path.read_bytes())!='6522198997b2f9ae77e404298d729c104d9f22ca5e76609f9fef88e8f05823cd':raise RuntimeError('Reviewed pure guard framework changed')
    spec=importlib.util.spec_from_file_location('modimio_reviewed_guards',path);v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v);return v
def local_inputs():
    v=load_guard();v.require(ADAPTER_REVIEWED is True and isinstance(FINAL_BINDING_SHA256,str),'Actual final adapter/binding not reviewed; no HTTP permitted')
    binding_raw=(W/'final-verifier-binding.json').read_bytes();v.require(sha(binding_raw)==FINAL_BINDING_SHA256,'Final bindings changed')
    cfg=json.loads(binding_raw);v.require(cfg['status']=='SEALED_ACTUAL_FINAL_INPUTS','Actual final bindings unsealed')
    pins=cfg['pin_sha256'];docs={}
    for name,expected_sha in pins.items():
        raw=(W/name).read_bytes();v.require(sha(raw)==expected_sha,'Frozen input changed: '+name)
        if name.endswith('.json'):docs[name]=json.loads(raw)
    required={'preflight-public-catalogue.json','preflight-old-series-ru-en.json','source-review.json','series-actual-publication.json','owner-final232-readback.json','ledger-for-final-verification.json','publication-plan-final232.json','logo-independent-expected-body.json','logo-actual-owner-activation.json','logo-actual-public-ru-en.json'}
    v.require(required<=set(docs),'Missing required actual proof pins')
    b=docs['preflight-public-catalogue.json'];plan=docs['publication-plan-final232.json'];review=docs['source-review.json'];series=docs['series-actual-publication.json']['series'];ledger=docs['ledger-for-final-verification.json'];owner=docs['owner-final232-readback.json']
    v.require(b['total']==2559 and b['primary_media_reference_count']==1351 and len(b['brands'])==50 and len(b['scales'])==1,'Frozen baseline counts differ')
    v.require(pins['preflight-public-catalogue.json']==v.BASELINE_SHA256 and pins['source-review.json']==v.SOURCE_REVIEW_SHA256 and pins['series-actual-publication.json']==v.SERIES_OWNER_SHA256 and pins['preflight-old-series-ru-en.json']==v.OLD_SERIES_SHA256,'Framework fixed source pins differ')
    for name,pin in plan['input_sha256'].items():v.require(sha((W/name).read_bytes())==pin,'Sealed source-plan dependency changed: '+name)
    archive=Path.home()/'Desktop/Каталог/Новые датасеты с лого/Датасеты по производителям/MODIMIO_VERIFIED_RESEARCH_2026-11-18.zip'
    v.require(sha(archive.read_bytes())=='be2d1a1ab3791efc7c61af52be5f235ce2d94c2150a3d4265023098fd97ce3f2','Original input archive changed')
    expected=v.source_scope(plan,review,series,b);mapping=v.actual_card_scope(ledger,expected);owner_hash=v.owner_scope(owner,expected,mapping)
    v.require(ledger['full_publication_plan']=={'file':'publication-plan-final232.json','sha256':pins['publication-plan-final232.json'],'count':232},'Ledger effective source plan differs')
    v.require((W/'production-mutation-ledger.json').read_bytes()==(W/'ledger-for-final-verification.json').read_bytes(),'Current prefinal ledger is not frozen ledger')
    batch_ids=[]
    for batch_ref in ledger['publication_batches']:
        raw=(W/batch_ref['filename']).read_bytes();v.require(sha(raw)==batch_ref['sha256'],'Executed batch changed');batch=json.loads(raw)
        v.require(batch['full_plan_sha256']==pins['publication-plan-final232.json'] and len(batch['items'])==batch_ref['count'],'Executed batch binding differs')
        for row in batch['items']:v.require(row['catalogue_fields']==expected[row['candidate_id']]['catalogue_fields'],'Executed fields differ from complete plan');batch_ids.append(row['candidate_id'])
    v.require(len(batch_ids)==len(set(batch_ids))==232 and set(batch_ids)==set(expected),'Executed batch partition incomplete/overlapping')
    media_plan=docs[cfg['media_plan_filename']];approved=media_plan['items'];actual=ledger['media'];gaps=v.media_scope(approved,actual,mapping,b)
    v.require(len(approved)==cfg['media_count'] and len({p['source_original_sha256'] for p in approved})==cfg['native_count'],'Final media/original counts differ')
    v.require(media_plan['status'].startswith('SEALED_') and media_plan['full_publication_plan_sha256']==pins['publication-plan-final232.json'],'Final media scope not bound')
    for p in approved:
        path=Path(p['source_original_path']);path=path if path.is_absolute() else W.parent.parent/path;raw=path.read_bytes()
        v.require(sha(raw)==p['source_original_sha256'],'Exact retained native bytes differ')
        with Image.open(BytesIO(raw)) as im:
            im.load();v.require(im.format=='PNG' and im.size==(1536,1024) and im.convert('RGBA').getchannel('A').getextrema()==(255,255) and not im.getexif() and not im.info.get('xmp') and not im.info.get('XML:com.adobe.xmp'),'Native illustration technical contract differs')
        v.require(p['root_adopted'] is True and p['native_lineage'],'Root physical review and original donor lineage required')
        for proof in p['native_lineage']:
            proofpath=Path(proof['file']);proofpath=proofpath if proofpath.is_absolute() else W.parent.parent/proofpath;proofraw=proofpath.read_bytes();v.require(sha(proofraw)==proof['file_sha256'],'Historical donor witness file changed');obj=json.loads(proofraw)
            for part in proof['pointer'].strip('/').split('/'):
                part=part.replace('~1','/').replace('~0','~');obj=obj[int(part)] if isinstance(obj,list) else obj[part]
            v.require(all(k in obj and obj[k]==value for k,value in proof['fields'].items()),'Historical donor witness pointer/fields changed')
            evidence=proof['fields'];v.require(p['source_original_sha256'] in [evidence.get(k) for k in ('sha256','original_sha256','master_sha256')] and p['source_media_id'] in [evidence.get(k) for k in ('id','media_id','published_event_media_id')],'Historical donor SHA/media identity not established')
    v.require(cfg['generation_calls']==ledger['generation_calls']==0,'New generation not authorized')
    return v,cfg,docs,expected,mapping,gaps,owner_hash
def assert_public_card(v,row,f,locale):
    v.require(row['name']==f['display_name_'+locale] and row['manufacturer']['id']==v.MAKER,'New public locale/name/maker differs')
    for k in ('article_number','issue_number','prototype_model','colour_name','prototype_production_years','release_date','aliases'):v.require(k in row and row[k]==f[k],'New public field differs: '+k)
    for key in ('brand','scale','series'):v.require((row[key]['id'] if row[key] else None)==f[key+'_id'],'New public lookup differs: '+key)
def verify(output):
    code_sha=sha(Path(__file__).read_bytes());v,cfg,docs,expected,mapping,gaps,owner_hash=local_inputs();h=v.reviewed_public_helpers();started=now();receipts=[];b=docs['preflight-public-catalogue.json'];ledger=docs['ledger-for-final-verification.json'];mp=docs[cfg['media_plan_filename']];approved={p['candidate_id']:p for p in mp['items']};old_series=docs['preflight-old-series-ru-en.json'];sid={r['key']:r['id'] for r in docs['series-actual-publication.json']['series']};series_by_id={r['id']:r for r in docs['series-actual-publication.json']['series']};new_checks=[];global_rows={};maker_checks=[];series_checks=[];logo_checks=[]
    for locale in ('ru','en'):
        rows,rs=h.paged('/items',locale=locale);receipts+=rs;projections=[h.item_projection(r) for r in rows];v.preserve_old_items(b,projections,mapping.values(),locale);global_rows[locale]=sorted(projections,key=lambda r:r['id']);byid={r['id']:r for r in rows}
        v.require(len(rows)==2791 and sum(r['primary_image'] is not None for r in rows)==1351+cfg['media_count'],'Global public counts differ')
        for c,uid in mapping.items():
            f=expected[c]['catalogue_fields'];row=byid[uid];assert_public_card(v,row,f,locale);actual=ledger['media'].get(c);v.require((row['primary_image']['media_id'] if row['primary_image'] else None)==(actual['media_id'] if actual else None),'Actual new primary binding/gap differs')
        sr,rs=h.paged('/series',locale=locale);receipts+=rs;v.preserve_old_series(old_series['series_'+locale],sr,sid.values());v.require(len(sr)==13,'Public series count differs')
        for row in sr:
            if row['id'] not in series_by_id:continue
            f=series_by_id[row['id']];pr=v.series_projection(row)
            v.require(pr['manufacturer_id']==v.MAKER and pr['name']==f['display_name_'+locale] and pr['display_name']==f['display_name_'+locale] and pr['description']==f['description_'+locale],'New series identity/localized copy differs')
            for k in ('release_state','catalogue_completeness','expected_item_count','release_start','release_end','release_date_precision'):v.require(pr[k]==f[k],'New series public metadata differs: '+k)
            v.require(pr['public_logo_present'] is False,'Unexpected new series logo')
            detail,rec=h.get_json('/series/'+row['id'],locale=locale);receipts.append(rec);count=sum(x['series_id']==row['id'] for x in [i['catalogue_fields'] for i in expected.values()]);v.require(detail['item_count']==count,'New authoritative series item count differs');series_checks.append({'locale':locale,'id':row['id'],'item_count':count,'public_projection':pr})
        for old in b['manufacturer_details_ru_en']:
            if old['locale']!=locale:continue
            uid=old['manufacturer']['id'];detail,rec=h.get_json('/manufacturers/'+uid,locale=locale);receipts.append(rec);pr=h.maker_projection(detail['manufacturer']);v.require(pr==old['manufacturer'] and detail['item_count']==old['item_count'],'Old manufacturer metadata/count changed');maker_checks.append({'locale':locale,'manufacturer_id':uid,'public_projection':pr,'item_count':detail['item_count']})
        detail,rec=h.get_json('/manufacturers/'+v.MAKER,locale=locale);receipts.append(rec);maker=detail['manufacturer'];pr=h.maker_projection(maker)
        v.require(pr['name']=='MODIMIO' and pr['display_name']=='MODIMIO' and pr['description']==cfg['manufacturer_fields']['description_'+locale] and pr['public_logo_present'] is True and pr['is_catalogue_placeholder'] is False and detail['item_count']==232 and len(detail['series'])==3 and {s['id'] for s in detail['series']}==set(sid.values()),'New manufacturer public metadata/count/logo differs');maker_checks.append({'locale':locale,'manufacturer_id':v.MAKER,'public_projection':pr,'item_count':232})
        lb,lr=h.fetch_bytes(maker['logo_url'],label='MODIMIO logo',locale=locale);v.require(sha(lb)=='a6c9e0726d744be00cab49d1747a18ed965a7a4c0652684650e747f7952ec61e' and len(lb)==40854,'Actual shared logo body differs from independent native-derived expectation')
        with Image.open(BytesIO(lb)) as im:im.load();v.require(im.format=='WEBP' and im.size==(960,622) and not im.getexif(),'Public logo decode/size differs')
        logo_checks.append({'locale':locale,'sha256':sha(lb),'bytes':len(lb),'dimensions':[960,622],'decoded':True});receipts.append(lr)
    # Details are checked per locale; transient image grants are used immediately and never serialized.
    def check_one(pair):
        locale,c=pair;uid=mapping[c];f=expected[c]['catalogue_fields'];row,rec=h.get_json('/items/'+uid,locale=locale);outrec=[rec];assert_public_card(v,row,f,locale);v.require(row['id']==uid,'New detail UUID differs');img=row['primary_image'];actual=ledger['media'].get(c)
        current=h.item_projection(row);gallery=next(x for x in global_rows[locale] if x['id']==uid)
        v.require({k:a for k,a in current.items() if k!='primary_image'}=={k:a for k,a in gallery.items() if k!='primary_image'},'New detail/list stable fields changed')
        if not actual:v.require(img is None,'Unexpected detail primary image on queued gap');return {'locale':locale,'candidate_id':c,'id':uid,'primary_image_present':False},outrec
        v.require(img is not None and img['media_id']==actual['media_id'] and (img['width'],img['height'])==(1536,1024),'Detail primary imageUUID/dimensions differ')
        v.require(img['content_kind']=='prototype_illustration' and img['prototype_granularity']=='base_vehicle','Public image content labels differ')
        derivatives={}
        # Body decode in both contexts in RU. EN checks its independent detail metadata/UUID.
        if locale=='ru':
            gallery,gr=h.get_json('/items',locale='ru',params={'q':f['article_number'] or f['display_name_ru'],'manufacturer_id':v.MAKER,'page':1,'page_size':100});outrec.append(gr);matched=[r for r in gallery['items']if r['id']==uid];v.require(len(matched)==1 and matched[0]['primary_image']['media_id']==actual['media_id'],'Fresh gallery JIT binding differs')
            derivatives['gallery']=h.inspect_image(matched[0]['primary_image']['url'],label='MODIMIO gallery '+c,expected_dimensions=(960,640));derivatives['detail']=h.inspect_image(img['url'],label='MODIMIO detail '+c,expected_dimensions=(1536,1024));outrec+=list(derivatives.values())
        return {'locale':locale,'candidate_id':c,'id':uid,'primary_image_present':True,'media_id':actual['media_id'],'derivatives':derivatives},outrec
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result,rs in pool.map(check_one,[(loc,c) for loc in ('ru','en') for c in mapping]):new_checks.append(result);receipts+=rs
    brands,rs=h.paged('/brands');receipts+=rs;scales,rs=h.paged('/scales');receipts+=rs;generic,rs=h.paged('/manufacturers');receipts+=rs
    v.require(sorted(brands,key=lambda r:r['id'])==sorted(b['brands'],key=lambda r:r['id']) and sorted(scales,key=lambda r:r['id'])==sorted(b['scales'],key=lambda r:r['id']),'Brand/scale lookups changed')
    v.require({r['id']for r in generic}=={r['id']for r in b['generic_manufacturer_listing']}|{v.MAKER},'Unexpected public maker inventory change')
    # Recheck all local pins/code after network reads, while the ledger is still frozen.
    local_inputs();v.code_guard(code_sha,sha(Path(__file__).read_bytes()))
    result={'schema':'MODIMIO_ACTUAL_PUBLIC_VERIFICATION_V1','status':'PASS_PUBLIC_SCOPE','started_at_utc':started,'completed_at_utc':now(),'verification_code_sha256':code_sha,'binding_sha256':FINAL_BINDING_SHA256,'published_new_items':232,'actual_media_count':cfg['media_count'],'unique_originals':cfg['native_count'],'image_gaps':len(gaps),'generation_calls':0,'owner19_projection_sha256':owner_hash,'old_published_items_preserved':2559,'old_primary_media_references_preserved':1351,'global_public_total':2791,'global_primary_media_references':1351+cfg['media_count'],'new_item_checks':new_checks,'series_checks':series_checks,'maker_checks':maker_checks,'logo_checks':logo_checks,'global_public_census':{'items':global_rows['en'],'items_ru':global_rows['ru'],'total':2791,'primary_media_reference_count':1351+cfg['media_count']},'signed_urls_persisted':False,'authenticated_HTTP_used':False,'is_atomic_database_backup':False,'scope_limit':'Public paginated RU/EN preservation plus separately pinned actual Owner19/native-original witnesses; no private database backup or exhaustive cross-product media audit.','request_receipts':receipts}
    v.require(not output.exists(),'Refuse to overwrite final capture');output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');return {k:result[k] for k in ('status','published_new_items','actual_media_count','unique_originals','image_gaps','generation_calls','old_published_items_preserved','global_public_total','verification_code_sha256')}
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();print(json.dumps(verify(args.output),ensure_ascii=False))
