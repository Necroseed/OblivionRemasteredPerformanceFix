import importlib.util,json,struct,tempfile,zlib
from pathlib import Path
p=Path(__file__).resolve().parents[2]/'tools/v53_analyze.py';sp=importlib.util.spec_from_file_location('v53',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def rec(seq,kind,b):
 r=struct.pack('<4IQ',0x33535056,1,kind,len(b),seq)+b.ljust(224,b'\0');return r+struct.pack('<II',zlib.crc32(r),0)
with tempfile.TemporaryDirectory() as td:
 root=Path(td);(root/'metadata.json').write_text(json.dumps({'session_id':'TEST'}));(root/'summary.json').write_text(json.dumps({'session_id':'TEST','stats':[{'state':0,'metric':0,'count':2,'sum_us':34000,'min_us':17000,'max_us':17000,'hist':[0]*12+[0,2]+[0]*18}]}))
 (root/'windows.bin').write_bytes(rec(1,3,struct.pack('<ddIII160s4x',1000.,3.,0,0,2,b'VPhysicsControllerComponent')))
 (root/'detail.bin').write_bytes(rec(2,1,struct.pack('<QQ16QQIIII',1,100,*([100]*16),0,3,0,0,0)))
 r=m.analyze(root);assert r['detail_frames']==1 and r['class_ranking_retained_windows_only'][0]['calls']==2
 assert r['state_stats'][0]['median_bounds']=={'lower_us':16667,'upper_us':18000}
 assert r['state_stats'][0]['p95_bounds']=={'lower_us':16667,'upper_us':18000}
 assert r['state_stats'][0]['p99_bounds']=={'lower_us':16667,'upper_us':18000}
 # Corrupt CRC, truncated tail and UTF8 failure must be visible, not valid zero-cost data.
 bad=bytearray((root/'windows.bin').read_bytes());bad[25]^=1;(root/'windows.bin').write_bytes(bytes(bad)+b'cut')
 r=m.analyze(root);assert r['window_integrity']['corrupt_records']==1 and r['window_integrity']['partial_records']==1
 (root/'windows.bin').write_bytes(rec(4,3,struct.pack('<ddIII160s4x',1.,2.,0,0,1,b'\xff')));r=m.analyze(root);assert 'INVALID_UTF8_CLASS' in r['quality']
 (root/'metadata.json').write_text('{"session_id":"OTHER"}')
 try:m.analyze(root);raise AssertionError('session mismatch accepted')
 except ValueError as e:assert str(e)=='SESSION_MISMATCH'
print('PASS decoder valid/corrupt/partial/UTF8/session mismatch and quantile fixtures')
