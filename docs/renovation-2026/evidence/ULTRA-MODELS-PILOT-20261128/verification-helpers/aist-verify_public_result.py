#!/usr/bin/env python3
"""AIST anonymous final verifier: source188, accepted11 native originals.

GET-only public capture; complete actual Owner/ledger pins must be bound and
independently reviewed before HTTP. Superseded194/old03 remain archival inputs.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,re,zipfile
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime,timezone
from io import BytesIO
from pathlib import Path,PurePosixPath
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from PIL import Image
WORK=Path(__file__).resolve().parent
REPO=WORK.parent.parent
API='https://omaverstas.com/api/v1/catalogue'
AIST='836e1ee5-7942-44e9-b348-dfece17459c9'
BASELINE_SHA256='ca4a29f47c407b3f1dca9fb00ca98465937c8a15ee80368fb310945c96a8e742'
ARCHIVE_SHA256='2a9bdd4f924a0e8048f2c620371864dde33b837507fa9221c0d2c626ad7fc900'
ARCHIVE_PATH=Path.home() / 'Desktop/Каталог/Новые датасеты с лого/Датасеты по производителям/AIST_OMA_VERSTAS_RESEARCH_2026-11-20.zip'
NAMES_ARCHIVE_SHA256='70b438661a323fbebcd29a16e620008da552752102b364522ebba120b4cd5af2'
FINAL_INPUTS_BOUND=True
FINAL_ADAPTERS_REVIEWED=True
LEDGER_SHA256='f0471cddfeef2eb787436b378f5441dad197e9f9563c28703cd9666f1ce831cc'
FINAL_OWNER_FILENAME='owner-final188-readback.json'
FINAL_OWNER_SHA256='3ee4dc80f1b3b600f4d825e93fabc37ba95745979bec97fddd3631cb34e9bad0'
FINAL_APPROVED_ITEM_COUNT=188
FINAL_MEDIA_COUNT=11
FINAL_MASTER_COUNT=11
EFFECTIVE_PLAN_FILENAME='publication-plan-final188.json'
EFFECTIVE_PLAN_SHA256='53543febdd6c088b449cc6eb9cff4673bcb47636c63543f47e8f947d68ff86ce'
SCOPE_ADOPTION_FILENAME='root-final188-scope-adoption.json'
SCOPE_ADOPTION_SHA256='bfcc8cf6ac3e570b3f0d40d38ac01faf5008a9268d4cc4028788a268fab78d4f'
FINAL_MEDIA_PLAN_FILENAME='media-plan-final11.json'
FINAL_MEDIA_PLAN_SHA256='7ac475e65c94eba8ab4ce1ec706298531893fd564b5bea36de94c858c331860b'
LOGO_NATIVE_SHA256='f67c1408643be83e7db1fc92d84100032f7276df136d933dfb23a6a53d86e935'
LOGO_BODY_SHA256='10b5da31f3ba6e82a094a4b0172eed775648d07387c1e423786b568e339fa039'
LOGO_EXPECTED_PROOF_SHA256='0fbfca6a5a3423fb2a7e100f85dba10dae72e970591b2ed8ea743ccccc6cd393'
LOGO_ACTUAL_PROOF_SHA256='0d2a3841f1f6658d2fbd86729f2eb74bf31ce095a3ddf74d192a091cadee0d18'
PROCESSOR_SHA256='ad8d0151505cec8e5023dcee28c3ec1c77e544ea958d0413e998ffc86772cb44'
MAX_RESPONSE_BYTES=20*1024**2
LOCALES=('ru','en')
OWNER_FIELDS=('manufacturer_id','name','display_name_ru','display_name_en','description_ru','description_en','brand_id','scale_id','series_id','article_number','issue_number','prototype_model','colour_name','prototype_production_years','prototype_production_years_source','release_date','aliases','display_order','editorial_state')
SEALED_BATCHES={'publication-plan-batch-01.json': {'sha256': '824abcecaddac48e980465eb55c5159bd861593d73e28237e934fdacbaaeccdb', 'count': 12, 'batch': 1}, 'publication-plan-batch-02.json': {'sha256': '589f009e91dca55a7b6d5f424bc852f9d519913281c8f443d2c5f53b5b5f3775', 'count': 80, 'batch': 2}, 'publication-plan-batch-03-v2.json': {'sha256': 'de1895520d0917444ad3f87e851b2107a4f674671383ef7424eb1396b8848462', 'count': 91, 'batch': 3}, 'publication-plan-batch-04.json': {'sha256': '60a9872411f0351206fc351cdef354d98f1d49a37f945ad0f2f98c835566fdce', 'count': 5, 'batch': 4}}
FIXED_PROOFS={'safe-intake.json': '4f3a577e95511b468f2566a0e82ca66377d6c675d02bd368fbc358e7dfa0d881', 'source-relational-xlsx-validation.json': 'd75602a92c62cf33376c186909617f8d30af5d2a979965121b305e93c692c50b', 'manufacturer-plan.json': '75ec36ded8b1046f8797c23b6b115c54b0f30ce70cf6b9f6c016b0e26a72992c', 'own-logos-and-names-preflight.json': 'b3bf77651b5ed2e51c307b0918e008a80b0ebcc7b2df3cdbb50739498e2ff297', 'owner-first12-readback.json': 'd3e62fbc580bf505ae70166e07cc81c1979056d98b0d699f581a9326e9420aa0', 'owner-batch04-readback.json': 'd6f4c7b69d2dc526ffe7f70d4c729468cbef684dbdbe83ac16c6f267e5b4f575', 'source240-identity-crosswalk.json': 'd1cc9470646c5cb2c64da0623b190af0f3f45be18d3cdc5a6f4019d462792760', 'source245-observation-coverage.json': '613a29e43581d60983a1fbdbdbd1c23942d4b1568c45c1b631777449fc0fcb75', 'root-independent240-245-crosswalk-check.json': 'f2a8c4da6a09165d8aca89b27528caf849497456bf8e61ed74a4e5908a9625df'}


class VerificationFailure(RuntimeError):
    pass

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, label):
    if not condition:
        raise VerificationFailure(label)

def field(obj, key, label):
    require(isinstance(obj, dict) and key in obj, label + ": missing actual field " + key)
    return obj[key]

def read_json(name):
    raw = (WORK / name).read_bytes()
    return json.loads(raw), digest(raw)

def fetch_bytes(url, *, label, locale="en"):
    require(urlsplit(url).scheme == "https", label + ": HTTPS required")
    request = Request(url, method="GET", headers={
        "Accept": "application/json,image/webp;q=0.9,*/*;q=0.5",
        "X-OMA-Locale": locale, "Cache-Control": "no-cache",
        "User-Agent": "OMA-Authorized-Anonymous-AIST-Final-Readback/1.0",
    })
    try:
        with urlopen(request, timeout=30) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
            status = response.status
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
    except HTTPError as error:
        raise VerificationFailure(label + ": HTTP " + str(error.code)) from None
    except (URLError, TimeoutError, OSError):
        raise VerificationFailure(label + ": transport failure (URL omitted)") from None
    require(status == 200, label + ": expected HTTP 200")
    require(len(body) <= MAX_RESPONSE_BYTES, label + ": response exceeds bound")
    return body, {"at_utc": now(), "http_status": status, "bytes": len(body),
                  "content_type": content_type, "sha256": digest(body),
                  "authenticated": False, "signed_url_persisted": False}

def get_json(path, *, locale="en", params=None):
    suffix = path + ("?" + urlencode(params) if params else "")
    raw, receipt = fetch_bytes(API + suffix, label="Catalogue " + path, locale=locale)
    try:
        obj = json.loads(raw)
    except ValueError:
        raise VerificationFailure("Catalogue " + path + ": invalid JSON") from None
    receipt.update(api_path=suffix, locale=locale)
    return obj, receipt

def paged(path, *, locale="en", params=None):
    params = dict(params or {})
    first, rec = get_json(path, locale=locale, params={**params, "page": 1, "page_size": 100})
    total = field(first, "total", path)
    pages = {1: first}
    receipts = [rec]
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read(page):
            return page, get_json(path, locale=locale, params={**params, "page": page, "page_size": 100})
        for page, (obj, receipt) in pool.map(read, range(2, (total + 99) // 100 + 1)):
            require(obj["total"] == total and obj["page"] == page, path + ": pagination changed")
            pages[page] = obj
            receipts.append(receipt)
    rows = [row for page in sorted(pages) for row in pages[page]["items"]]
    require(len(rows) == len({row["id"] for row in rows}) == total,
            path + ": missing or duplicate page UUIDs")
    again, rec = get_json(path, locale=locale, params={**params, "page": 1, "page_size": 100})
    require(again["total"] == total and [x["id"] for x in again["items"]]
            == [x["id"] for x in first["items"]], path + ": changed during paginated census")
    receipts.append(rec)
    return rows, receipts

def item_projection(row):
    """Exact stable projection used by the frozen AIST baseline; excludes grants."""
    image = field(row, "primary_image", "item") or {}
    maker = field(row, "manufacturer", "item")
    result = {key: field(row, key, "item") for key in (
        "id", "name", "article_number", "issue_number", "prototype_model",
        "prototype_production_years", "colour_name", "release_date",
        "created_at", "updated_at", "merged_into_id", "merged_at",
    )}
    result.update(
        manufacturer_id=maker["id"], manufacturer_name=maker["name"],
        aliases=sorted(field(row, "aliases", "item")),
        brand={k: row["brand"].get(k) for k in ("id", "name")} if field(row, "brand", "item") else None,
        scale={k: row["scale"].get(k) for k in ("id", "denominator", "display_name")} if field(row, "scale", "item") else None,
        series={k: row["series"].get(k) for k in ("id", "manufacturer_id", "name")} if field(row, "series", "item") else None,
        primary_image={k: image.get(k) for k in (
            "media_id", "media_type", "width", "height", "view_type", "content_kind",
            "prototype_granularity", "alt_text", "attribution_required", "public_attribution",
        )} if image else None,
    )
    return result

def maker_projection(row):
    return {**{key: field(row, key, "manufacturer") for key in (
        "id", "name", "created_at", "updated_at", "description", "display_name",
        "logo_source_url", "logo_attribution", "item_count", "series_count", "is_catalogue_placeholder",
    )}, "public_logo_present": bool(field(row, "logo_url", "manufacturer"))}

def inspect_image(url, *, label, expected_dimensions=None, require_transparency=False):
    raw, receipt = fetch_bytes(url, label=label)
    require(receipt["content_type"] == "image/webp", label + ": HTTP WebP required")
    try:
        with Image.open(BytesIO(raw)) as image:
            image.load()
            dimensions, fmt, mode = list(image.size), image.format, image.mode
            no_exif = not image.getexif() and not image.info.get("exif")
            no_xmp = not image.info.get("xmp") and not image.info.get("XML:com.adobe.xmp")
            alpha = list(image.convert("RGBA").getchannel("A").getextrema())
            metadata_keys = sorted(image.info)
    except (ValueError, OSError):
        raise VerificationFailure(label + ": image decode failed") from None
    require(fmt == "WEBP" and no_exif and no_xmp, label + ": format/metadata check failed")
    if expected_dimensions is not None:
        require(dimensions == list(expected_dimensions), label + ": dimensions mismatch")
    if require_transparency:
        require(mode in ("RGBA", "LA") and alpha[0] < 255 and alpha[1] > 0,
                label + ": visible transparency required")
    else:
        require(alpha == [255, 255], label + ": opaque prototype expected")
    receipt.update(decoded=True, decoded_format=fmt, dimensions=dimensions, mode=mode,
                   alpha_extrema=alpha, no_exif=bool(no_exif), no_xmp=bool(no_xmp), metadata_keys=metadata_keys)
    return receipt


def pinned_json(name,sha):
    doc,actual=read_json(name);require(actual==sha,'Pinned local proof changed: '+name);return doc

def guard_final_inputs():
    require(FINAL_INPUTS_BOUND is True and FINAL_ADAPTERS_REVIEWED is True
            and isinstance(LEDGER_SHA256,str) and re.fullmatch(r'[0-9a-f]{64}',LEDGER_SHA256),
            'Final complete AIST Owner/ledger/media binding is not reviewed; no HTTP permitted')

def source_fields(documents):
    require(set(documents)==set(SEALED_BATCHES),'Exact four EXECUTED source batches required; old03/194 excluded')
    expected,batches={},{}
    for name,(doc,sha) in documents.items():
        pin=SEALED_BATCHES[name]
        require(sha==pin['sha256'] and doc['count']==len(doc['items'])==pin['count']
                and doc['status'].startswith('SEALED_') and doc['generation_calls']==0,'Executed source seal differs')
        for row in doc['items']:
            c=row['candidate_id'];f={**row['catalogue_fields']}
            if pin['batch']==1:
                f.setdefault('display_order',0);f.setdefault('editorial_state','published')
            require(c not in expected and row.get('proposed_action')=={1:'CREATE',2:'CREATE_PENDING_ROOT_EXACT_FIELD_SEAL',3:'CREATE',4:None}[pin['batch']]
                    and row.get('existing_uuid') is None,'Source action/duplicate candidate differs')
            require(set(OWNER_FIELDS)<=set(f) and f['manufacturer_id']==AIST
                    and all(f[k] is None for k in ('series_id','issue_number','release_date','prototype_production_years','prototype_production_years_source','article_number'))
                    and f['aliases']==[] and f['display_order']==0 and f['editorial_state']=='published',
                    'Unexpected source maker/typed dates/series/article/order/state')
            expected[c]=deepcopy(row);expected[c]['catalogue_fields']=f;batches[c]=pin['batch']
    require(len(expected)==FINAL_APPROVED_ITEM_COUNT,'Wrong effective cohort count')
    return expected,batches

def source_crosswalk(expected):
    cross=pinned_json('source240-identity-crosswalk.json',FIXED_PROOFS['source240-identity-crosswalk.json'])
    obs=pinned_json('source245-observation-coverage.json',FIXED_PROOFS['source245-observation-coverage.json'])
    source=WORK/'research-input/AIST_OMA_VERSTAS_RESEARCH_2026-11-20'
    candidates={r['candidate_id']:r for r in csv.DictReader((source/'aist_candidates.csv').open(encoding='utf-8-sig'))}
    originals={r['observation_id']:r for r in csv.DictReader((source/'aist_article_observations.csv').open(encoding='utf-8-sig'))}
    rows=cross['rows'];byid={r['source_candidate_id']:r for r in rows}
    require(len(rows)==len(byid)==len(candidates)==240 and set(byid)==set(candidates),'Missing/duplicate original240 candidate')
    for c,r in byid.items():
        require(r['raw_archive_candidate']==candidates[c],'Raw source candidate fields changed')
        require(r['source_observation_ids']==[x for x in candidates[c]['evidence_observation_ids'].split(';') if x],
                'Raw candidate observation linkage changed')
        if r['classification']=='CREATE_REPRESENTATIVE_SOURCE':
            require(r['target_candidate_id']==c and c in expected,'Source representative not approved')
        elif r['classification']=='SOURCE_OBSERVATION_NO_ADDITIONAL_CARD':
            require(r['target_candidate_id'] in expected and c not in expected,'Merged observation recreated or lost')
        else:
            require(r['classification']=='HOLD_NO_NEW_CARD' and r['target_candidate_id'] is None and c not in expected,'Held source created/unknown action')
    classes={k:sum(r['classification']==k for r in rows) for k in {r['classification'] for r in rows}}
    require(classes=={'CREATE_REPRESENTATIVE_SOURCE':185,'SOURCE_OBSERVATION_NO_ADDITIONAL_CARD':35,'HOLD_NO_NEW_CARD':20},'Exact240 dispositions differ')
    extras=set(cross['additional_standalone_candidate_ids'])
    require(extras=={'LIVE-COMPONENT-MAZ93971','LIVE-COMPONENT-NEFAZ96742','LIVE-COMPONENT-URALZIS355M'}
            and set(expected)=={r['target_candidate_id'] for r in rows if r['target_candidate_id']}|extras,'Unexpected source/card expansion')
    obsrows=obs['rows'];obsbyid={r['observation_id']:r for r in obsrows}
    require(len(obsrows)==len(obsbyid)==len(originals)==245 and set(obsbyid)==set(originals),'Missing/duplicate original245 observations')
    for oid,r in obsbyid.items():
        c=r['source_candidate_id'];raw=r['raw_archive_observation']
        require(raw==originals[oid] and c in byid and oid in byid[c]['source_observation_ids']
                and r['target_candidate_id']==byid[c]['target_candidate_id'],'Observation raw/target linkage differs')
    component_links={}
    for c in sorted(extras):
        row=expected[c]
        # Historical draft keys are candidate IDs, despite their observation-like spelling.
        links=row.get('original_source_bundle_observation_ids',row.get('source_observation_ids'))
        require(isinstance(links,list) and links and all(x in byid and byid[x]['target_candidate_id'] is None
                and byid[x]['component_crosswalk'] for x in links),'Live component bundle-candidate linkage differs')
        component_links[c]={'source_bundle_candidate_ids':links,
            'original_observation_ids':sorted({o for x in links for o in byid[x]['source_observation_ids']})}
    return {'status':'PASS_ORIGINAL240_CANDIDATES_245_OBSERVATIONS_EXACT','source_representatives':185,
            'no_second_card_sources':35,'held_candidates':20,'additional_individual_components':3,
            'component_provenance':component_links,'factory_articles_inferred_from_retail_codes':False}

def catalogue_scope(ledger,documents,adoption,effective):
    require(ledger['publication_scope_sealed'] is True and ledger['state']=='ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION'
            and ledger['baseline_sha256']==BASELINE_SHA256 and ledger['source_archive_sha256']==ARCHIVE_SHA256,
            'Incomplete/wrong frozen ledger state')
    expected,batches=source_fields(documents)
    doc,sha=adoption;plan,plan_sha=effective
    require(sha==SCOPE_ADOPTION_SHA256 and doc['count']==188 and doc['plan_sha256']==EFFECTIVE_PLAN_SHA256
            and doc['first12_immutable'] is True and doc['root_actual5_immutable'] is True and doc['generation_calls']==0,
            'Exact root188 scope adoption differs')
    require(plan_sha==EFFECTIVE_PLAN_SHA256 and plan['status']=='SEALED_188_REVIEWED_BASE_CARDS'
            and plan['manufacturer_id']==AIST and plan['count']==len(plan['items'])==len(expected)
            and plan['generation_calls']==0,'Final188 source plan differs')
    full={r['candidate_id']:r for r in plan['items']}
    require(len(full)==len(expected) and set(full)==set(expected)
            and all({**{'display_order':0,'editorial_state':'published'},**full[c]['catalogue_fields']}==r['catalogue_fields'] for c,r in expected.items()),'Final188/source batch fields differ')
    require(ledger['full_publication_plan']=={'file':EFFECTIVE_PLAN_FILENAME,'sha256':EFFECTIVE_PLAN_SHA256,'count':188}
            and ledger['full_scope_adoption']=={'file':SCOPE_ADOPTION_FILENAME,'sha256':SCOPE_ADOPTION_SHA256},'Wrong root full plan reference')
    wanted={n:{k:r[k] for k in ('sha256','count')} for n,r in SEALED_BATCHES.items()}
    require(len(ledger['publication_batches'])==4 and {r['filename']:{k:r[k] for k in ('sha256','count')}
            for r in ledger['publication_batches']}==wanted,'Final executed batch inventory differs')
    require(ledger['approved_item_count']==len(ledger['new_items'])==len(expected),'Actual ledger partial/extra')
    mapping={}
    for r in ledger['new_items']:
        c=r['candidate_id']
        require(c in expected and c not in mapping and r['state']=='published' and r['batch']==batches[c]
                and r['comparison_code_key']==c and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',r['id']),
                'Wrong/duplicate/unpublished candidate/UUID')
        mapping[c]=r['id']
    require(len(set(mapping.values()))==len(mapping),'Actual UUID repeated')
    for filename,batch in [('owner-first12-readback.json',1),('owner-batch04-readback.json',4)]:
        proof=pinned_json(filename,FIXED_PROOFS[filename]);ids=proof.get('UUIDs',proof.get('actual_UUIDs'))
        if ids is None:ids=[r['id'] for r in proof.get('actual_receipts',proof.get('created',proof.get('new_items',[])))]
        require(set(ids)=={mapping[c] for c in expected if batches[c]==batch},'Previously published12/root5 UUID changed')
    require(ledger['generation_calls']==0 and ledger['code_deployment'] is False and ledger['direct_database_mutation'] is False,
            'Unexpected generation/deployment/database mutation')
    source_proof=source_crosswalk(expected)
    return expected,mapping,source_proof

def owner_field_witnesses(ledger,mapping,receipts,expected):
    require(ledger['owner_field_readbacks']==[{'path':FINAL_OWNER_FILENAME,'sha256':FINAL_OWNER_SHA256}]
            and set(receipts)=={FINAL_OWNER_FILENAME},'Exact complete Owner188 proof required')
    doc,sha=receipts[FINAL_OWNER_FILENAME]
    require(sha==FINAL_OWNER_SHA256 and doc['actual_browser_authenticated_GET'] is True and doc['mismatches']==[]
            and doc['exact_fields_checked']==188 and tuple(doc['checked_fields'])==OWNER_FIELDS,'Owner19 witness incomplete/wrong')
    ids=doc['UUIDs'];require(len(ids)==len(set(ids))==188 and set(ids)==set(mapping.values()),'Owner188 UUID coverage differs')
    inv={v:k for k,v in mapping.items()};vectors=[]
    for uid in sorted(ids):
        f=expected[inv[uid]]['catalogue_fields'];vectors.append([uid,*[f[k] for k in OWNER_FIELDS]])
    calculated=digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode())
    require(calculated==doc['actual_owner_projection_sha256']==doc['expected_exact_sealed_plan_projection_sha256'],
            'Actual Owner188 hash differs from independently recomputed sealed19 fields')
    return {'status':'PASS_BOUND_ACTUAL_OWNER_19_FIELD_READBACK','unique_target_ids':188,
            'receipt':FINAL_OWNER_FILENAME,'receipt_sha256':sha,'checked_fields':list(OWNER_FIELDS),
            'owner_projection_sha256_independently_recomputed':calculated,'independently_exposed_anonymously':False}

def pointer_value(doc,pointer):
    for token in pointer.strip('/').split('/'):
        token=token.replace('~1','/').replace('~0','~');doc=doc[int(token)] if isinstance(doc,list) else doc[token]
    return doc

def lineage_scope(row,baseline):
    old={r['id']:r for r in baseline['items']};sid=row['source_item_id'];mid=row['source_media_id'];sha=row['source_original_sha256']
    require(sid in old and old[sid]['primary_image']['media_id']==mid,'Donor source UUID/current public media binding differs')
    current_owner=False;historical_path=False;bound=False;proofs=[]
    for proof in row['native_lineage']:
        path=Path(proof['file']);raw=path.read_bytes();require(digest(raw)==proof['file_sha256'],'Native lineage file hash differs')
        doc=json.loads(raw);kind=proof.get('proof_kind')
        if kind=='CURRENT_OWNER_UI_ITEM_MEDIA_AND_ORIGINAL_SHA_WITNESS':
            require(doc['source_item_id']==sid and doc['source_media_id']==mid and doc['original_sha256']==sha
                    and doc['ordinary_owner_ui_read'] is True and doc['old_source_mutated'] is False,'Current donor Owner original-SHA witness differs')
            current_owner=True
        elif kind=='HISTORICAL_EXACT_APPROVED_MEDIA_SHA_TO_LOCAL_PATH':
            hits=[x for r in doc['rows'] if r['item_id']==sid for x in r['recent_candidates'] if x['id']==mid]
            require(len(hits)==1 and hits[0]['sha256']==sha and hits[0]['processing_status']=='approved'
                    and row['upload_path'] in hits[0]['local_paths'],'Historical approved media/path binding differs')
            historical_path=True
        else:
            actual=pointer_value(doc,proof['pointer'])
            if kind=='HISTORICAL_GUARDED_FACTORY_PUBLISHED_EVENT_MASTER_SHA_TO_CURRENT_MEDIA_UUID':
                require(actual['item_id']==sid and actual['event_type']=='published' and actual['current_step']=='completed'
                        and actual['master_sha256']==sha and actual['published_event_media_id']==mid
                        and actual['processing_status']=='approved','Historical published-event identity differs')
            else:
                require(actual['id']==mid and actual['original_target']==sid and actual['sha256']==sha
                        and actual['rights_basis']=='generated' and actual['rights_confirmed'] is True
                        and actual['processing_status']=='approved' and actual['original_registered'] is True
                        and all(actual[k] is None for k in ('hidden_at','withdrawn_at','objects_deleted_at')),
                        'Historical original Owner media identity differs')
            bound=True
        proofs.append({'file_sha256':proof['file_sha256'],'proof_kind':kind or 'HISTORICAL_OWNER_REGISTERED_ORIGINAL'})
    require(bound or (current_owner and historical_path),'Exact native lineage incomplete')
    return proofs

def media_scope(ledger,expected,mapping,media_plan,baseline):
    require(ledger['approved_media_plan']=={'path':FINAL_MEDIA_PLAN_FILENAME,'sha256':FINAL_MEDIA_PLAN_SHA256,
            'target_count':11,'unique_original_sha_count':11},'Final11 approved media plan reference differs')
    require(media_plan['accepted_binding_count']==len(media_plan['items'])==11 and media_plan['unique_original_count']==11
            and media_plan['full_publication_plan_sha256']==EFFECTIVE_PLAN_SHA256
            and media_plan['generation_calls']==0 and media_plan['new_generation_allowed'] is False,'Exact final11 source plan differs')
    approved={r['candidate_id']:r for r in media_plan['items']};actual=ledger['media']
    require(len(approved)==11 and set(actual)==set(approved) and set(approved)<=set(expected)
            and len({r['source_original_sha256'] for r in approved.values()})==11,'Incomplete/duplicate/extra actual media scope')
    require(len({r['media_id'] for r in actual.values()})==11,'Target media UUID repeated')
    media={};native=[]
    for c,r in approved.items():
        a=actual[c];n=r['native']
        require(a['candidate_id']==c and a['target_item_id']==r['target_actual_uuid']==mapping[c]
                and a['state']=='published' and a['original_sha256']==r['source_original_sha256']
                and a['actual_owner_original_sha_witness'] is True,'Actual media target/original-SHA witness differs')
        require(r['content_kind']=='prototype_illustration' and r['prototype_granularity']=='base_vehicle'
                and r['rights_basis']=='generated' and r['new_generation_allowed'] is False and r['root_adopted'] is True
                and (r.get('scope_limits_ru') or r.get('scope_limits')),'Unapproved image classification/root physical limits')
        for k in ('source_item_id','source_media_id','source_original_sha256'):
            if k in a:require(a[k]==r[k],'Actual retained source metadata differs from approved source')
        raw=Path(r['upload_path']).read_bytes();require(digest(raw)==r['source_original_sha256']==n['sha256']
                and len(raw)==n['byte_size'] and n['dimensions']==[1536,1024],'Exact native SHA/size/dimensions differs')
        with Image.open(BytesIO(raw)) as image:
            image.load();require(image.format=='PNG' and image.size==(1536,1024)
                and image.convert('RGBA').getchannel('A').getextrema()==(255,255)
                and not image.getexif() and not image.info.get('xmp') and not image.info.get('exif'),'Native PNG format/opacity/metadata differs')
        lineage=lineage_scope(r,baseline)
        native.append({'candidate_id':c,'source_item_id':r['source_item_id'],'source_media_id':r['source_media_id'],
            'source_original_sha256':digest(raw),'bytes':len(raw),'format':'PNG','dimensions':[1536,1024],
            'opaque':True,'no_exif':True,'no_xmp':True,'lineage':lineage,'current_transformations':[]})
        media[c]={**a,'content_kind':r['content_kind'],'prototype_granularity':r['prototype_granularity']}
    for name,sha in media_plan['source_sealed_batches'].items():
        pinned_json(name,sha)
    pinned_json(media_plan['root_rejection_and_review_file'],media_plan['root_rejection_and_review_sha256'])
    return media,native


def check_item(row, expected, candidate, item_id, media, locale):
    wanted = expected["catalogue_fields"]
    require(row["id"] == item_id and row["manufacturer"]["id"] == AIST, "New item identity differs")
    require(row["name"] == wanted["display_name_" + locale], "New localized public title differs")
    for key in ("article_number", "issue_number", "prototype_model", "prototype_production_years",
                "colour_name", "release_date"):
        require(field(row, key, candidate) == wanted[key], "New public plan field differs: " + key)
    require(row["series"] is None and wanted["series_id"] is None
            and row["merged_into_id"] is None and row["merged_at"] is None, "Unexpected series/merge")
    require(sorted(row["aliases"]) == sorted(wanted["aliases"]), "New aliases differ")
    brand, scale = row["brand"], row["scale"]
    require((brand["id"] if brand else None) == wanted["brand_id"], "New brand UUID/null differs")
    require(scale and scale["id"] == wanted["scale_id"] and scale["denominator"] == 43
            and scale["display_name"] == "1:43", "New scale differs")
    image = field(row, "primary_image", candidate)
    if candidate not in media:
        require(image is None, "Unplanned new primary media binding")
    else:
        require(image and image["media_id"] == media[candidate]["media_id"]
                and image["media_type"] == "image/webp"
                and image["content_kind"] == media[candidate]["content_kind"]
                and image["prototype_granularity"] == media[candidate]["prototype_granularity"],
                "New actual media UUID/scope differs")
    return {"status": "PASS", "name": row["name"], "article_number": row["article_number"],
            "prototype_model": row["prototype_model"], "colour_name": row["colour_name"],
            "brand_id": brand["id"] if brand else None, "scale_id": scale["id"],
            "primary_media_id": image["media_id"] if image else None}

def fresh_target_media(candidate, expected, item_id, media):
    """Never consume the potentially expired grants from the global census."""
    # API q searches title/prototype/article. Always select the exact actual UUID.
    query = expected["catalogue_fields"]["article_number"] or expected["catalogue_fields"]["display_name_en"]
    page, gallery_rec = get_json("/items", locale="en", params={
        "manufacturer_id": AIST, "q": query, "page": 1, "page_size": 100})
    rows = [row for row in page["items"] if row["id"] == item_id]
    require(len(rows) == 1, "Fresh scoped gallery query did not uniquely return target UUID")
    gallery = rows[0]
    check_item(gallery, expected, candidate, item_id, media, "en")
    image = gallery["primary_image"]
    require((image["width"], image["height"]) == (960, 640), "Native3to2gallery metadata differs")
    gallery_body = inspect_image(image["url"], label="Fresh AIST gallery", expected_dimensions=(960, 640))
    detail, detail_rec = get_json("/items/" + item_id, locale="en")
    check_item(detail, expected, candidate, item_id, media, "en")
    image = detail["primary_image"]
    require((image["width"], image["height"]) == (1536, 1024), "Native3to2detail metadata differs")
    detail_body = inspect_image(image["url"], label="Fresh AIST detail", expected_dimensions=(1536, 1024))
    return candidate, {"gallery": gallery_body, "detail": detail_body}, [gallery_rec, detail_rec]

def old_preservation(baseline, projections, ids, locale):
    old = {row["id"]: row for row in baseline["items_ru" if locale == "ru" else "items"]}
    require(set(projections) - set(old) == ids and not set(old) - set(projections),
            "Unexpected global added or removed UUIDs in " + locale)
    require(all(projections[item_id] == row for item_id, row in old.items()),
            "Old public fields/timestamps/media bindings changed in " + locale)
    return old

def authoritative_maker_count(detail, count):
    # Nested manufacturer.item_count is a DTO default0, not the authoritative count.
    require(detail['item_count'] == count and detail['series'] == [],
            'New maker authoritative item count or actual series differs')

def logo_scope(ledger):
    expected, sha = read_json('logo-independent-expected-body.json')
    actual, actual_sha = read_json('logo-actual-public-ru-en.json')
    require(sha == LOGO_EXPECTED_PROOF_SHA256 and actual_sha == LOGO_ACTUAL_PROOF_SHA256
            and expected['source_sha256'] == LOGO_NATIVE_SHA256
            and expected['processor_sha256'] == PROCESSOR_SHA256
            and expected['expected_logo_dimensions'] == [960,627]
            and expected['expected_logo_byte_size'] == 49950
            and expected['expected_logo_sha256'] == LOGO_BODY_SHA256,
            'Exact source/code-derived logo proof differs')
    require(digest((REPO/expected['processor_file']).read_bytes()) == PROCESSOR_SHA256,
            'Independently reviewed logo processor changed')
    logo = ledger['logo']
    require(logo['action'] == 'UPLOAD_OWN_RU_SHARED_BOTH_LOCALES' and logo['state'] == 'succeeded'
            and logo['source_sha256'] == logo['actual_owner_original_sha256'] == LOGO_NATIVE_SHA256
            and logo['actual_owner_original_sha_witness'] is True
            and logo['actual_ui_activation_verified'] is True and logo['operations_created'] == 1
            and logo['history_version_count'] == 1 and logo['duplicate_activation_created'] is False
            and logo['result_code'] == 'CATALOGUE_LOGO_ACTIVATED'
            and logo['generation_calls_this_task'] == 0,
            'Actual own-logo upload/activation/original-SHA witness differs')
    raw = Path(logo['source_path']).read_bytes()
    require(digest(raw) == LOGO_NATIVE_SHA256,'Own source logo bytes changed')
    with Image.open(BytesIO(raw)) as image:
        image.load()
        require(image.format == 'PNG' and image.size == (1536,1024) and image.mode == 'RGBA',
                'Own source logo format changed')
    return {'status':'PASS_BOUND_NATIVE_AND_INDEPENDENT_PROCESSOR_REPRODUCTION',
            'native_sha256':LOGO_NATIVE_SHA256,'expected_body_sha256':LOGO_BODY_SHA256,
            'expected_dimensions':[960,627],'expected_bytes':49950,
            'expected_proof_sha256':sha,'previous_actual_body_receipt_sha256':actual_sha,
            'processor_sha256':PROCESSOR_SHA256}


def manufacturer_creation(ledger):
    plan=pinned_json('manufacturer-plan.json',FIXED_PROOFS['manufacturer-plan.json']);m=ledger['manufacturer']
    require(m['id']==AIST and m['created_this_task'] is True and m['state']=='published'
            and m['actual_owner_ui_saved_published'] is True,'New AIST maker Owner witness differs')
    for k in ('canonical_name','display_name_ru','display_name_en','description_ru','description_en','official_website_url','is_catalogue_placeholder','display_order'):
        require(m[k]==plan[k],'Actual AIST maker planned authoring field differs: '+k)
    return m

def source_preservation():
    intake=pinned_json('safe-intake.json',FIXED_PROOFS['safe-intake.json'])
    raw=ARCHIVE_PATH.read_bytes();require(digest(raw)==ARCHIVE_SHA256 and len(raw)==intake['source_archive']['bytes']
            and intake['scripts_executed'] is False,'Original AIST ZIP/intake changed')
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        require(len(archive.namelist())==len(intake['members'])==12,'Expected12 original source members')
        for m in intake['members']:
            data=archive.read(m['name']);require(digest(data)==m['sha256'] and len(data)==m['bytes']
                and digest((WORK/'research-input'/m['name']).read_bytes())==m['sha256'],'Original/extracted source member differs')
        manifest='AIST_OMA_VERSTAS_RESEARCH_2026-11-20/SHA256SUMS.txt';count=0
        for line in archive.read(manifest).decode('utf-8-sig').splitlines():
            if not line.strip():continue
            sha,name=line.split(maxsplit=1);name=name.lstrip('*').strip()
            require(digest(archive.read(str(PurePosixPath(manifest).parent/name)))==sha,'Declared original checksum differs');count+=1
        require(count==11,'Expected11 original source checksums')
    names_intake=WORK.parent/'ssm-pilot-20261127/names-archive-intake.json'
    require(digest(names_intake.read_bytes())=='5bc714f977a887eed54fbada0fd54d5faaf69e4b43570e8ada8923b49b0a236f','Names intake changed')
    names=json.loads(names_intake.read_text());raw=Path(names['source_archive']).read_bytes()
    require(digest(raw)==NAMES_ARCHIVE_SHA256,'Original names ZIP changed')
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        manifests=[n for n in archive.namelist() if n.endswith('SHA256SUMS.txt')]
        require(len(manifests)==1 and len(archive.namelist())==5,'Expected names5members')
        parent=PurePosixPath(manifests[0]).parent;count=0
        for line in archive.read(manifests[0]).decode('utf-8-sig').splitlines():
            if not line.strip():continue
            sha,name=line.split(maxsplit=1);require(digest(archive.read(str(parent/name.lstrip('*').strip())))==sha,'Names checksum differs');count+=1
        require(count==4,'Expected4 names checksums')
    names=pinned_json('own-logos-and-names-preflight.json',FIXED_PROOFS['own-logos-and-names-preflight.json'])
    require(digest(Path(names['dictionary']['path']).read_bytes())==names['dictionary']['sha256'],'Names dictionary changed')
    return {'status':'PASS','source_archive_sha256':ARCHIVE_SHA256,'source_members_recomputed':12,
            'source_declared_checksums_recomputed':11,'names_archive_sha256':NAMES_ARCHIVE_SHA256,
            'names_declared_checksums_recomputed':4,'untrusted_archive_scripts_executed':False}

def media_owner_witnesses(ledger):
    witness=pinned_json('media-owner-witnesses-final11.json','f1759c4954460e01650cfc3c804f235b25de64c56e5d28da0830a64e0d13d75e')
    require(witness['status']=='PASS_11_ACTUAL_PUBLISHED_BINDINGS' and witness['count']==len(witness['rows'])==11,
            'Incomplete actual Owner11 media witnesses')
    rows={r['candidate_id']:r for r in witness['rows']}
    require(len(rows)==11 and set(rows)==set(ledger['media']),'Owner11 target coverage differs')
    keys=('candidate_id','target_item_id','media_id','original_sha256','state','actual_owner_original_sha_witness',
          'actual_owner_item_uuid_witness','selection_fingerprint','publication_fingerprint','actual_image_count',
          'receipt_file','receipt_sha256','source_item_id','source_media_id','source_original_sha256')
    for c,r in rows.items():
        require(all(r[k]==ledger['media'][c][k] for k in keys) and r['actual_image_count']==1
                and r['actual_owner_item_uuid_witness'] is True,'Actual Owner media registration scope differs')
    for name,sha in witness['source_receipt_sha256'].items():pinned_json(name,sha)
    return {'media-owner-witnesses-final11.json':'f1759c4954460e01650cfc3c804f235b25de64c56e5d28da0830a64e0d13d75e',
            **witness['source_receipt_sha256']}

def local_inputs():
    guard_final_inputs()
    ledger,sha=read_json('production-mutation-ledger.json');require(sha==LEDGER_SHA256,'Frozen final root ledger changed')
    _,snapshot=read_json('ledger-for-final-verification.json');require(snapshot==sha,'At-final snapshot differs')
    baseline=pinned_json('preflight-public-catalogue.json',BASELINE_SHA256)
    require(baseline['total']==2371 and baseline['primary_media_reference_count']==1340 and len(baseline['manufacturers'])==17
            and len(baseline['brands'])==50 and len(baseline['scales'])==1 and baseline['target_AIST_public_items']==0,'Fresh AIST baseline differs')
    documents={n:read_json(n) for n in SEALED_BATCHES}
    adoption=read_json(SCOPE_ADOPTION_FILENAME);effective=read_json(EFFECTIVE_PLAN_FILENAME)
    expected,mapping,crosswalk=catalogue_scope(ledger,documents,adoption,effective)
    require(not set(mapping.values()).intersection(r['id'] for r in baseline['items']),'New UUID overlaps old baseline')
    brands={r['id'] for r in baseline['brands']};scales={r['id'] for r in baseline['scales']}
    require(all((r['catalogue_fields']['brand_id'] is None or r['catalogue_fields']['brand_id'] in brands)
            and r['catalogue_fields']['scale_id'] in scales for r in expected.values()),'Unapproved new brand/scale')
    media_plan=pinned_json(FINAL_MEDIA_PLAN_FILENAME,FINAL_MEDIA_PLAN_SHA256)
    media,native=media_scope(ledger,expected,mapping,media_plan,baseline)
    owner=owner_field_witnesses(ledger,mapping,{FINAL_OWNER_FILENAME:read_json(FINAL_OWNER_FILENAME)},expected)
    source=source_preservation();source['source_crosswalk']=crosswalk
    owner_media_pins=media_owner_witnesses(ledger)
    logo=logo_scope(ledger);manufacturer_creation(ledger)
    hashes={**FIXED_PROOFS,**owner_media_pins,'production-mutation-ledger.json':sha,'ledger-for-final-verification.json':snapshot,
        'preflight-public-catalogue.json':BASELINE_SHA256,SCOPE_ADOPTION_FILENAME:adoption[1],EFFECTIVE_PLAN_FILENAME:effective[1],
        FINAL_OWNER_FILENAME:FINAL_OWNER_SHA256,FINAL_MEDIA_PLAN_FILENAME:FINAL_MEDIA_PLAN_SHA256,
        'logo-independent-expected-body.json':LOGO_EXPECTED_PROOF_SHA256,'logo-actual-public-ru-en.json':LOGO_ACTUAL_PROOF_SHA256,
        **{n:s for n,(_,s) in documents.items()},**media_plan['source_sealed_batches'],
        media_plan['root_rejection_and_review_file']:media_plan['root_rejection_and_review_sha256']}
    whole=ledger['whole_combination_eligibility_clarification']
    require(whole=={'path': 'root-whole10-eligibility-clarification.json', 'sha256': '5d8fcd4e8afc36b20c2f58c6ca342975e77769f27a20c65baab3094b43f07019'},'Root whole10 eligibility clarification differs')
    pinned_json(whole['path'],whole['sha256']);hashes[whole['path']]=whole['sha256']
    for n,s in FIXED_PROOFS.items():pinned_json(n,s)
    return ledger,baseline,expected,mapping,media,native,owner,source,logo,hashes


def verify():
    ledger,baseline,expected,mapping,media,native_proofs,owner_proof,source_proof,logo_proof,hashes = local_inputs()
    count,ids = len(expected),set(mapping.values())
    result = {'schema':'AIST_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1','started_at_utc':now(),
        'verification_code_sha256':digest(Path(__file__).read_bytes()),
        'production_mutations':False,'cookies_or_authorization_used':False,'private_database_access':False,
        'signed_urls_persisted':False,'public_image_downloads_saved_to_disk':False,
        'input_sha256':hashes,'source_preservation':source_proof,'native_master_checks':native_proofs,
        'actual_owner_authoring_field_readbacks':owner_proof,'logo_independent_expected_body':logo_proof,
        'request_receipts':[],'items':[], 'coverage_limits':[
            'Paginated HTTPS capture is not an atomic private database snapshot; first pages are checked again.',
            'Item descriptions/canonical authoring names and original media SHA are not exposed anonymously; actual Owner19-field and original-SHA witnesses remain required.',
            'Original donor SHA lineage uses retained historical Owner records or guarded successful publication events; current anonymous donor UUID binding does not expose original SHA.',
            'Old preservation compares exact frozen RU/EN public fields, timestamps and primary media references.',
            'All17 known existing maker fields/logo presence are compared; the new AIST logo has an independent source/code-derived expected body hash.',
            'Generic listing plus published item maker IDs and frozen known IDs do not enumerate unknown empty grouped/private makers.',
            'Gallery/detail WebP hashes are not compared with original PNG hashes. Authenticated thumbnail bodies are outside this anonymous scope.']}
    live,projections = {},{}
    for locale in LOCALES:
        rows,recs = paged('/items',locale=locale)
        result['request_receipts'].extend(recs)
        live[locale] = {r['id']:r for r in rows}
        projections[locale] = {r['id']:item_projection(r) for r in rows}
        require(len(rows) == baseline['total']+count, 'Final global count differs in '+locale)
        old_preservation(baseline,projections[locale],ids,locale)
        require({r['id'] for r in rows if r['manufacturer']['id'] == AIST} == ids,
                'Actual AIST published UUID set differs')
        missing = set(baseline['missing_primary_item_ids']) | {mapping[c] for c in expected if c not in media}
        require({r['id'] for r in rows if r['primary_image'] is None} == missing,
                'Exact final missing-image set differs')
        require(sum(r['primary_image'] is not None for r in rows) == baseline['primary_media_reference_count']+len(media),
                'Final primary reference count differs')
    records = {}
    for candidate,row in expected.items():
        records[candidate] = {'candidate_id':candidate,'item_id':mapping[candidate],'locales':{
            loc:check_item(live[loc][mapping[candidate]],row,candidate,mapping[candidate],media,loc) for loc in LOCALES}}
        result['items'].append(records[candidate])
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_detail(pair):
            candidate,locale = pair
            detail,rec = get_json('/items/'+mapping[candidate],locale=locale)
            check_item(detail,expected[candidate],candidate,mapping[candidate],media,locale)
            image = detail['primary_image']
            if image: require((image['width'],image['height']) == (1536,1024),'Detail native3to2 metadata differs')
            current = item_projection(detail)
            gallery = projections[locale][mapping[candidate]]
            require({k:v for k,v in current.items() if k!='primary_image'}
                    == {k:v for k,v in gallery.items() if k!='primary_image'},
                    'New detail/list stable fields differ')
            return rec
        for rec in pool.map(read_detail,[(c,loc) for c in expected for loc in LOCALES]):
            result['request_receipts'].append(rec)
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read_media(candidate):
            return fresh_target_media(candidate,expected[candidate],mapping[candidate],media)
        for candidate,derivatives,recs in pool.map(read_media,media):
            records[candidate]['actual_public_derivatives'] = derivatives
            records[candidate]['owner_recorded_original_sha256'] = media[candidate]['original_sha256']
            records[candidate]['original_sha_independently_exposed_anonymously'] = False
            records[candidate]['grants_refreshed_and_consumed_immediately'] = True
            result['request_receipts'].extend(recs)
    old_makers = {(r['locale'],r['manufacturer']['id']):r for r in baseline['manufacturer_details_ru_en']}
    known = {r['id'] for r in baseline['manufacturers']}
    require({mid for _,mid in old_makers} == known and len(old_makers) == 2*len(known) and AIST not in known,
            'Exact17 old manufacturer inventory differs')
    maker_checks,logo_bodies = [],{}
    for (locale,mid),old in old_makers.items():
        detail,rec = get_json('/manufacturers/'+mid,locale=locale)
        result['request_receipts'].append(rec)
        current = maker_projection(detail['manufacturer'])
        require(current == old['manufacturer'] and detail['item_count'] == old['item_count'],
                'Pre-existing maker public fields/count changed')
        maker_checks.append({'locale':locale,'manufacturer_id':mid,'status':'PASS',
                             'public_projection':current,'authoritative_item_count':detail['item_count']})
    maker = manufacturer_creation(ledger)
    for locale in LOCALES:
        detail,rec = get_json('/manufacturers/'+AIST,locale=locale)
        result['request_receipts'].append(rec)
        current = maker_projection(detail['manufacturer'])
        require(current['id'] == AIST and current['name'] == current['display_name'] == maker['display_name_'+locale]
                and current['description'] == maker['description_'+locale]
                and current['is_catalogue_placeholder'] is False and current['public_logo_present'] is True,
                'New localized AIST manufacturer fields differ')
        authoritative_maker_count(detail,count)
        logo_bodies[locale] = inspect_image(detail['manufacturer']['logo_url'],label='New own AIST logo '+locale,
            expected_dimensions=(960,627),require_transparency=True)
        require(logo_bodies[locale]['sha256'] == LOGO_BODY_SHA256 and logo_bodies[locale]['bytes'] == 49950,
                'New logo bytes differ from independent source/code reproduction')
        maker_checks.append({'locale':locale,'manufacturer_id':AIST,'status':'PASS',
                             'public_projection':current,'authoritative_item_count':detail['item_count']})
    generic,recs = paged('/manufacturers')
    result['request_receipts'].extend(recs)
    require({r['id'] for r in generic} == {r['id'] for r in baseline['generic_manufacturer_listing']} | {AIST},
            'Generic maker UUID set differs from old plus exactly new AIST')
    require({r['manufacturer']['id'] for r in live['en'].values()} | {r['id'] for r in generic} | known == known | {AIST},
            'Unexpected public maker identity appeared')
    for path,key in (('/brands','brands'),('/scales','scales')):
        rows,recs = paged(path)
        result['request_receipts'].extend(recs)
        require(sorted(rows,key=lambda r:r['id']) == sorted(baseline[key],key=lambda r:r['id']),
                'Canonical '+key+' lookup changed')
    for name,sha in hashes.items():
        require(digest((WORK/name).read_bytes()) == sha,'Frozen input changed during verification')
    require(all(digest((WORK/n).read_bytes())==p['sha256'] for n,p in SEALED_BATCHES.items()),
            'Executed source batch changed during verification; superseded proposals remain archival')
    # Both originals and extracted inputs are checked again after the live read.
    require(source_preservation() == {k:v for k,v in source_proof.items() if k!='source_crosswalk'},
            'Original source archives changed during verification')
    require(digest(Path(__file__).read_bytes()) == result['verification_code_sha256'],
            'Verification code changed during anonymous capture')
    result.update(status='PASS_PUBLIC_SCOPE',completed_at_utc=now(),verified_published_items=count,
        new_illustrated_items=len(media),new_unillustrated_items=count-len(media),generation_calls=0,
        global_public_census={'status':'PASS','total':baseline['total']+count,
            'old_ids_preserved':baseline['total'],'old_item_projection_changed_fields':[],
            'primary_media_reference_count':baseline['primary_media_reference_count']+len(media),'both_locales_compared':list(LOCALES),
            'new_ids':sorted(ids),'old_missing_primary_ids_preserved':baseline['missing_primary_item_ids'],
            'compared_old_fields':list(baseline['items'][0]),
            'items':sorted(projections['en'].values(),key=lambda r:r['id']),
            'items_ru':sorted(projections['ru'].values(),key=lambda r:r['id'])},
        known_manufacturer_checks={'count':len(known)+1,'added_public_ids':[AIST],'rows':maker_checks,
                                  'private_all_state_inventory_audited':False},
        new_AIST_logo={'status':'PASS_EXACT_INDEPENDENT_EXPECTED_BYTES','locales':logo_bodies},
        brand_and_scale_lookups_unchanged=True,
        item_descriptions={'status':'NOT_EXPOSED_PUBLIC_API_ACTUAL_OWNER_WITNESS_BOUND',
                           'actual_owner_ui_witness_covered':count})
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="NEW receipt path inside this work directory")
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or WORK / ("final-public-verification-" + stamp + ".json")).resolve()
    if not output.is_relative_to(WORK) or output.exists():
        parser.error("Output must be a NEW path inside AIST work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "AIST_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except Exception as error:
        result = {"schema": "AIST_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error_type": type(error).__name__, "error": "Unexpected error; URL and response omitted",
                  "production_mutations": False, "signed_urls_persisted": False}
    with output.open("x") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "receipt": str(output),
                     "receipt_sha256": digest(output.read_bytes()),
                     "verified_published_items": result.get("verified_published_items"), "error": result.get("error")}))
    return 1 if result["status"] == "FAILED" else 0

if __name__=='__main__':
    raise SystemExit(main())
