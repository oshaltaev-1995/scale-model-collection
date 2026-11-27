#!/usr/bin/env python3
"""LOMO/LOMO-AVM anonymous final verifier: exact final96/8 bindings/5 originals.

Public GET-only checks preserve prior2275 items/1332 media refs/16 makers.
Final source, Owner96, media8, and frozen ledger are pinned before network access.
First12 published cards remain immutable input chronology within the final96.
"""
from __future__ import annotations
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path,PurePosixPath
import re
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
import zipfile
from PIL import Image

WORK=Path(__file__).resolve().parent
REPO=WORK.parent.parent
API="https://omaverstas.com/api/v1/catalogue"
LOMO='82bd4087-1b86-408c-989a-ee4ff9cfbecb'
ARCHIVE_SHA256='89fd9b83c3f4e914709aa1e9577e2683de6542150353fd85faf0579eb58da16d'
NAMES_ARCHIVE_SHA256="70b438661a323fbebcd29a16e620008da552752102b364522ebba120b4cd5af2"
BASELINE_SHA256='6da16e14d7a0ba192318aeee1ce667d2c9f9a29e75ca70b95052e18c685e0f81'
FINAL_INPUTS_BOUND=True
LEDGER_SHA256='84a8d59a14c0fe62f2a701a6824bd9054b46e45c6530dc6b748ba99cba6653a3'
FINAL_OWNER_FILENAME='owner-final96-readback.json'
FINAL_OWNER_SHA256='987da87fa81e7becc821f88cd380ac484490a8a4978542c56696c009f15f8472'
FINAL_APPROVED_ITEM_COUNT=96
FINAL_MEDIA_COUNT=8
FINAL_MASTER_COUNT=5
FINAL_MEDIA_PLAN_SHA256='5adbb4d2ce89044ba5b2059d8eb61edb613a9071072d24f661604a1006201315'
ROOT_MEDIA_SCOPE_SHA256='d4a4fd2f82e062a1a21aa018e4fa16a8de47f29800c2083109938cb15c06737f'
SCOPE_ADOPTION_SHA256='a5fcaaf9f72021172e4f2552a271e55a76c138ffd2652aaa14e3d812ca9a6bbd'
SCOPE_ADOPTION_FILENAME='root-final96-scope-adoption.json'
EFFECTIVE_PLAN_SHA256='c318316e4ba54e4edda2c1167aece331a292c26b40d425564250ca1db787ceb4'
LOGO_NATIVE_SHA256='208128333276b963c19be0e8ad1c44dec8f1b062d47892decc343656f72b80f9'
LOGO_BODY_SHA256='ebe69a7377bee47edfcd08c0e734e9f2ef5c66e3740c5acbec6a821405e5a923'
LOGO_EXPECTED_PROOF_SHA256='c79efb8d2add0934932ef41a0455114f6711373eadb7381fefb8c3251cd05358'
LOGO_ACTUAL_PROOF_SHA256='8d4d67e5ed4f43e6dce1849caefcd99d34e158280bb9ddf4e336b98a7227cbc5'
PROCESSOR_SHA256="ad8d0151505cec8e5023dcee28c3ec1c77e544ea958d0413e998ffc86772cb44"
MAX_RESPONSE_BYTES=20*1024**2
LOCALES=("ru","en")
OWNER_FIELDS=("manufacturer_id","name","display_name_ru","display_name_en","description_ru","description_en","brand_id","scale_id","series_id","article_number","issue_number","prototype_model","colour_name","prototype_production_years","prototype_production_years_source","release_date","aliases","display_order","editorial_state")
SEALED_BATCHES={'publication-plan-batch-01.json': {'sha256': 'c356f5cecad6b73f7fcdcd99e1617d4b4927d7f1d134447b5d394071112e17ea', 'count': 12}, 'publication-plan-batch-02.json': {'sha256': '26d65fe8fef48218199115040bfa33230eb9710b567dc505627d54f850d6e509', 'count': 42}, 'publication-plan-batch-03.json': {'sha256': '330ba77b4cda04dcb6560850628fb1d8c5109dc16bb9297069741a65a7a3a5b1', 'count': 42}}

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
        "User-Agent": "OMA-Authorized-Anonymous-LOMO-Final-Readback/1.0",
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
    """Exact stable projection used by the frozen LOMO baseline; excludes grants."""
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


def guard_final_inputs():
    pins=(LEDGER_SHA256,FINAL_OWNER_SHA256,SCOPE_ADOPTION_SHA256)
    require(FINAL_INPUTS_BOUND is True and all(isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) for x in pins)
            and isinstance(FINAL_OWNER_FILENAME,str) and re.fullmatch(r"owner-[a-zA-Z0-9-]+\.json",FINAL_OWNER_FILENAME)
            and isinstance(FINAL_APPROVED_ITEM_COUNT,int) and FINAL_APPROVED_ITEM_COUNT>0
            and isinstance(FINAL_MEDIA_COUNT,int) and 0<=FINAL_MEDIA_COUNT<=FINAL_APPROVED_ITEM_COUNT
            and isinstance(FINAL_MASTER_COUNT,int) and 0<=FINAL_MASTER_COUNT<=FINAL_MEDIA_COUNT,
            "Final complete LOMO cohort/ledger/Owner/media scope remains unbound; network refused")
    require((FINAL_MEDIA_COUNT==0 and FINAL_MASTER_COUNT==0 and FINAL_MEDIA_PLAN_SHA256 is None)
            or (FINAL_MEDIA_COUNT>0 and isinstance(FINAL_MEDIA_PLAN_SHA256,str)
            and re.fullmatch(r"[0-9a-f]{64}",FINAL_MEDIA_PLAN_SHA256)),"Exact0orNmedia plan pin required")


def source_fields(documents):
    require(set(documents)==set(SEALED_BATCHES) and bool(documents),"Exact pinned source batch set required")
    expected,batches={},{}
    for name,(doc,sha) in documents.items():
        require(sha==SEALED_BATCHES[name]["sha256"] and doc["count"]==len(doc["items"])
                ==SEALED_BATCHES[name]["count"] and doc["status"].startswith("SEALED_") and doc["sealed_at_utc"],
                "Original batch hash/count/seal differs")
        require(doc["manufacturer_id"]==LOMO and doc["source_archive_sha256"]==ARCHIVE_SHA256
                and doc["frozen_public_baseline_sha256"]==BASELINE_SHA256 and doc["generation_calls"]==0,
                "Wrong actual source batch identity")
        for row in doc["items"]:
            candidate=row["candidate_id"]
            require(candidate not in expected and row["proposed_action"]=="CREATE" and row["existing_uuid"] is None
                    and row["new_generation_allowed"] is False,"Duplicate/update/existing/unapproved generation candidate")
            fields=row["catalogue_fields"]
            require(fields["manufacturer_id"]==LOMO and all(fields[k] is None for k in
                    ("series_id","issue_number","release_date","prototype_production_years","prototype_production_years_source"))
                    and fields["aliases"]==[],"Wrong maker or unapproved typed series/date/year/alias")
            expected[candidate]=deepcopy(row)
            batches[candidate]=int(name[-7:-5])
    return expected,batches


def catalogue_scope(ledger,documents,adoption,effective):
    require(ledger.get('publication_scope_sealed') is True and ledger.get('state') in
            ('ALL_APPROVED_ITEMS_PUBLISHED_PENDING_FINAL_VERIFICATION','COMPLETE_PRODUCTION_PUBLIC_SCOPE_VERIFIED'),
            'Root must seal actual complete LOMO scope before verification')
    require(ledger['baseline_sha256']==BASELINE_SHA256 and ledger['manufacturer']['id']==LOMO,
            'Wrong frozen baseline or actual maker UUID')
    expected,batches=source_fields(documents)
    doc,sha=adoption
    _,first12_sha=read_json('owner-first12-readback.json')
    require(first12_sha=='33a83cd3ed15758e1c1d44d13742d73f7c6cb4e9c909a1563656ebd3de4b48aa',
            'Actual immutable first12 Owner proof changed')
    merges={'LOMO-045':'LOMO-047','LOMO-046':'LOMO-047','LOMO-098':'LOMO-097'}
    holds={'LOMO-039','LOMO-062','LOMO-076','LOMO-107'}
    outside={'LOMO-100','LOMO-101','LOMO-102','LOMO-103'}
    aliases={'LOMO-080':'LOMO-005','LOMO-108':'LOMO-070','LOMO-109':'LOMO-001',
             'LOMO-110':'LOMO-010','LOMO-111':'LOMO-060'}
    require(sha==SCOPE_ADOPTION_SHA256 and doc['status']=='ROOT_EXACT_ALL_FIELDS_ADOPTED_AFTER_INDEPENDENT_RECONSTRUCTION'
            and doc['approved_count']==FINAL_APPROVED_ITEM_COUNT==len(expected)==96
            and doc['already_published']==12 and doc['additional_CREATE']==84
            and doc['immutable_first12_plan_sha256']==SEALED_BATCHES['publication-plan-batch-01.json']['sha256']
            and doc['first12_actual_owner_readback_sha256']=='33a83cd3ed15758e1c1d44d13742d73f7c6cb4e9c909a1563656ebd3de4b48aa'
            and doc['first12_fields_and_UUIDs_unchanged'] is True
            and doc['colour_source_observation_merges']==merges
            and set(doc['neutral_colour_anchors'])=={'LOMO-047','LOMO-097'}
            and set(doc['original_four_HOLD_source_ids'])==holds
            and set(doc['outside_road_scope_ids'])==outside
            and set(doc['no_second_alias_source_ids'])==set(aliases)
            and doc['additional_discovered_concrete_release']=='LIVE-MKPO-ZIS5'
            and doc['new_generation_allowed'] is False and doc['code_deployment'] is False
            and doc['direct_database_mutation'] is False,
            'Exact root96 scope/merges/holds/additional live release adoption differs')
    plan,plan_sha=effective
    require(plan_sha==EFFECTIVE_PLAN_SHA256 and plan['status']=='SEALED_ROOT_EXACT_ADOPTED_EFFECTIVE_SCOPE'
            and plan['count']==len(plan['items'])==len(expected)
            and plan['manufacturer_id']==LOMO and plan['source_archive_sha256']==ARCHIVE_SHA256
            and plan['frozen_public_baseline_sha256']==BASELINE_SHA256
            and plan['root_final_scope_adoption_sha256']==plan['root_adoption_sha256']==sha
            and plan['existing_published_first_batch_count']==12 and plan['remaining_CREATE_count']==84
            and plan['source_archive_observations']==111 and plan['additional_live_concrete_releases']==1
            and plan['generation_calls']==0
            and ledger['approved_combined_plan']=={'path':'publication-plan.json','sha256':EFFECTIVE_PLAN_SHA256},
            'Exact effective96 source plan differs')
    effective_rows={r['candidate_id']:r for r in plan['items']}
    require(len(effective_rows)==len(expected) and set(effective_rows)==set(expected)
            and all(effective_rows[c]['catalogue_fields']==r['catalogue_fields'] for c,r in expected.items()),
            'Effective96 and three immutable source batch fields differ')
    factory={c:r['catalogue_fields']['article_number'] for c,r in expected.items()
             if r['catalogue_fields']['article_number'] is not None}
    require(factory=={'LOMO-001':'401','LOMO-010':'451','LOMO-105':'097','LOMO-106':'080'}
            and all(expected[c]['catalogue_fields']['colour_name'] is None for c in ['LOMO-047','LOMO-097'])
            and sum(r['catalogue_fields']['brand_id'] is None for r in expected.values())==8,
            'Actual printed model numbers/neutral anchors/unconfirmed brands differ')
    cross=plan['source_observation_crosswalk']
    originals={r['record_id']:r for r in csv.DictReader((WORK/'research-input/LOMO_AVM_MASTER_REGISTER_111.csv').open(encoding='utf-8-sig'))}
    require(len(cross)==len({r['source_observation_id'] for r in cross})==len(originals)==111
            and {r['source_observation_id'] for r in cross}==set(originals)
            and all(r['raw_observation']==originals[r['source_observation_id']] for r in cross),
            'Original111 observation crosswalk missing/changed/duplicated')
    actual_counts={k:sum(r['disposition']==k for r in cross) for k in {r['disposition'] for r in cross}}
    require(actual_counts==plan['source_observation_disposition_counts']=={
            'CREATE_REPRESENTATIVE_SOURCE':95,'NO_SECOND_CARD_COLOUR_OBSERVATION':3,
            'NO_SECOND_CARD_ALIAS_OR_POSSIBLE_CROSSWALK':5,'HOLD_UNRESOLVED_EVIDENCE':4,'EXCLUDE_THIS_ROAD_COHORT':4},
            'Exact111 observation dispositions differ')
    for r in cross:
        c=r['source_observation_id'];target=r['target_candidate_id'];action=r['disposition']
        if c in merges: require(action=='NO_SECOND_CARD_COLOUR_OBSERVATION' and target==merges[c],'Colour observation silently recreated/lost')
        elif c in aliases: require(action=='NO_SECOND_CARD_ALIAS_OR_POSSIBLE_CROSSWALK' and target==aliases[c],'Alias observation silently recreated/lost')
        elif c in holds: require(action=='HOLD_UNRESOLVED_EVIDENCE' and target is None,'Held source observation created')
        elif c in outside: require(action=='EXCLUDE_THIS_ROAD_COHORT' and target is None,'Outside-scope source observation created')
        else: require(action=='CREATE_REPRESENTATIVE_SOURCE' and target==c and c in expected,'Source representative identity differs')
    require(set(expected)=={r['source_observation_id'] for r in cross if r['disposition']=='CREATE_REPRESENTATIVE_SOURCE'}|{'LIVE-MKPO-ZIS5'},
            'Unexpected extra catalogue candidate beyond95sources+one live model')
    tanks,tank_sha=read_json('three-tank-combinations-physical-amendment-draft.json')
    require(tank_sha==doc['tank_amendment_sha256']=='99bd304b3ed93d20d6622d90e9017efbdb12295fb6408ad2acebe4f42ddba7c0'
            and {r['candidate_id'] for r in tanks['rows']}==set(doc['three_tank_public_titles_narrowed'])=={'LOMO-006','LOMO-089','LOMO-090'}
            and all(expected[r['candidate_id']]['catalogue_fields']==r['proposed_catalogue_fields'] for r in tanks['rows']),
            'Root adopted three tank combinations wording differs')
    wanted={n:{k:r[k] for k in ('sha256','count')} for n,r in SEALED_BATCHES.items()}
    require(len(ledger['publication_batches'])==len(wanted) and
            {r['filename']:{k:r[k] for k in ('sha256','count')} for r in ledger['publication_batches']}==wanted,
            'Actual final batch inventory differs')
    require(ledger['approved_item_count']==len(ledger['new_items'])==len(expected),'Actual ledger partial/extra')
    mapping={}
    for r in ledger['new_items']:
        c=r['candidate_id']
        require(c in expected and c not in mapping and r['comparison_code_key']==c
                and r['state']=='published' and r['batch']==batches[c]
                and re.fullmatch(r'[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',r['id']),
                'Unexpected/duplicate/unpublished candidate or actual UUID')
        mapping[c]=r['id']
    require(len(set(mapping.values()))==len(mapping),'Actual target UUID repeated')
    for c,r in effective_rows.items():
        if batches[c]==1:require(r['proposed_action']=='KEEP_ALREADY_PUBLISHED_FIRST_BATCH_NO_RECREATE'
                                and r['existing_uuid']==mapping[c],'First12 actual UUID changed/recreated')
        else:require(r['proposed_action']=='CREATE' and r['existing_uuid'] is None,'Unapproved effective action')
    require(ledger['generation_calls']==0 and ledger['code_deployment'] is False
            and ledger['direct_database_mutation'] is False,'Unexpected generation/code/database mutation')
    return expected,mapping




def media_adoption_scope(media_plan):
    """Exact root-reviewed eight bindings/five masters; honest base_vehicle limits."""
    doc,sha=read_json('root-final-media-visual-adoption.json')
    require(sha==ROOT_MEDIA_SCOPE_SHA256
            and doc['status']=='SEALED_ROOT_FULL_REVIEW_ADOPTED_EXACT_EIGHT_EXISTING_ORIGINALS'
            and doc['target_candidates']==FINAL_MEDIA_COUNT==8
            and doc['unique_originals']==FINAL_MASTER_COUNT==5
            and doc['publication_plan_sha256']==EFFECTIVE_PLAN_SHA256
            and doc['generation_calls']==0 and doc['new_transformations'] is False,
            'Exact root final8/five-native adoption differs')
    approved={r['candidate_id']:r for r in doc['rows']}
    planned={r['candidate_id']:r for r in media_plan['rows']}
    require(len(approved)==len(doc['rows'])==len(planned)==FINAL_MEDIA_COUNT
            and set(approved)==set(planned)=={'LOMO-010','LOMO-011','LOMO-043','LOMO-060',
                                           'LOMO-066','LOMO-072','LOMO-074','LOMO-075'}
            and media_plan['schema']=='LOMO_AVM_SEALED_FINAL_MEDIA_UPLOAD_PLAN_V1'
            and media_plan['status']=='SEALED_ROOT_APPROVED_EXISTING_EXACT_PNG_BYTES'
            and media_plan['root_adoption_sha256']==sha
            and media_plan['publication_plan_sha256']==EFFECTIVE_PLAN_SHA256,
            'Approved final target set or source plan differs')
    for c,row in approved.items():
        require(row['root_FULL_native_and_actual_source_photos_reviewed'] is True
                and row['scope_limits'] and row['physical_QA']
                and all(row[k]==planned[c][k] for k in ('target_actual_uuid','source_item_id','source_media_id',
                    'source_original_sha256','physical_QA','scope_limits')),
                'Exact adopted media identity/physical limitations changed')
    require(set(doc['rejected_current_media'])=={'LOMO-073','LOMO-092','LOMO-105'}
            and not set(doc['rejected_current_media']).intersection(planned),
            'Explicitly rejected equipment/body source was included')
    refs={}
    for ref in [doc['proposal'],doc['initial_two_root_adoption']]:
        require(PurePosixPath(ref['path']).name==ref['path'] and '..' not in ref['path'],
                'Expected bounded local adoption evidence basename')
        _,ref_sha=read_json(ref['path'])
        require(ref_sha==ref['sha256'],'Related original media adoption evidence changed')
        refs[ref['path']]=ref_sha
    return {'status':'PASS_EXACT_ROOT8_BINDINGS5_ORIGINALS_BASE_VEHICLE_LIMITS',
            'receipt_sha256':sha,'target_count':len(approved),'unique_originals':FINAL_MASTER_COUNT,
            'scope_limits_preserved_exactly':True,'finite_search_limits':doc['finite_search_limits'],
            'related_input_sha256':refs}




def media_scope(ledger, expected, mapping, media_plan):
    """0 or N fully reviewed exact native PNGs; partial N must never become 0."""
    approved_ref = ledger["approved_media_plan"]
    actual_by_article = ledger["media"]
    require(isinstance(actual_by_article, dict), "Actual per-candidate media registration dictionary required")
    if approved_ref["target_count"] == 0:
        require(actual_by_article == {} and media_plan is None and approved_ref["path"] is None
                and approved_ref["sha256"] is None, "Explicit zero-image scope conflicts with media evidence")
        return {}, []
    require(isinstance(media_plan, dict) and isinstance(media_plan["rows"], list),
            "Pinned approved nonzero media plan required")
    rows = media_plan["rows"]
    approved = {row["candidate_id"]: row for row in rows}
    media = {article: row for article, row in actual_by_article.items()}
    require(len(approved) == len(rows) == media_plan["target_candidates"] == approved_ref["target_count"],
            "Exact media plan count differs or duplicate targets exist")
    require(set(approved).issubset(expected) and set(media) == set(approved),
            "Actual media registrations are incomplete, extra or outside the new cohort")
    require(len({row["source_original_sha256"] for row in rows}) == media_plan["unique_originals"]
            == approved_ref["unique_original_sha_count"], "Unique native master count differs")
    require(media_plan["generation_calls"] == 0 and media_plan["baseline_sha256"] == BASELINE_SHA256,
            "Wrong media baseline or unexpected generation")
    require(len({row["media_id"] for row in media.values()}) == len(media), "Registered target media UUID repeats")
    local_proofs = []
    inspected = {}
    for candidate, actual in media.items():
        approved_row = approved[candidate]
        require(actual["candidate_id"] == approved_row["candidate_id"] == candidate
                                and actual["state"] == "published"
                and actual["target_item_id"] == approved_row["target_actual_uuid"] == mapping[candidate],
                "Media target UUID/state differs")
        for key in ("source_item_id", "source_media_id", "source_original_sha256"):
            require(actual[key] == approved_row[key], "Actual media registration differs from approved lineage/scope")
        require(actual["original_sha256"] == approved_row["source_original_sha256"]
                and actual["actual_owner_original_sha_witness"] is True,
                "Actual Owner original-SHA witness absent or different")
        require(approved_row["content_kind"] == "prototype_illustration"
                and approved_row["prototype_granularity"] == "base_vehicle"
                and approved_row["rights_basis"] == "generated", "Honest accepted prototype/base_vehicle scope required")
        require(approved_row["new_generation_allowed"] is False,
                "Unexpected source generation allowance")
        # Actual ledger records registration identity and original-SHA witness;
        # public DTO independently verifies the planned classification below.
        media[candidate] = {**actual, "content_kind": approved_row["content_kind"],
                            "prototype_granularity": approved_row["prototype_granularity"]}
        path = Path(approved_row["upload_path"])
        if path not in inspected:
            raw = path.read_bytes()
            require(digest(raw) == approved_row["source_original_sha256"]
                    and len(raw) == approved_row["byte_size"], "Retained native master SHA/size differs")
            with Image.open(BytesIO(raw)) as image:
                image.load()
                require(image.format == "PNG" and image.size == (1536, 1024)
                        and image.convert("RGBA").getchannel("A").getextrema() == (255, 255),
                        "Expected actual opaque native1536x1024PNG")
            inspected[path] = digest(raw)
            local_proofs.append({"source_original_sha256": digest(raw), "bytes": len(raw),
                                 "format": "PNG", "dimensions": [1536, 1024], "opaque": True,
                                 "current_transformations": []})
        require(inspected[path] == approved_row["source_original_sha256"], "One path ambiguously binds multiple native hashes")
    return media, local_proofs


def check_item(row, expected, candidate, item_id, media, locale):
    wanted = expected["catalogue_fields"]
    require(row["id"] == item_id and row["manufacturer"]["id"] == LOMO, "New item identity differs")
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
        "manufacturer_id": LOMO, "q": query, "page": 1, "page_size": 100})
    rows = [row for row in page["items"] if row["id"] == item_id]
    require(len(rows) == 1, "Fresh scoped gallery query did not uniquely return target UUID")
    gallery = rows[0]
    check_item(gallery, expected, candidate, item_id, media, "en")
    image = gallery["primary_image"]
    require((image["width"], image["height"]) == (960, 640), "Native3to2gallery metadata differs")
    gallery_body = inspect_image(image["url"], label="Fresh LOMO gallery", expected_dimensions=(960, 640))
    detail, detail_rec = get_json("/items/" + item_id, locale="en")
    check_item(detail, expected, candidate, item_id, media, "en")
    image = detail["primary_image"]
    require((image["width"], image["height"]) == (1536, 1024), "Native3to2detail metadata differs")
    detail_body = inspect_image(image["url"], label="Fresh LOMO detail", expected_dimensions=(1536, 1024))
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


def owner_field_witnesses(ledger, mapping, receipts, expected):
    require(ledger['owner_field_readbacks'] == [{'path':FINAL_OWNER_FILENAME,'sha256':FINAL_OWNER_SHA256}]
            and set(receipts) == {FINAL_OWNER_FILENAME}, 'Exact complete finalFINAL_APPROVED_ITEM_COUNT Owner reference required')
    doc, sha = receipts[FINAL_OWNER_FILENAME]
    require(sha == FINAL_OWNER_SHA256 and doc['actual_browser_authenticated_GET'] is True
            and doc['mismatches'] == [] and doc['exact_fields_checked'] == FINAL_APPROVED_ITEM_COUNT
            and set(doc['checked_fields']) == set(OWNER_FIELDS) and len(doc['checked_fields']) == 19,
            'Actual Owner19-field witness failed or incomplete')
    ids = doc['UUIDs']
    require(isinstance(ids,list) and len(ids) == len(set(ids)) == FINAL_APPROVED_ITEM_COUNT
            and set(ids) == set(mapping.values()), 'Owner UUID coverage differs')
    if 'source_plan_sha256' in doc:
        require(doc['source_plan_sha256'] == {n:r['sha256'] for n,r in SEALED_BATCHES.items()},
                'Owner source plan inventory differs')
    inverse = {item_id:candidate for candidate,item_id in mapping.items()}
    vectors = []
    for item_id in sorted(ids):
        values = {**expected[inverse[item_id]]['catalogue_fields'],
                  'display_order':0,'editorial_state':'published'}
        vectors.append([item_id,*[values[k] for k in doc['checked_fields']]])
    exact_hash = digest(json.dumps(vectors,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
    require(exact_hash == doc['actual_owner_projection_sha256']
            == doc['expected_exact_sealed_plan_projection_sha256'],
            'Actual Owner hash differs from independently recomputed effective sealed fields/UUIDs')
    return {'status':'PASS_BOUND_ACTUAL_OWNER_19_FIELD_READBACK','unique_target_ids':FINAL_APPROVED_ITEM_COUNT,
            'receipt':FINAL_OWNER_FILENAME,'receipt_sha256':sha,'checked_fields':doc['checked_fields'],
            'owner_projection_sha256_independently_recomputed':exact_hash,
            'independently_exposed_anonymously':False}


def logo_scope(ledger):
    expected, sha = read_json('logo-independent-expected-body.json')
    actual, actual_sha = read_json('logo-actual-public-ru-en.json')
    require(sha == LOGO_EXPECTED_PROOF_SHA256 and actual_sha == LOGO_ACTUAL_PROOF_SHA256
            and expected['source_sha256'] == LOGO_NATIVE_SHA256
            and expected['processor_sha256'] == PROCESSOR_SHA256
            and expected['expected_logo_dimensions'] == [936,613]
            and expected['expected_logo_byte_size'] == 60740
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
            'expected_dimensions':[936,613],'expected_bytes':60740,
            'expected_proof_sha256':sha,'previous_actual_body_receipt_sha256':actual_sha,
            'processor_sha256':PROCESSOR_SHA256}


def manufacturer_creation(ledger):
    maker = ledger['manufacturer']
    require(maker['id'] == LOMO and maker['created_this_task'] is True
            and maker['state'] == 'published' and maker['actual_owner_ui_saved_published'] is True
            and maker['canonical_name'] == 'ЛОМО / ЛОМО-АВМ'
            and maker['display_name_ru'] == 'ЛОМО / ЛОМО-АВМ' and maker['display_name_en'] == 'LOMO / LOMO-AVM'
            and maker['is_catalogue_placeholder'] is False and maker['display_order'] == 0
            and maker['official_website_url'] is None,
            'Actual new LOMO maker Owner witness differs')
    return maker


def source_preservation():
    """Recompute original12members/11checksums and namesZIP4checksums; execute no archive code."""
    intake,intake_sha=read_json('research-archive-intake.json')
    require(intake_sha=='fb8e91941a09f0ff23ad1948b2fdbd558ee08cb31ab3a76e3260c1d41b01f18c'
            and intake['sha256']==ARCHIVE_SHA256 and intake['scripts_executed'] is False,
            'Original LOMO archive intake differs')
    raw=Path(intake['source_archive']).read_bytes()
    require(digest(raw)==ARCHIVE_SHA256 and len(raw)==intake['bytes'],'Original LOMO ZIP changed')
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        require(len(archive.namelist())==len(intake['members'])==12,'Expected12original source members')
        for member in intake['members']:
            data=archive.read(member['file'])
            require(digest(data)==member['sha256'] and len(data)==member['bytes']
                    and digest((WORK/'research-input'/member['file']).read_bytes())==member['sha256'],
                    'Original and extracted source member changed')
        manifest=archive.read('MANIFEST.sha256').decode('utf-8-sig');count=0
        for line in manifest.splitlines():
            if not line.strip():continue
            member_sha,name=line.split(maxsplit=1);name=name.lstrip('*').strip()
            require(digest(archive.read(name))==member_sha,'Declared original LOMO checksum differs');count+=1
        require(count==11,'Expected11source checksums')
    names_intake=WORK.parent/'ssm-pilot-20261127/names-archive-intake.json'
    require(digest(names_intake.read_bytes())=='5bc714f977a887eed54fbada0fd54d5faaf69e4b43570e8ada8923b49b0a236f',
            'Existing original names archive intake changed')
    names=json.loads(names_intake.read_text())
    raw=Path(names['source_archive']).read_bytes();require(digest(raw)==NAMES_ARCHIVE_SHA256,'Original names ZIP changed')
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        manifests=[n for n in archive.namelist() if n.endswith('SHA256SUMS.txt')]
        require(len(manifests)==1 and len(archive.namelist())==5,'Expected5names archive members')
        prefix=manifests[0][:-len('SHA256SUMS.txt')];count=0
        for line in archive.read(manifests[0]).decode('utf-8-sig').splitlines():
            if not line.strip():continue
            member_sha,name=line.split(maxsplit=1);name=name.lstrip('*').strip()
            require(digest(archive.read(prefix+name))==member_sha,'Original names member checksum differs');count+=1
        require(count==4,'Expected4names checksums')
    preflight,pref_sha=read_json('own-logos-and-names-preflight.json')
    require(pref_sha=='4a7243d528001b81a017f387ae05e361f62e11afb5037986238c866f51f163d9'
            and digest(Path(preflight['dictionary']['path']).read_bytes())==preflight['dictionary']['sha256'],
            'Adopted dictionary proof changed')
    return {'status':'PASS','source_archive_sha256':ARCHIVE_SHA256,'source_members_recomputed':12,
            'source_declared_checksums_recomputed':11,'names_archive_sha256':NAMES_ARCHIVE_SHA256,
            'names_declared_checksums_recomputed':4,'untrusted_archive_scripts_executed':False}



def local_inputs():
    guard_final_inputs()
    ledger,ledger_sha=read_json('production-mutation-ledger.json')
    require(ledger_sha==LEDGER_SHA256,"Exact final root ledger changed")
    _,snapshot_sha=read_json('production-mutation-ledger-at-final-verification.json')
    require(snapshot_sha==ledger_sha,"At-final snapshot differs")
    baseline,baseline_sha=read_json('preflight-public-catalogue.json')
    require(baseline_sha==BASELINE_SHA256 and baseline['total']==2275 and baseline['primary_media_reference_count']==1332
            and len(baseline['manufacturers'])==16 and len(baseline['brands'])==50 and len(baseline['scales'])==1
            and baseline['target_LOMO_AVM_public_items']==0,"Exact2275/1332/15 fresh baseline differs")
    documents={n:read_json(n) for n in SEALED_BATCHES}
    require({p.name for p in WORK.glob('publication-plan-batch-*.json')}==set(documents),"Extra undeclared source batch")
    adoption=read_json(SCOPE_ADOPTION_FILENAME)
    effective=read_json('publication-plan.json')
    expected,mapping=catalogue_scope(ledger,documents,adoption,effective)
    require(not set(mapping.values()).intersection(r['id'] for r in baseline['items']),"New UUID overlaps baseline")
    brands={r['id'] for r in baseline['brands']};scales={r['id'] for r in baseline['scales']}
    require(all((r['catalogue_fields']['brand_id'] is None or r['catalogue_fields']['brand_id'] in brands)
            and r['catalogue_fields']['scale_id'] in scales for r in expected.values()),"Unapproved brand/scale identity")
    ref=ledger['approved_media_plan']
    expected_ref={'path':'media-upload-plan.json' if FINAL_MEDIA_COUNT else None,'sha256':FINAL_MEDIA_PLAN_SHA256,
                  'target_count':FINAL_MEDIA_COUNT,'unique_original_sha_count':FINAL_MASTER_COUNT}
    require(ref==expected_ref,"Exact final media scope differs")
    media_plan,media_sha=read_json(ref['path']) if FINAL_MEDIA_COUNT else (None,None)
    require(media_sha==FINAL_MEDIA_PLAN_SHA256,"Approved media plan SHA differs")
    media_adoption=media_adoption_scope(media_plan) if FINAL_MEDIA_COUNT else None
    media,native_proofs=media_scope(ledger,expected,mapping,media_plan)
    owner_receipts={r['path']:read_json(r['path']) for r in ledger['owner_field_readbacks']}
    owner_proof=owner_field_witnesses(ledger,mapping,owner_receipts,expected)
    source_proof=source_preservation();logo_proof=logo_scope(ledger);manufacturer_creation(ledger)
    hashes={'production-mutation-ledger.json':ledger_sha,'production-mutation-ledger-at-final-verification.json':snapshot_sha,
      'preflight-public-catalogue.json':baseline_sha,SCOPE_ADOPTION_FILENAME:adoption[1],
      'publication-plan.json':effective[1],
      'owner-first12-readback.json':'33a83cd3ed15758e1c1d44d13742d73f7c6cb4e9c909a1563656ebd3de4b48aa',
      'three-tank-combinations-physical-amendment-draft.json':'99bd304b3ed93d20d6622d90e9017efbdb12295fb6408ad2acebe4f42ddba7c0',
      'root-final-media-visual-adoption.json':ROOT_MEDIA_SCOPE_SHA256,
      'logo-independent-expected-body.json':LOGO_EXPECTED_PROOF_SHA256,'logo-actual-public-ru-en.json':LOGO_ACTUAL_PROOF_SHA256,
      FINAL_OWNER_FILENAME:FINAL_OWNER_SHA256,**{n:s for n,(_,s) in documents.items()}}
    if FINAL_MEDIA_COUNT:
        hashes[ref['path']]=media_sha
        hashes.update(media_adoption['related_input_sha256'])
    return ledger,baseline,expected,mapping,media,native_proofs,owner_proof,source_proof,logo_proof,hashes


def verify():
    ledger,baseline,expected,mapping,media,native_proofs,owner_proof,source_proof,logo_proof,hashes = local_inputs()
    count,ids = len(expected),set(mapping.values())
    result = {'schema':'LOMO_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1','started_at_utc':now(),
        'production_mutations':False,'cookies_or_authorization_used':False,'private_database_access':False,
        'signed_urls_persisted':False,'public_image_downloads_saved_to_disk':False,
        'input_sha256':hashes,'source_preservation':source_proof,'native_master_checks':native_proofs,
        'actual_owner_authoring_field_readbacks':owner_proof,'logo_independent_expected_body':logo_proof,
        'request_receipts':[],'items':[], 'coverage_limits':[
            'Paginated HTTPS capture is not an atomic private database snapshot; first pages are checked again.',
            'Item descriptions/canonical authoring names and original media SHA are not exposed anonymously; actual Owner19-field and original-SHA witnesses remain required.',
            'Original donor SHA lineage uses retained historical Owner records or guarded successful publication events; current anonymous donor UUID binding does not expose original SHA.',
            'Old preservation compares exact frozen RU/EN public fields, timestamps and primary media references.',
            'All16 known existing maker fields/logo presence are compared; the new LOMO logo has an independent source/code-derived expected body hash.',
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
        require({r['id'] for r in rows if r['manufacturer']['id'] == LOMO} == ids,
                'Actual LOMO published UUID set differs')
        missing = set(baseline['missing_primary_item_ids']) | {mapping[c] for c in expected if c not in media}
        require({r['id'] for r in rows if r['primary_image'] is None} == missing,
                'Exact final missing-image set differs')
        require(sum(r['primary_image'] is not None for r in rows) == 1332+len(media),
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
    require({mid for _,mid in old_makers} == known and len(old_makers) == 32 and LOMO not in known,
            'Exact16 old manufacturer inventory differs')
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
        detail,rec = get_json('/manufacturers/'+LOMO,locale=locale)
        result['request_receipts'].append(rec)
        current = maker_projection(detail['manufacturer'])
        require(current['id'] == LOMO and current['name'] == current['display_name'] == maker['display_name_'+locale]
                and current['description'] == maker['description_'+locale]
                and current['is_catalogue_placeholder'] is False and current['public_logo_present'] is True,
                'New localized LOMO manufacturer fields differ')
        authoritative_maker_count(detail,count)
        logo_bodies[locale] = inspect_image(detail['manufacturer']['logo_url'],label='New own LOMO logo '+locale,
            expected_dimensions=(936,613),require_transparency=True)
        require(logo_bodies[locale]['sha256'] == LOGO_BODY_SHA256 and logo_bodies[locale]['bytes'] == 60740,
                'New logo bytes differ from independent source/code reproduction')
        maker_checks.append({'locale':locale,'manufacturer_id':LOMO,'status':'PASS',
                             'public_projection':current,'authoritative_item_count':detail['item_count']})
    generic,recs = paged('/manufacturers')
    result['request_receipts'].extend(recs)
    require({r['id'] for r in generic} == {r['id'] for r in baseline['generic_manufacturer_listing']} | {LOMO},
            'Generic maker UUID set differs from old plus exactly new LOMO')
    require({r['manufacturer']['id'] for r in live['en'].values()} | {r['id'] for r in generic} | known == known | {LOMO},
            'Unexpected public maker identity appeared')
    for path,key in (('/brands','brands'),('/scales','scales')):
        rows,recs = paged(path)
        result['request_receipts'].extend(recs)
        require(sorted(rows,key=lambda r:r['id']) == sorted(baseline[key],key=lambda r:r['id']),
                'Canonical '+key+' lookup changed')
    for name,sha in hashes.items():
        require(digest((WORK/name).read_bytes()) == sha,'Frozen input changed during verification')
    require({p.name for p in WORK.glob('publication-plan-batch-*.json')} == set(SEALED_BATCHES),
            'Original publication file set changed during verification')
    # Both originals and extracted inputs are checked again after the live read.
    require(source_preservation() == source_proof,'Original source archives changed during verification')
    result.update(status='PASS_PUBLIC_SCOPE',completed_at_utc=now(),verified_published_items=count,
        new_illustrated_items=len(media),new_unillustrated_items=count-len(media),generation_calls=0,
        global_public_census={'status':'PASS','total':baseline['total']+count,
            'old_ids_preserved':baseline['total'],'old_item_projection_changed_fields':[],
            'primary_media_reference_count':1332+len(media),'both_locales_compared':list(LOCALES),
            'new_ids':sorted(ids),'old_missing_primary_ids_preserved':baseline['missing_primary_item_ids'],
            'compared_old_fields':list(baseline['items'][0]),
            'items':sorted(projections['en'].values(),key=lambda r:r['id']),
            'items_ru':sorted(projections['ru'].values(),key=lambda r:r['id'])},
        known_manufacturer_checks={'count':17,'added_public_ids':[LOMO],'rows':maker_checks,
                                  'private_all_state_inventory_audited':False},
        new_LOMO_logo={'status':'PASS_EXACT_INDEPENDENT_EXPECTED_BYTES','locales':logo_bodies},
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
        parser.error("Output must be a NEW path inside LOMO work directory")
    try:
        result = verify()
    except VerificationFailure as error:
        result = {"schema": "LOMO_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error": str(error), "production_mutations": False, "signed_urls_persisted": False}
    except Exception as error:
        result = {"schema": "LOMO_ANONYMOUS_FINAL_PUBLIC_VERIFICATION_V1", "status": "FAILED",
                  "at_utc": now(), "error_type": type(error).__name__, "error": "Unexpected error; URL and response omitted",
                  "production_mutations": False, "signed_urls_persisted": False}
    with output.open("x") as stream:
        stream.write(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"status": result["status"], "receipt": str(output),
                     "receipt_sha256": digest(output.read_bytes()),
                     "verified_published_items": result.get("verified_published_items"), "error": result.get("error")}))
    return 1 if result["status"] == "FAILED" else 0


if __name__=="__main__":
    raise SystemExit(main())
