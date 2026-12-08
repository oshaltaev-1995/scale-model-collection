import hashlib,json,os,stat,zipfile
from pathlib import Path,PurePosixPath
from datetime import datetime,timezone
W=Path(__file__).resolve().parent
ARCHIVE=Path('/Users/olegshaltaev/Desktop/Каталог/исправления/OMA_VERSTAS_DeAgostini_4_series_2026-12-08.zip')
OUT=W/'intake'
if OUT.exists(): raise SystemExit('Refusing to overwrite existing intake')
with zipfile.ZipFile(ARCHIVE) as z:
    infos=z.infolist(); names=set(); total=0
    if len(infos)>5000: raise ValueError('too many members')
    for i in infos:
        p=PurePosixPath(i.filename)
        if not i.filename or '\\' in i.filename or p.is_absolute() or '..' in p.parts or ':' in p.parts[0] or '\x00' in i.filename: raise ValueError('unsafe path')
        if i.filename in names: raise ValueError('duplicate path')
        names.add(i.filename)
        if stat.S_ISLNK(i.external_attr>>16): raise ValueError('symlink member')
        mode=stat.S_IFMT(i.external_attr>>16)
        if mode not in (0,stat.S_IFREG,stat.S_IFDIR): raise ValueError('special member')
        if i.flag_bits & 1: raise ValueError('encrypted member')
        if i.file_size>20_000_000: raise ValueError('single member bound')
        if i.file_size>1_000_000 and i.file_size/max(1,i.compress_size)>1000: raise ValueError('compression bound')
        total+=i.file_size
    if total>1_000_000_000: raise ValueError('uncompressed bound')
    bad=z.testzip()
    if bad: raise ValueError('CRC mismatch')
    OUT.mkdir()
    for i in infos:
        dst=OUT/i.filename
        if not dst.resolve().is_relative_to(OUT.resolve()): raise ValueError('escape')
        if i.is_dir(): dst.mkdir(parents=True,exist_ok=True); continue
        dst.parent.mkdir(parents=True,exist_ok=True)
        with z.open(i) as src,dst.open('xb') as dstfile:
            count=0
            while chunk:=src.read(1024*1024): count+=len(chunk); dstfile.write(chunk)
        if count!=i.file_size: raise ValueError('size mismatch')
lines=(OUT/'SHA256SUMS.txt').read_text('utf-8-sig').splitlines()
checked=[]; failed=[]; claimed_paths=set()
for l in lines:
    if not l.strip(): continue
    sha,rel=l.split(None,1); rel=rel.lstrip('* '); p=PurePosixPath(rel)
    if len(sha)!=64 or any(c not in '0123456789abcdefABCDEF' for c in sha) or p.is_absolute() or '..' in p.parts: raise ValueError('checksum invalid')
    claimed_paths.add(rel); f=OUT/rel
    actual=hashlib.sha256(f.read_bytes()).hexdigest()
    rec={'path':rel,'expected_sha256':sha,'actual_sha256':actual,'match':actual.lower()==sha.lower()}
    checked.append(rec)
    if not rec['match']: failed.append(rec)
files={str(p.relative_to(OUT)) for p in OUT.rglob('*') if p.is_file()}
report={'checked_at':datetime.now(timezone.utc).isoformat(),'archive_path':str(ARCHIVE),'archive_sha256':hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),'archive_bytes':ARCHIVE.stat().st_size,'entry_count':len(infos),'uncompressed_bytes':total,'safety':{'traversal_check':'pass','symlink_and_special_check':'pass','duplicate_member_check':'pass','size_bounds_check':'pass','full_crc':'pass'},'sha256sums':{'claimed':len(checked),'matched':len(checked)-len(failed),'mismatches':failed,'unlisted_files':sorted(files-claimed_paths),'entries':checked}}
(W/'intake-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='sha256sums'},ensure_ascii=False,indent=2)); print(json.dumps({k:v for k,v in report['sha256sums'].items() if k!='entries'},ensure_ascii=False,indent=2))
