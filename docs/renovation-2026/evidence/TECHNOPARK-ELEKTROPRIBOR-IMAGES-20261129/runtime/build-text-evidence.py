#!/usr/bin/env python3
"""Guarded NEXT2 documentary curator. Draft: no build until root enables the sole gate.

Run with backend/.venv/bin/python and PYTHONPATH=backend/src after actual NET/COMPLETE.
Every final path and SHA is explicit. No HTTP, production, Git or image processing.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import urllib.request

ROOT_BUILD_AUTHORIZED = True
W = Path(__file__).resolve().parents[1]
R = W.parents[1]
OWN = Path(__file__).resolve().parent
EVIDENCE = Path('docs/renovation-2026/evidence/TECHNOPARK-ELEKTROPRIBOR-IMAGES-20261129')
REPORT = Path('docs/renovation-2026/reports/2026-11-29-TECHNOPARK-ELEKTROPRIBOR-IMAGES.md')
BASELINE_SHA = '5c9818615d29aef736eaf72181e776415b3c8bbc39ec0fb598c09c10f5c2d9f8'
CONTRACT_SHA = 'e8c1bc06d16f2849b07084a68b1a7376639f707eff80e7dcd4f0337cbbcd39ed'
PLAN_SHA = '3aa31f8ce9f66a79f68c7f4d248d44257996454c52c3b2f5e9454d3b66be7314'
FIXED_FACTS = {
    'root-aurus-body-facts.json': '3aa80f6f0cb434e27bbf93674ec67bcd452c8f5dd7499528eadc7093ef2f0f31',
    'truck-facts/elektro4-body-factual-dossier-v1.json': '27f027c8a6b5c2c1ba0af5bbe37cf65b8cbf34dc2b08c48d20d563ed608d1a7f',
    'truck-facts/elektro-cross-target-body-extension-v1.json': '5f7ba4ae4597d1101f7e67e126bf84b92340c97d13775248c0bd911909d635b4',
}
SELECTION = {
    'manufacturer-and-series-coverage.json': '901fbe0bb67c2e1a73f6d944974c6213a1e8ba1954e30ce44503ca0c6b79ce77',
    'wave-p-reconciliation.json': 'fa3866474ada4c72a2a5bfadf9d299bd6216ec55fec3240c7b24516a54d931c9',
    'global-candidate-body-group-map.json': 'a5d765980c608ec10e9768ee76172970503c9c4ddcd005b252984c8a4afe4b09',
    'selection-recommendation.json': 'b8624eda850f0307255438ef34f4bb962ecdc546a02eae6822c781e26b60c656',
}
PRIVATE_PATH = re.compile(r'/(?:Users|home)/[A-Za-z0-9._-]+/')
EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
SENSITIVE_URL = re.compile(r'https?://[^\s"<>]*[?&](?:x-amz-[^=&#]+|x-goog-[^=&#]+|signature|sig|access_token|token|sid|s)=[^\s"<>]*', re.I)
AUTH_VALUE = re.compile(r'\bBearer\s+[A-Za-z0-9._~+/=-]{12,}|\b(?:sk-proj-|sk_live_)[A-Za-z0-9_-]{12,}')
RAW_HTML = re.compile(r'<!doctype\s+html|<html(?:\s|>)|<body(?:\s|>)|<script(?:\s|>)', re.I)


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def path(value):
    p = Path(value)
    return p.resolve() if p.is_absolute() else (W / p).resolve()


def label(value):
    p = path(value)
    if p.is_relative_to(R):
        return 'REPO/' + p.relative_to(R).as_posix()
    return 'EXTERNAL_FILE/' + digest(str(p).encode())[:12] + '/' + p.name


def clean(value):
    """Paths become documentary labels. RFC6901 strings/declared literal fields stay literal."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            new_key = clean(key)
            need(isinstance(new_key, str) and new_key not in result, 'Curated key collision')
            new_item = clean(item)
            if key == 'literal_fields':
                need(new_item == item, 'Literal proof fields require an explicit safe bounded projection')
            result[new_key] = new_item
        return result
    if isinstance(value, list):
        return [clean(v) for v in value]
    if not isinstance(value, str):
        return value
    if value.lower().startswith('data:'):
        return {'embedded_data_omitted': True, 'original_string_sha256': digest(value.encode()), 'length': len(value)}
    if value.startswith(str(R) + '/') or value.startswith(str(Path.home()) + '/'):
        return label(value)
    text = value.replace(str(R) + '/', 'REPO/').replace(str(Path.home()) + '/', 'USER_HOME/')
    text = SENSITIVE_URL.sub(lambda m: 'SENSITIVE_URL_OMITTED_SHA256_' + digest(m.group().encode()), text)
    text = EMAIL.sub(lambda m: 'EMAIL_OMITTED_SHA256_' + digest(m.group().encode()), text)
    return text


def privacy(raw, code=False):
    text = raw.decode('utf-8')
    need(not raw.startswith(b'\xef\xbb\xbf') and b'\x00' not in raw, 'UTF8 text without BOM/NUL required')
    need(b'\r' not in raw, 'Derived/copied text must use LF')
    need(not PRIVATE_PATH.search(text), 'Private home path in curated payload')
    need(not EMAIL.search(text) and not SENSITIVE_URL.search(text) and not AUTH_VALUE.search(text), 'Credential/session/private contact value in curated payload')
    if not code:
        need(not RAW_HTML.search(text) and 'data:image/' not in text.lower(), 'Raw HTML or image data in documentary payload')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    defaults = {
        'binding': W / 'final-bound-inputs.json',
        'frozen-ledger': W / 'frozen-ledger-before-final-verification.json',
        'complete-ledger': W / 'complete-ledger-after-final-verification.json',
        'net': W / 'final-public-verification-actual.json',
        'runtime': W / 'verify-final-actual-v2.py',
    }
    for key, default in defaults.items():
        parser.add_argument('--' + key, type=Path, default=default)
        parser.add_argument('--' + key + '-sha', required=True)
    parser.add_argument('--output', type=Path, default=OWN / 'curated-staging')
    args = parser.parse_args()
    need(ROOT_BUILD_AUTHORIZED, 'Curator draft: root final review/build gate is False')
    output = args.output.resolve()
    need(output.is_relative_to(OWN) and not output.exists(), 'Exclusive new output under selection-audit only')
    inputs = {}

    def read(p, pin):
        p = path(p); raw = p.read_bytes()
        need(re.fullmatch(r'[0-9a-f]{64}', pin) and digest(raw) == pin, 'Pinned original differs: ' + p.name)
        need(str(p) not in inputs or inputs[str(p)] == pin, 'Conflicting original input pin')
        inputs[str(p)] = pin
        return raw

    def doc(p, pin):
        return json.loads(read(p, pin))

    cfg = doc(args.binding, args.binding_sha)
    frozen = doc(args.frozen_ledger, args.frozen_ledger_sha)
    complete = doc(args.complete_ledger, args.complete_ledger_sha)
    net = doc(args.net, args.net_sha)
    runtime = read(args.runtime, args.runtime_sha)
    need(complete['status'] == 'COMPLETE_PUBLIC_SCOPE_VERIFIED', 'Actual COMPLETE ledger required')
    final_ref = complete['final_public_verification']
    need(path(final_ref['path']) == args.net.resolve() and final_ref['sha256'] == args.net_sha and final_ref['verification_code_sha256'] == args.runtime_sha, 'COMPLETE must bind exact actual NET and runtime')
    need(net['status'] == 'PASS_PUBLIC_SCOPE' and net['binding_sha256'] == args.binding_sha and net['frozen_ledger_sha256'] == args.frozen_ledger_sha and net['verification_code_sha256'] == args.runtime_sha, 'NET/runtime/binding/frozen tuple differs')
    need(net['baseline_sha256'] == BASELINE_SHA and cfg['verification_code_sha256'] == args.runtime_sha, 'Baseline/runtime authority differs')
    for key in ('accepted_assets', 'media', 'generation_attempts', 'baseline_sha256', 'root_work_contract_sha256'):
        need(complete[key] == frozen[key], 'COMPLETE closeout changed frozen state: ' + key)
    need(all(complete[k] == frozen[k] == 0 for k in ('items_changed', 'existing_images_replaced', 'new_card_creations', 'deletions', 'merges', 'deployments')), 'Image-only boundary differs')
    need(cfg['positive_plan']['sha256'] == PLAN_SHA, 'Reviewed seven-target plan pin differs')
    for p, pin in net['input_pins'].items():
        read(p, pin)
    need(net['input_pins'][str(args.runtime.resolve())] == args.runtime_sha and net['input_pins'][str(args.frozen_ledger.resolve())] == args.frozen_ledger_sha and net['input_pins'][str(args.binding.resolve())] == args.binding_sha, 'NET must bind exact runtime/frozen/binding paths')

    # Reuse reviewed PURE local validation, with HTTP disabled and bytecode writes disabled.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('next2_exact_runtime_local_only_for_curation', args.runtime)
    module = importlib.util.module_from_spec(spec)
    old_urlopen = urllib.request.urlopen
    urllib.request.urlopen = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('HTTP forbidden during curation'))
    try:
        spec.loader.exec_module(module)
        need(module.FINAL_INPUTS_BOUND is True, 'Actual reviewed runtime gate required')
        x = module.local_inputs(args.binding, args.binding_sha, args.frozen_ledger, args.frozen_ledger_sha)
    finally:
        urllib.request.urlopen = old_urlopen
    need(x['L'] == frozen and x['cfg'] == cfg, 'Actual local validation used different originals')
    for p, pin in x['pins'].items():
        need(net['input_pins'].get(p) == pin, 'Actual NET omitted/changed a local input')
        read(p, pin)
    need(len(x['targets']) == len(x['ops']) == 7 and len(x['assets']) == 6 and len(x['core']) == 7 and len(x['core_gaps']) == 6, 'Exact seven bindings/six assets/core7 scope required')
    need(sum(v == 'new_generation' for v in x['kinds'].values()) == 4 and sum(v == 'existing_registered_original' for v in x['kinds'].values()) == 2, 'Four new/two reused originals required')
    for key, expected in {'total_current_items':4045, 'core_card_count':7, 'core_final_image_count':7, 'new_primary_media_bindings':7, 'baseline_primary_media':1491, 'final_primary_media':1498, 'accepted_asset_groups':6, 'accepted_new_generation_groups':4, 'accepted_existing_original_groups':2, 'actual_generation_call_count':x['call_count']}.items():
        need(net[key] == expected, 'Actual NET count differs: ' + key)
    need(net['old1491_primary_bindings_exact_RU_EN'] is True and net['all_UUIDs_and_list_projection_fields_timestamps_preserved'] is True and net['core_final_image_gaps'] == [], 'Preservation/core-completion NET gates required')
    need(net['fresh_detail_aliases_match_pinned_current_observation'] is True and net['detail_aliases_pre_batch_preservation_claim'] is False and net['detail_alias_projection_diagnostic_sha256'] == cfg['detail_alias_diagnostic']['sha256'], 'Exact observed detail alias schema and honest preservation boundary required')
    need(set(net['new_binding_targets']) == x['targets'] and set(net['extra_cross_targets']) == x['targets'] - x['core_gaps'] and len(net['extra_cross_targets']) == 1, 'Actual extra-target union differs')

    payload = {}; records = []

    def put(relative, raw, source=None, code=False, derived=False):
        relative = Path(relative).as_posix()
        need(relative not in payload and not relative.startswith('/') and '..' not in Path(relative).parts, 'Unique scoped relative output required')
        privacy(raw, code)
        payload[relative] = raw
        entry = {'path':relative, 'sha256':digest(raw), 'bytes':len(raw), 'derived':derived}
        if source:
            entry['original'] = {'path_label':label(source), 'sha256':inputs[str(path(source))]}
        records.append(entry)

    def put_json(relative, data, source=None):
        curated = clean(data)
        raw = encoded(curated)
        if source and curated == data:
            original = path(source).read_bytes()
            if b'\r' not in original and not original.startswith(b'\xef\xbb\xbf'):
                raw = original
        put(EVIDENCE / relative, raw, source=source, derived=curated != data)

    def copy_ref(ref, relative):
        p = path(ref['path']); data = doc(p, ref['sha256'])
        put_json(relative, data, p)
        return data

    put_json('root-work-contract.json', x['c'], path(cfg['root_work_contract']['path']))
    put_json('root-positive-target-plan.json', x['plan'], path(cfg['positive_plan']['path']))
    put_json('final-binding.json', cfg, args.binding)
    put_json('complete-ledger.json', complete, args.complete_ledger)
    put_json('frozen-ledger-summary.json', {'status':frozen['status'], 'original_sha256':args.frozen_ledger_sha, 'assets':len(x['assets']), 'operations':len(x['ops']), 'actual_generation_call_count':x['call_count'], 'accepted_assets_media_generation_attempts_exact_to_COMPLETE':True})
    scope_ids = x['targets'] | x['core'] | {a['source_public_item_id'] for a in x['assets'].values() if a['asset_kind'] == 'existing_registered_original'} | {d['item_id'] for d in x['plan']['excluded_metadata_only_crosses']}
    baseline = x['b']; current = {v['id']:v for v in net['global_public_census']['items']}
    put_json('scoped-baseline-and-final-public-rows.json', {'baseline_original_sha256':BASELINE_SHA, 'NET_original_sha256':args.net_sha, 'before':[x['before'][u] for u in sorted(scope_ids)], 'after':[current[u] for u in sorted(scope_ids)], 'whole4045_census_deliberately_not_copied':True})
    summary = {k:v for k,v in net.items() if k not in {'global_public_census','public_references','request_receipts','input_pins'}}
    summary['request_receipts_summary'] = {'count':len(net['request_receipts']), 'canonical_json_sha256':digest(encoded(net['request_receipts']))}
    summary['full_NET_original_sha256'] = args.net_sha
    put_json('final-public-verification-summary.json', summary)
    put_json('accepted-assets.json', x['assets'])
    put_json('actual-owner-operations.json', x['ops'])
    put_json('native-technical-and-literal-lineage.json', {'native_checks':net['native_checks'], 'existing_original_lineage_checks':net['existing_original_lineage_checks'], 'reuse_literal_declarations':{g:a['source_proof'] for g,a in x['assets'].items() if a['asset_kind']=='existing_registered_original'}})
    copy_ref(cfg['blocked_native_shas'], 'blocked-generated-outputs.json')
    for gid, asset in sorted(x['assets'].items()):
        copy_ref(asset['root_adoption'], 'root-adoptions/' + gid + '.json')
        if 'scope_adoption' in x['groups'][gid]:
            copy_ref(x['groups'][gid]['scope_adoption'], 'root-scope-adoptions/' + gid + '.json')
    for index, ref in enumerate(cfg['owner_publication_receipts'], 1):
        copy_ref(ref, f'owner-receipts/{index:02d}.json')
    for index, ref in enumerate(frozen['generation_attempts'], 1):
        receipt = copy_ref(ref, f'generation/{index:02d}-receipt.json')
        for field, pinfield, suffix in [('arguments_path','arguments_sha256','arguments'), ('precall_seal_path','precall_seal_sha256','precall'), ('rootGO_ref','rootGO_sha256','root-go')]:
            data = copy_ref({'path':receipt[field], 'sha256':receipt[pinfield]}, f'generation/{index:02d}-{suffix}.json')
            if suffix == 'arguments':
                need(clean(data)['prompt'] == data['prompt'], 'Prompt text must remain exact')
    for name, pin in FIXED_FACTS.items():
        copy_ref({'path':str(W/name), 'sha256':pin}, 'source-facts/' + Path(name).name)
    for name, pin in SELECTION.items():
        copy_ref({'path':str(OWN/name), 'sha256':pin}, 'selection-history/' + name)
    alias_schema = copy_ref(cfg['detail_list_alias_schema'], 'source-facts/root-detail-list-alias-schema.json')
    copy_ref(alias_schema['diagnostic'], 'source-facts/actual-detail-gallery-schema-diagnostic.json')
    code_refs = [(args.runtime,args.runtime_sha,'verify-final-runtime.py'), (path(cfg['public_helper']['path']),cfg['public_helper']['sha256'],'public-get-helper.py'), (R/'backend/src/scale_model_collection/catalogue_illustration_visual_standard.py',module.STANDARD_SOURCE_SHA,'catalogue-illustration-visual-standard.py')]
    for p, pin, name in code_refs:
        put(EVIDENCE/'runtime'/name, read(p,pin), p, code=True)
    self_path = Path(__file__).resolve(); self_sha = digest(self_path.read_bytes()); read(self_path,self_sha)
    put(EVIDENCE/'runtime'/'build-text-evidence.py', self_path.read_bytes(), self_path, code=True)

    counts = {'core_cards':len(x['core']), 'core_before_gaps':len(x['core_gaps']), 'core_after_gaps':0, 'new_bindings':len(x['ops']), 'additional_SSM1259_binding':1, 'accepted_assets':len(x['assets']), 'new_generated_assets':4, 'reused_registered_originals':2, 'actual_generation_calls':x['call_count'], 'site_items':net['total_current_items'], 'site_images':net['final_primary_media']}
    put_json('counts.json', counts)
    names = {v['id']:v for v in baseline['global_public_census']['items_ru']}
    table = '\n'.join('| ' + ' | '.join([names[u]['manufacturer_name'],names[u]['name'],u,x['ops'][u]['group_id'],x['ops'][u]['media_id']]) + ' |' for u in sorted(x['targets']))
    report = f'''# Технопарк и Электроприбор: изображения

Все {counts['core_cards']} существующих карточек двух выбранных производителей имеют изображения. Добавлено {counts['new_bindings']} привязок: шесть в основной группе и одна для совместимого раннего ЗИЛ-ММЗ-4505 SSM1259. Ранее изображённый ЗИЛ-ММЗ-555 сохранён.

Использованы {counts['accepted_assets']} разных оригиналов: {counts['new_generated_assets']} новых и {counts['reused_registered_originals']} ранее зарегистрированных. Фактически выполнено {counts['actual_generation_calls']} вызовов встроенного генератора, включая исправления. Заблокированные промежуточные варианты сохранены в истории и не опубликованы. Сторонние фотографии использовались для проверки фактов; их пиксели не служили входом генератора и не публиковались. Начальные вызовы были текстовыми, исправления использовали только предыдущие собственные изображения той же группы.

На сайте подтверждены {net['total_current_items']} карточек и {net['final_primary_media']} карточек с основным изображением. Все прежние 1491 привязка, UUID, поля глобального публичного списка и временные метки сохранены в RU/EN. Отдельные карточки проверены по тем же полям, кроме различия схемы поисковых псевдонимов: список возвращает пустые aliases, detail возвращает сохранённые псевдонимы. Точные текущие aliases проверены по всем семи карточкам в обеих локалях; до публикации detail-aliases отдельно не снимались, поэтому их отдельная идентичность до/после не заявляется. Проверены {net['JSON_GET_count']} JSON GET и {net['decoded_WebP_body_GET_count']} тела WebP; восстановлений транспорта — {len(net['transport_recoveries'])}. Новые привязки подтверждены техническими SHA оригиналов в Owner и отдельным анонимным чтением изображений галереи и карточки в обеих локалях. Анонимное скачивание оригинала не заявляется.

| Производитель | Карточка | UUID карточки | Группа изображения | UUID изображения |
|---|---|---|---|---|
{table}

Изначально найдены пять возможных пересечений в других каталогах. После просмотра кузовов принят только SSM1259. MODIMIO 4505, AIST и SSM с К4-АМГ, а также SSM с ОдАЗ-885 исключены из этой привязки из-за поздней передней части кабины. Совпадение названия не считалось доказательством совместимости. Отдельные тягачи, полуприцепы и составы с КАЗ или ЗИС не подменяют полный изображённый состав. Агат оставлен будущей отдельной задачей; историческая очередь Wave P уже завершена и не выдаётся за текущую очередь.

Senat показан как базовый автомобиль общей существующей карточки. Принятая иллюстрация без маячков не выдаётся за точное воспроизведение специального игрушечного исполнения; различия оборудования не списаны на цвет. Повторно использован именно текущий зарегистрированный PNG с задокументированной прежней обработкой кадра и фона. Он не переименован в нетронутый результат нового вызова; новых преобразований пикселей не было.

По Электроприбору 4502 доступны полные кадры только малых 180-пиксельных фотографий. Они поддерживают общий ранний кузов и прямоугольную платформу, но не точный счёт рёбер, петель и мелкого крепежа. Для 4505, К4-АМГ и ОдАЗ-885 сохранены отдельные фактические ограничения кабины, кузова и оборудования. Артикулы, масштаб, даты и прочие поля карточек не менялись; полный исторический ассортимент производителей не заявляется.

Пакет содержит ограниченные текстовые доказательства, точные тексты промптов и исходные SHA. Пути в производных JSON заменены документальными метками; literal JSON pointers и поля идентичности сохранены. Полные census, HTML, сторонние фотографии и бинарные оригиналы не включены. Хеши аргументов и квитанций относятся к сохранённым исходным файлам; изменение меток путей может менять SHA производной копии. Это документальная фиксация результата, а не обещание воспроизведения одной командой без исходных рабочих файлов.
'''
    put(REPORT, report.encode('utf-8'), derived=True)
    readme = 'Текстовый пакет изображений TECHNOPARK/ELEKTROPRIBOR. Авторитетны фактические ROOT adoption, Owner, frozen ledger и NET с исходными SHA. Производные метки REPO/ и EXTERNAL_FILE/ не являются доступными путями для запуска. Полные бинарные оригиналы и старые большие файлы доказательств остаются вне Git; literal pointer/identity сохранены без синтетических алиасов. CSV в этом пакете не создаются; весь текст UTF-8 без BOM, LF.\n'
    put(EVIDENCE/'README.md', readme.encode('utf-8'), derived=True)
    # All payload validation is complete in memory before the first staging write.
    for name, raw in payload.items():
        privacy(raw, name.endswith('.py'))
    original_pins = [{'path_label':label(p), 'sha256':pin, 'bytes':Path(p).stat().st_size} for p,pin in sorted(inputs.items())]
    manifest = {'schema':'NEXT_TWO_BOUNDED_TEXT_EVIDENCE_MANIFEST', 'status':'ACTUAL_COMPLETE_AND_NET_VERIFIED_TEXT_ONLY', 'created_at_utc':datetime.now(timezone.utc).isoformat(), 'counts':counts, 'content_file_count':len(records), 'content_bytes':sum(len(v) for v in payload.values()), 'files':records, 'original_input_pins':original_pins, 'frozen_ledger_sha256':args.frozen_ledger_sha, 'complete_ledger_sha256':args.complete_ledger_sha, 'binding_sha256':args.binding_sha, 'full_NET_sha256':args.net_sha, 'runtime_code_sha256':args.runtime_sha, 'curator_code_sha256':self_sha, 'no_raw_census_HTML_photos_or_secrets':True, 'path_labels_are_documentary_not_replay_paths':True}
    mraw = encoded(manifest); privacy(mraw)
    for p,pin in inputs.items():
        need(digest(Path(p).read_bytes()) == pin, 'Original changed before staging')
    output.parent.mkdir(parents=True,exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.next2-curated-',dir=output.parent))
    try:
        for name,raw in {**payload,(EVIDENCE/'artifact-manifest.json').as_posix():mraw}.items():
            dest=temp/name; dest.parent.mkdir(parents=True,exist_ok=True); dest.open('xb').write(raw)
        for p,pin in inputs.items():
            need(digest(Path(p).read_bytes()) == pin, 'Original changed during staging')
        need(not output.exists(), 'Output appeared concurrently')
        temp.rename(output)
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True)
        raise
    print(json.dumps({'status':'CURATED_STAGING_READY','output':str(output),'content_files':len(records),'total_files_with_manifest':len(records)+1,'content_bytes':manifest['content_bytes'],'manifest_sha256':digest(mraw),'report_sha256':digest(payload[REPORT.as_posix()]),'counts':counts},ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError,KeyError,ValueError,TypeError,OSError,StopIteration) as error:
        raise SystemExit('CURATION_REFUSED: ' + str(error)) from None
