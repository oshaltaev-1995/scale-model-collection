"""Capture literal Owner5 only from this run's own CUA result witnesses."""
import datetime,hashlib,json,pathlib,re,uuid,fcntl
W=pathlib.Path(__file__).resolve().parent
_lock=(W/'.capture-lock').open('a')
fcntl.flock(_lock,fcntl.LOCK_EX)
statepath=W/'capture-state.json';state=json.loads(statepath.read_text());trace=pathlib.Path(state['trace'])
expected={r['item_id']:r for r in json.loads((W/'publication-plan.json').read_text())}
out=W/'owner5.json';saved={r['receipt']['item_id']:r for r in json.loads(out.read_text())} if out.exists() else {}
wp=W/'owner5-witnesses.json';witness=json.loads(wp.read_text()) if wp.exists() else []
calls=state['pending_calls'];decoder=json.JSONDecoder();bad=[]
revisions=json.loads((W/'receipt-revisions.json').read_text()) if (W/'receipt-revisions.json').exists() else []
def accept_record(record):
 item=record['receipt']['item_id']
 if item in saved and saved[item]!=record:
  rule=next((x for x in revisions if x['item_id']==item),None)
  assert rule and rule['state']=='prepared_before_second_UI_upload' and saved[item]==rule['old_record'], 'Unapproved receipt supersession'
  assert record['receipt']['original_sha256']==rule['expected_sha256']
  assert record['n']==rule['n'] and record['scope']=='fourseries'
 saved[item]=record
with trace.open('rb') as f:
 f.seek(state['offset'])
 while True:
  start=f.tell();line=f.readline()
  if not line:break
  if not line.endswith(b'\n'):f.seek(start);break
  event=json.loads(line);p=event.get('payload',{})
  if p.get('type')=='function_call' and p.get('namespace')=='mcp__cua_repl' and p.get('name')=='js':
   args=json.loads(p['arguments']);code=args.get('code','')
   if any(x in code for x in ('publishBatchFOUR','readOwnerFOUR','publishCheckedFOUR','ownerReceiptsFOUR','dFOUR')):
    calls[p['call_id']]={'argument_sha256':hashlib.sha256(p['arguments'].encode()).hexdigest(),'turn_id':p.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')}
  if p.get('type')!='function_call_output' or p.get('call_id') not in calls:continue
  output=p.get('output',[])
  text='\n'.join(c.get('text','') for c in output if isinstance(c,dict)) if isinstance(output,list) else str(output)
  for match in re.finditer(r'\["fourseries"',text):
   try:row,end=decoder.raw_decode(text[match.start():])
   except ValueError:continue
   if not isinstance(row,list) or len(row)!=7:continue
   scope,n,item,media,sha,selection,publication=row
   assert item in expected and expected[item]['n']==n and expected[item]['sha256']==sha
   assert all(str(uuid.UUID(x))==x for x in (item,media))
   assert all(re.fullmatch('[a-f0-9]{64}',x) for x in (sha,selection,publication))
   record={'scope':scope,'n':n,'receipt':dict(zip(['item_id','media_id','original_sha256','selection_fingerprint','publication_fingerprint'],row[2:]))}
   accept_record(record)
   if not any(w.get('call_id')==p['call_id'] and w['item_id']==item for w in witness):
    witness.append({'item_id':item,'call_id':p['call_id'],'source_timestamp':event['timestamp'],'trace_ordinal':event['ordinal'],'literal_CUA_output':text[match.start():match.start()+end],'argument_sha256':calls[p['call_id']]['argument_sha256'],'entire_output_sha256':hashlib.sha256(text.encode()).hexdigest()})
  del calls[p['call_id']]
 state['offset']=f.tell()
state['pending_calls']=calls

def atomic(path,data):
 p=path.with_suffix(path.suffix+'.tmp');p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');p.replace(path)
# Merge isolated peer UI publishers after validating against the same immutable/current plan.
for peer in (W/'publishers').glob('*/owner5.json'):
 for r in json.loads(peer.read_text()):
  x=r['receipt'];item=x['item_id'];ex=expected[item]
  assert r['scope']=='fourseries' and r['n']==ex['n'] and x['original_sha256']==ex['sha256']
  assert all(str(uuid.UUID(x[k]))==x[k] for k in ('item_id','media_id'))
  assert all(re.fullmatch('[a-f0-9]{64}',x[k]) for k in ('original_sha256','selection_fingerprint','publication_fingerprint'))
  accept_record(r)
 peerwit=peer.with_name('owner5-witnesses.json')
 if peerwit.exists():
  for w in json.loads(peerwit.read_text()):
   if 'literal_cua_output' in w:
    literal=w['literal_cua_output'];a=json.loads(literal);assert len(a)==7 and a[0]=='fourseries'
    item=a[2];assert item in expected and expected[item]['n']==a[1] and expected[item]['sha256']==a[4]
    literal_receipt=dict(zip(['item_id','media_id','original_sha256','selection_fingerprint','publication_fingerprint'],a[2:]))
    assert saved[item]['receipt']==literal_receipt or any(x['item_id']==item and x['old_record']['receipt']==literal_receipt for x in revisions)
    if not any(z.get('publisher_peer')==peer.parent.name and z['item_id']==item for z in witness):
     witness.append({'item_id':item,'publisher_peer':peer.parent.name,'literal_CUA_output':literal,'literal_sha256':hashlib.sha256(literal.encode()).hexdigest(),'source_timestamp':None,'provenance':'Isolated publisher copied its actual CUA result; no source call ID fabricated'})
   else:
    assert w['item_id'] in expected
    if not any(z.get('call_id')==w.get('call_id') and z['item_id']==w['item_id'] for z in witness):witness.append(dict(w,publisher_peer=peer.parent.name))
atomic(out,sorted(saved.values(),key=lambda x:x['n']));atomic(wp,witness);atomic(statepath,state)
progress={'status':'IN_PROGRESS','owner_receipts':len(saved),'published_n':[r['n'] for r in sorted(saved.values(),key=lambda r:r['n'])],'latest_receipt_at':max((w['source_timestamp'] for w in witness if w.get('source_timestamp')),default=None),'captured_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'unrelated_chat_copied':False}
atomic(W/'progress.json',progress);print(json.dumps({'receipts':len(saved),'literal_witnesses':len(witness),'read_bytes':state['offset']-state['start_offset']}))
