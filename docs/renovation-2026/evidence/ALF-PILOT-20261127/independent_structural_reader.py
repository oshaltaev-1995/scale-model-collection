"""Read-only independent reader. Never import/execute archived validate_dataset.py."""
import csv, hashlib, json, re, zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import xml.etree.ElementTree as E

W=Path(__file__).resolve().parent
P=W/'research-input/ALF_OMA_VERSTAS_RESEARCH_2026-11-23'
sha=lambda b:hashlib.sha256(b).hexdigest()
checks=[]
def ok(condition,label):
    assert condition,label
    checks.append(label)
def split(value):return value.split(' | ') if value else []
schema=json.loads((P/'dataset_schema.json').read_text());summary=json.loads((P/'summary.json').read_text())
initial={p.name:sha(p.read_bytes()) for p in P.iterdir() if p.is_file()}
manifest={}
for line in (P/'SHA256SUMS').read_text().splitlines():
    digest,name=line.split(maxsplit=1);name=name.lstrip('*')
    ok(name not in manifest and Path(name).name==name,'manifest unique bounded path '+name)
    ok(sha((P/name).read_bytes())==digest,'manifest exact SHA '+name);manifest[name]=digest
ok(set(manifest)==set(initial)-{'SHA256SUMS'},'manifest covers every original file except itself')
tables={};formula_prefixes=[]
for name,t in schema['tables'].items():
    with (P/name).open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f);rows=list(r);ok(r.fieldnames==t['columns'],'schema headers '+name)
    ok(len(rows)==t['rows'],'schema row count '+name)
    ok(all(None not in r and all(isinstance(x,str) for x in r.values()) for r in rows),'CSV rectangular strings '+name)
    keys=[tuple(r[k] for k in t['primary_key']) for r in rows]
    ok(len(keys)==len(set(keys)),'unique declared primary key '+name)
    for i,r in enumerate(rows):
        for k in t['integer_fields']:ok(not r[k] or r[k].isdigit(),'integer or declared unknown '+name+'/'+str(i)+'/'+k)
        for k in t['boolean_fields']:ok(r[k] in {'True','False'},'boolean '+name+'/'+str(i)+'/'+k)
        for k,value in r.items():
            if value.startswith(('=','+','-','@')):formula_prefixes.append({'file':name,'row':i+2,'field':k,'raw':value})
    tables[name]=rows
def typed(name):
    t=schema['tables'][name];rows=[]
    for row in tables[name]:
        r=dict(row)
        for k in t['integer_fields']:r[k]=int(r[k]) if r[k] else r[k]
        for k in t['boolean_fields']:r[k]=r[k]=='True'
        rows.append(r)
    return rows
for stem in ['alf_candidates','alf_observations']:
    parsed=[json.loads(line) for line in (P/(stem+'.jsonl')).read_text().splitlines() if line.strip()]
    ok(parsed==typed(stem+'.csv'),'exact CSV/typed JSONL ordered dictionaries '+stem)
raw=[json.loads(line) for line in (P/'alf_observation_raw.jsonl').read_text().splitlines() if line.strip()]
candidates={r['candidate_id']:r for r in tables['alf_candidates.csv']}
observations={r['observation_id']:r for r in tables['alf_observations.csv']}
sources={r['source_id']:r for r in tables['alf_sources.csv']}
ok(len(raw)==245 and {r['observation_id'] for r in raw}==set(observations),'raw245 observation ID exact coverage')
ok(all(isinstance(r['payload'],dict) for r in raw),'raw observation payload dictionaries')
for name,status in [('alf_review_candidates.csv','REVIEW'),('alf_hold_candidates.csv','HOLD')]:
    ok(tables[name]==[r for r in candidates.values() if r['research_status']==status],'exact ordered subset '+status)
scope=tables['alf_scope_review.csv']
ok({r['candidate_id'] for r in scope}=={c for c,r in candidates.items() if r['scope_status']=='SCOPE_REVIEW'},'scope9 exact candidate subset')
for row in scope:
    ok(all(row[k]==candidates[row['candidate_id']][k] for k in ['model_display_name','category_research','scope_status','research_status','source_ids']),'scope projected fields '+row['candidate_id'])
links=tables['alf_observation_links.csv'];byc=defaultdict(list);byo=defaultdict(list)
for row in links:
    ok(row['candidate_id'] in candidates and row['observation_id'] in observations,'link FKs '+row['observation_id']+'/'+row['candidate_id'])
    ok(row['relation'] in {'EXACT_RESEARCH_MATCH','FAMILY_CONTEXT'},'known actual link relation')
    byc[row['candidate_id']].append(row);byo[row['observation_id']].append(row)
for c,r in candidates.items():
    exact={x['observation_id'] for x in byc[c] if x['relation']=='EXACT_RESEARCH_MATCH'}
    context={x['observation_id'] for x in byc[c] if x['relation']=='FAMILY_CONTEXT'}
    ok(exact==set(split(r['evidence_observation_ids'])) and len(exact)==int(r['exact_observation_count']),'candidate exact observation count/list '+c)
    ok(context==set(split(r['family_context_observation_ids'])) and len(context)==int(r['family_context_observation_count']),'candidate context count/list '+c)
    exact_sources={observations[x]['source_id'] for x in exact}
    ok(set(split(r['source_ids']))==exact_sources,'candidate direct source IDs '+c)
    ok(set(split(r['source_urls']))=={sources[x]['source_url'] for x in exact_sources},'candidate direct source URLs '+c)
    ok(len({observations[x]['source_organization'] for x in exact})==int(r['source_organization_count']),'candidate direct organization count '+c)
    ok(r['manufacturer_article']==r['manufacturer_release_year']=='','no invented factory article/releaseyear '+c)
for o,r in observations.items():
    ok(r['source_id'] in sources and r['source_url']==sources[r['source_id']]['source_url'],'observation exact source URL '+o)
    ok(set(split(r['candidate_ids']))=={x['candidate_id'] for x in byo[o]},'observation candidate link projection '+o)
    ok(set(split(r['link_relations']))=={x['relation'] for x in byo[o]},'observation link type projection '+o)
counts=Counter(r['source_id'] for r in observations.values())
for s,r in sources.items():ok(int(r['observation_count'])==counts[s],'source observation count '+s)
for name,rows in tables.items():
    for i,row in enumerate(rows):
        for key,targets in [('source_ids',sources),('source_id',sources),('candidate_ids',candidates),('observation_ids',observations),('observation_id',observations)]:
            if key in row and row[key]:ok(set(split(row[key]))<=set(targets),'relational FK '+name+'/'+str(i)+'/'+key)
outside=tables['alf_outside_core.csv'];outside_ids={r['observation_id'] for r in outside}
exact_ids={r['observation_id'] for r in links if r['relation']=='EXACT_RESEARCH_MATCH'}
family_ids={r['observation_id'] for r in links if r['relation']=='FAMILY_CONTEXT'}
ok(len(exact_ids)==181 and len(family_ids)==30 and len(outside_ids)==34,'181+30+34 actual distinct observations')
ok(not (exact_ids&family_ids or exact_ids&outside_ids or family_ids&outside_ids)
   and exact_ids|family_ids|outside_ids==set(observations),'245 observation disjoint exhaustive partition')
ok(Counter(r['relation'] for r in links)=={'EXACT_RESEARCH_MATCH':181,'FAMILY_CONTEXT':45},'226 links relation partition')
ok(len(sources)==len({r['source_url'] for r in sources.values()})==136,'136 unique source URLs')
ok(len({r['domain'] for r in sources.values()})==17,'17 source domains')
ok(all(r['factory_authenticated']=='False' for r in tables['alf_identifiers.csv']),'128 identifiers all unauthenticated')
ok(len({r['product_url'] for r in tables['alf_condition_observations.csv']})==6,'8 condition observations on6 products')
ok(len(tables['alf_media_references.csv'])==330 and all(r['rights_status']=='NOT_VERIFIED' for r in tables['alf_media_references.csv']),'330 media references not assets/permission')

# Independent ZIP/XML parser; no archived validator, Excel application or formulas executed.
book=next(P.glob('*.xlsx'));N={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
sheet_tables={2:'alf_candidates.csv',3:'alf_observation_links.csv',4:'alf_observations.csv',5:'alf_identifiers.csv',6:'alf_issue_crosslinks.csv',7:'alf_outside_core.csv',8:'alf_sources.csv',9:'alf_coverage.csv',10:'alf_visual_review.csv',11:'alf_brand_provenance.csv'}
excel_projections=[];formula_receipts=[]
with zipfile.ZipFile(book) as z:
    ok(z.testzip() is None,'XLSX ZIP CRC')
    names=z.namelist();ok(not any(x.startswith(('xl/externalLinks/','xl/embeddings/','xl/media/','xl/queryTables/')) or 'vbaProject' in x for x in names),'no macros/embedded/external workbooks/query/media')
    workbook=E.fromstring(z.read('xl/workbook.xml'));sheets=workbook.find('s:sheets',N)
    ok(len(sheets)==11,'11 workbook sheets')
    ok(not workbook.findall('.//s:definedName',N),'no defined names')
    st=[''.join(t.itertext()) for t in E.fromstring(z.read('xl/sharedStrings.xml'))]
    matrices={};celltypes={};allformulas=[]
    for index,sheet in enumerate(sheets,1):
        xml=E.fromstring(z.read(f'xl/worksheets/sheet{index}.xml'));matrix={};types={}
        for c in xml.findall('.//s:sheetData/s:row/s:c',N):
            value=c.find('s:v',N);inline=c.find('s:is',N);t=c.get('t');f=c.find('s:f',N)
            value=st[int(value.text)] if t=='s' and value is not None else ''.join(inline.itertext()) if t=='inlineStr' and inline is not None else value.text if value is not None and value.text else ''
            matrix[c.get('r')]=value;types[c.get('r')]=t
            ok(t!='e','no cached XLSX error '+sheet.get('name')+'/'+c.get('r'))
            if f is not None:allformulas.append((sheet.get('name'),c.get('r'),f.text,value))
        matrices[sheet.get('name')]=matrix;celltypes[sheet.get('name')]=types
        if index==1:continue
        name=sheet_tables[index];rows=tables[name];columns={}
        header=[(a,value) for a,value in matrix.items() if re.fullmatch('[A-Z]+5',a) and value]
        for address,label in header:
            col=address[:-1];values=[matrix.get(col+str(i+6),'') for i in range(len(rows))]
            matches=[k for k in rows[0] if [r[k] for r in rows]==values]
            ok(bool(matches),'workbook full column exact CSV projection '+sheet.get('name')+'/'+col)
            columns[col]={'header':label,'matching_CSV_fields':matches,'rows_compared':len(rows)}
        ok(max(int(re.search('[0-9]+',a).group()) for a in matrix)==len(rows)+5,'workbook table exact row bound '+sheet.get('name'))
        excel_projections.append({'sheet':sheet.get('name'),'CSV':name,'columns':columns})
    ok(len(allformulas)==14 and all(r[0]=='Сводка' for r in allformulas),'exactly14 summary-only formulas')
    for sheet,address,formula,cached in allformulas:
        m=re.fullmatch(r"COUNTA\('([^']+)'!\$([A-Z]+)\$(\d+):\$\2\$(\d+)\)",formula)
        n=re.fullmatch(r"COUNTIFS\('([^']+)'!\$([A-Z]+)\$(\d+):\$\2\$(\d+),\"([^\"]+)\"\)",formula)
        ok(bool(m or n),'reviewed bounded COUNTA/COUNTIFS formula '+address)
        target,col,start,end=(m or n).group(1,2,3,4);values=[matrices[target].get(col+str(i),'') for i in range(int(start),int(end)+1)]
        result=sum(bool(x) for x in values) if m else sum(x==n.group(5) for x in values)
        ok(str(result)==cached,'independently evaluated formula cache '+address)
        formula_receipts.append({'cell':address,'formula':formula,'cached':cached,'independent_result':result})
    # Leading-zero publication number remains a text cell, not numeric coercion.
    code_cells=[{'sheet':s,'cell':a,'type':celltypes[s][a]} for s,m in matrices.items() for a,value in m.items() if value=='04022']
    ok(code_cells and all(x['type'] in {'s','inlineStr','str'} for x in code_cells),'04022 preserved as text in workbook')

ok(initial=={p.name:sha(p.read_bytes()) for p in P.iterdir() if p.is_file()},'all original source bytes unchanged after readonly audit')
snapshot={'schema':'ALF_RAW_STRUCTURAL_SNAPSHOT_V1','source_input_sha256':initial,'tables':tables,'raw_observations':raw,'no_source_code_executed':True}
snapfile=W/'structural-raw-snapshot.json';snapfile.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n')
receipt={'status':'PASS_INDEPENDENT_STRUCTURAL_VALIDATION','at_utc':datetime.now(timezone.utc).isoformat(),'checks_passed':len(checks),'checks':checks,
 'reader_sha256':sha(Path(__file__).read_bytes()),'manifest_entries':len(manifest),'source_files':len(initial),'source_input_sha256':initial,
 'counts':{'candidate_groups':112,'review':85,'hold':27,'observations':245,'exact_observations':181,'family_observations':30,'outside_observations':34,'links':226,'exact_links':181,'family_links':45,'scope_subset':9,'identifiers':128,'authenticated_factory_identifiers':0,'media_references':330,'sheets':11,'summary_formulas':14},
 'xlsx_full_column_CSV_projections':excel_projections,'formula_cache_independent_evaluation':formula_receipts,'formula_prefix_CSV_raw_preserved':formula_prefixes,
 'raw_snapshot_sha256':sha(snapfile.read_bytes()),'source_code_executed':False,'workbook_modified':False,'HTTP_requests':0,'production_mutations':False,
 'limitations':['Structural and cached formula validation only; no fresh product facts established.','Excel presents selected columns, not full CSV dictionaries. Matching columns are recorded including any ambiguous all-empty projection.','14 COUNTA/COUNTIFS formulas were independently evaluated against cached source cells without executing spreadsheet or archive code.','Factory articles and release years remain unauthenticated; raw merchant/publication codes are strings.','Source240-style counts are not applicable; ALF has112 research groups and245 observation facts, not112 confirmed production releases.']}
out=W/'structural-validation.json';out.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
headers={'schema':'ALF_SOURCE_KEY_AND_HEADER_SCHEMA_V1','source_schema_sha256':initial['dataset_schema.json'],'tables':schema['tables'],'namespaces_are_not_factory_SKUs':True,'multi_value_separator':' | '}
(W/'source-key-and-header-schema.json').write_text(json.dumps(headers,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':receipt['status'],'checks_passed':len(checks),'receipt_sha256':sha(out.read_bytes()),'snapshot_sha256':sha(snapfile.read_bytes())}))
