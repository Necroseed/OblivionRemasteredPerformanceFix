#!/usr/bin/env python3
"""One offline command: python v53_analyze.py SESSION_DIRECTORY [--out report.json]. No network."""
import argparse,hashlib,json,struct,zlib,math,os,tempfile
from pathlib import Path
EDGES=[1000,2000,3000,4000,5000,6000,7000,8000,10000,12000,14000,16000,16667,18000,20000,22000,25000,28000,30000,33334,40000,50000,66667,100000,150000,250000,500000,1000000,2000000,5000000,10000000,None]
METRICS=['period','pre','actor','post','pair']+['TG'+str(i) for i in range(8)]+['grid_UNAVAILABLE','pso','sleep']
def reject_json_constant(value):
 raise ValueError('NONFINITE_JSON_NUMBER')

def bounded_json(path):
 if path.stat().st_size>1024*1024:raise ValueError('JSON_LIMIT')
 return json.loads(path.read_text(encoding='utf-8'),parse_constant=reject_json_constant)
def journal(path):
 if path.stat().st_size>256*1024*1024:raise ValueError('JOURNAL_LIMIT')
 unique={};bad=0;partial=0;duplicates=0;conflicts=0
 with path.open('rb') as f:
  while b:=f.read(256):
   if len(b)!=256:partial+=1;break
   magic,version,kind,n,seq=struct.unpack_from('<4IQ',b)
   if magic!=0x33535056 or version!=1 or n>224 or zlib.crc32(b[:248])!=struct.unpack_from('<I',b,248)[0]:bad+=1;continue
   rec=(seq,kind,b[24:24+n])
   if seq not in unique:unique[seq]=rec
   elif unique[seq]==rec:duplicates+=1
   else:
    # Invalidated entries stay invalid, including after further conflicting copies.
    conflicts+=1;unique[seq]=None
 # A wrapped journal can begin at an arbitrary sequence; no assumption seq starts at zero.
 result=sorted((r for r in unique.values() if r is not None),key=lambda r:r[0])
 return result,{'valid_records':len(result),'corrupt_records':bad,'partial_records':partial,'duplicate_sequences':duplicates,'conflicting_sequences':conflicts,'sequence_gaps':sum(b[0]>a[0]+1 for a,b in zip(result,result[1:]))}
def quantile_bounds(hist,q):
 total=sum(hist)
 if not total:return None
 at=math.ceil(total*q);n=0
 for i,c in enumerate(hist):
  n+=c
  if n>=at:return {'lower_us':0 if i==0 else EDGES[i-1],'upper_us':EDGES[i]}
MAX_U64=(1<<64)-1

def u64(value, *, positive=False):
 if type(value) is not int or not (0<=value<=MAX_U64) or (positive and value==0):
  raise ValueError('STATS_INVARIANT')
 return value

def extremes_match(count,total,low,high):
 if low>high or not count*low<=total<=count*high:
  return False
 # The producer records actual minimum AND maximum, not just an allowed range.
 if count==1:return total==low==high
 return high+(count-1)*low<=total<=low+(count-1)*high


def _bucket(value):
 return next(i for i,edge in enumerate(EDGES) if edge is None or value<=edge)


def _hist_sum_possible(hist,count,total,low,high):
 """Validate integer-microsecond attainable sums for all occupied bins.

 The writer assigns v<=edge to its bucket. Min and max are real observed
 values, so reserve one sample for each before bounding remaining samples.
 """
 # UINT64_MAX is the producer's unknown marker, not an observed sample.
 # A legitimate accumulated total may nevertheless equal UINT64_MAX.
 if low>=MAX_U64 or high>=MAX_U64:
  return False
 if sum(hist)!=count or not extremes_match(count,total,low,high):
  return False
 occupied=[i for i,n in enumerate(hist) if n]
 if not occupied or _bucket(low)!=occupied[0] or _bucket(high)!=occupied[-1]:
  return False
 remaining=list(hist)
 remaining[_bucket(low)]-=1
 if count>1:
  remaining[_bucket(high)]-=1
 if any(n<0 for n in remaining):
  return False
 minimum=maximum=low+(high if count>1 else 0)
 for i,n in enumerate(remaining):
  if not n:continue
  # Every remaining observation must also lie within actual min/max.
  # Reserving extrema alone does not impose that constraint on other bins.
  floor=max(0 if i==0 else EDGES[i-1]+1,low)
  ceil=min(MAX_U64-1 if EDGES[i] is None else EDGES[i],high)
  if floor>ceil:return False
  minimum+=n*floor
  maximum+=n*ceil
 return minimum<=total<=maximum


def _valid_stats(count,total,low,high,hist):
 if not isinstance(hist,list) or len(hist)!=32 or any(type(c) is not int or c<0 or c>MAX_U64 for c in hist):
  return False
 if count<=0 or not _hist_sum_possible(hist,count,total,low,high):
  return False
 return True


def validate_stat(s):
 if not isinstance(s,dict):raise ValueError('STATS_INVARIANT')
 state=u64(s['state']);metric=u64(s['metric'])
 if state>=4 or metric>=len(METRICS):raise ValueError('STATS_INVARIANT')
 count=u64(s['count'],positive=True)
 total=u64(s['sum_us']);low=u64(s['min_us']);high=u64(s['max_us'])
 hist=s['hist']
 if not _valid_stats(count,total,low,high,hist):
  raise ValueError('STATS_INVARIANT')
 return state,metric,count,total,hist


def validate_window(row):
 first,last,count,total,low,high,state,metric=row[:8]
 hist=list(row[8:])
 if metric>=len(METRICS) or state>=4 or first>last:
  return False
 return _valid_stats(count,total,low,high,hist)

def analyze(root):
 meta=bounded_json(root/'metadata.json');summary=bounded_json(root/'summary.json');quality=[]
 if meta['session_id']!=summary['session_id']:raise ValueError('SESSION_MISMATCH')
 windows,wq=journal(root/'windows.bin');details,dq=journal(root/'detail.bin')
 for tag,integrity in (('WINDOW',wq),('DETAIL',dq)):
  if integrity['duplicate_sequences']:quality.append(tag+'_DUPLICATE_SEQUENCES')
  if integrity['conflicting_sequences']:quality.append(tag+'_CONFLICTING_SEQUENCES')
  if integrity['corrupt_records']:quality.append(tag+'_CORRUPT_RECORDS')
  if integrity['partial_records']:quality.append(tag+'_PARTIAL_RECORDS')
  if integrity['sequence_gaps']:quality.append(tag+'_SEQUENCE_GAPS')
 classes={};frames=0;solver_samples=[];solver_count=0;configs={};worst=[]
 for seq,kind,data in windows:
  if kind==3:
   if len(data)!=192:quality.append('BAD_CLASS_RECORD');continue
   end,ms,group,actual,calls,name=struct.unpack('<ddIII160s4x',data)
   try:name=name.split(b'\0',1)[0].decode('utf-8')
   except UnicodeDecodeError:quality.append('INVALID_UTF8_CLASS');continue
   if not math.isfinite(ms) or ms<0 or not math.isfinite(end):quality.append('INVALID_CLASS_TIME');continue
   key=(name,group,actual);c=classes.setdefault(key,{'class':name,'release_group':group,'actual_group':actual,'calls':0,'exclusive_wall_ms':0.})
   c['calls']+=calls;c['exclusive_wall_ms']+=ms
  elif kind==2:
   if len(data)!=184:quality.append('BAD_WINDOW_RECORD');continue
   row=struct.unpack('<6Q2I32I',data);first,last,count,total,low,high,state,metric=row[:8]
   if not validate_window(row):quality.append('WINDOW_INVARIANT');continue
   if metric in (0,8):
    worst.append({'start_qpc':first,'end_qpc':last,'state':state,'metric':METRICS[metric],'mean_us':total/count,'max_us':high})
    worst.sort(key=lambda r:-r['max_us']);del worst[30:]
  elif kind==4:
   if len(data)!=224:quality.append('BAD_CONFIG_PART');continue
   qpc,index,total,h,text=struct.unpack('<QII64s144s',data)
   if total>1024 or index>=total:quality.append('CONFIG_PART_LIMIT');continue
   h=h.decode('ascii',errors='replace');parts=configs.setdefault(h,{'total':total,'parts':{}});parts['parts'][index]=text
  else:quality.append('UNKNOWN_WINDOW_KIND')
 for seq,kind,data in details:
  if kind!=1 or len(data)!=168:quality.append('BAD_DETAIL_RECORD');continue
  f=struct.unpack('<QQ16QQIIII',data);frames+=1;bits=f[18]
  if bits>>63:
   setup_us=bits&0xffffffff;delta_us=(bits>>32)&0xffff;maxsteps=(bits>>48)&0x7f
   # These are hypotheticals, not observed executed solver steps.
   solver_count+=1
   if len(solver_samples)<32:solver_samples.append({'frame':f[0],'world_setup_dt_us':setup_us,'max_delta_observed_before_existing_write_us':delta_us,'max_substeps_observed':maxsteps,'hypothetical_20ms_proxy':min(maxsteps,math.ceil(setup_us/20000)),'hypothetical_51ms_proxy':min(maxsteps,math.ceil(setup_us/51000)),'actual_substeps':'UNAVAILABLE'})
 config_status=[]
 for h,c in configs.items():
  if len(c['parts'])!=c['total']:quality.append('INCOMPLETE_CONFIG');continue
  text=b''.join(c['parts'][i] for i in range(c['total'])).rstrip(b'\0')
  if hashlib.sha256(text).hexdigest()!=h:quality.append('CONFIG_HASH_MISMATCH');continue
  config_status.append({'sha256':h,'configured_scalars':json.loads(text)})
 stats=[];seen_stats=set()
 if not isinstance(summary['stats'],list):raise ValueError('STATS_INVARIANT')
 for s in summary['stats']:
  state,metric,count,total,hist=validate_stat(s)
  if (state,metric) in seen_stats:raise ValueError('STATS_DUPLICATE_IDENTITY')
  seen_stats.add((state,metric))
  stats.append({**s,'metric_name':METRICS[metric],'mean_us':total/count,'median_bounds':quantile_bounds(hist,.5),'p95_bounds':quantile_bounds(hist,.95),'p99_bounds':quantile_bounds(hist,.99)})
 for key in ['queue_lost','foreign_thread_calls','io_errors','window_overwritten_records','journal_failures']:
  if summary.get(key,0):quality.append(key.upper())
 quality.append('SESSION_END_UNKNOWN_LAST_CHECKPOINT_ONLY')
 if summary.get('captured',0)==0:quality.append('NO_FRAMES')
 return {'status':'QUALIFIED_PARTIAL_SESSION','metadata':meta,'coverage_checkpoint':{k:v for k,v in summary.items() if k!='stats'},'quality':sorted(set(quality)),'window_integrity':wq,'detail_integrity':dq,'state_stats':stats,'class_ranking_retained_windows_only':sorted(classes.values(),key=lambda x:-x['exclusive_wall_ms'])[:30],'detail_frames':frames,'setup_readbacks_in_selected_details':solver_samples,'setup_readback_count_in_detail':solver_count,'readback_examples_omitted':max(0,solver_count-32),'worst_retained_windows':worst,'configuration_history_retained':config_status,'signals':{'core_frame_aggregates':'VALID_AT_CHECKPOINT' if summary.get('captured',0) else 'UNAVAILABLE_NO_FRAMES','classes':'PARTIAL_LEGACY_TICKSPLIT_DEPENDENT' if classes else 'UNAVAILABLE','actual_substeps':'UNAVAILABLE','actual_solver_input_dt':'UNAVAILABLE','wait_owner':'UNAVAILABLE','instance_lifetime':'UNAVAILABLE','PM_bijective_join':'UNAVAILABLE'},'semantics':'Nested wall phases; never sum them into CPU time. Histogram quantiles are intervals; trigger-selected detail is censored. Configured scalars do not prove all auto features activated. No game FPS overhead measured.','hypotheses':[{'candidate':'TG3 dependency/worker synchronization','missing':'Specific waiting/running callsite and wake owner; walltime is not savings'},{'candidate':'Movement/PhysicsController duplicate work','missing':'PhysicsController target ABI and proof of identical redundant operation'},{'candidate':'Own diagnostic overhead','missing':'Controlled live ON/OFF same gameplay settings; synthetic timing is not FPS evidence'}]}
def atomic_write(path, content):
 # Never truncate the last valid report before the replacement is ready.
 target=Path(path)
 temp_name=None
 try:
  with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                   dir=target.parent, prefix='.'+target.name+'.',
                                   suffix='.tmp', delete=False) as f:
   temp_name=f.name
   f.write(content)
   f.flush()
   os.fsync(f.fileno())
  os.replace(temp_name, target)  # same-directory atomic replace
  temp_name=None
 finally:
  if temp_name is not None:
   try:Path(temp_name).unlink(missing_ok=True)
   except OSError:pass


def error_report(code, exit_status):
 print(json.dumps({'status':'INVALID_OR_INCOMPLETE_SESSION' if exit_status==2 else 'OUTPUT_FAILURE',
                   'error_code':code},allow_nan=False))
 raise SystemExit(exit_status)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('session',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
 try:
  r=analyze(a.session)
  serialized=json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False)
 except (ValueError,ZeroDivisionError,OverflowError,OSError,KeyError,TypeError,UnicodeError,struct.error) as exc:
  error_report(str(exc) if isinstance(exc,ValueError) else type(exc).__name__,2)
 try:
  if a.out:atomic_write(a.out,serialized+'\n')
  else:print(serialized)
 except (ValueError,OSError,UnicodeError) as exc:
  error_report(type(exc).__name__,3)
