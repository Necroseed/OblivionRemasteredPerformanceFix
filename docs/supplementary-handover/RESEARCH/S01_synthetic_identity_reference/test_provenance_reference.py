import copy, unittest
from provenance_reference import *
class Gate(unittest.TestCase):
    def setUp(self):
        self.meta=dict(session_id='fixture',pid=5,process_created_filetime=77,qpc_frequency=10_000_000,exe_sha256='a'*64,dll_sha256='b'*64,qpc_anchor=10)
        self.data=b'fixture only';self.pins=dict(sampler_source_sha256='c'*64,launcher_source_sha256='d'*64)
        self.rc={k:self.meta[k] for k in IDENTITY}; self.rc.update(self.pins, schema='OPF_ETW_CPU_PROFILE_1',capture_kind='SYNTHETIC_TEST',clock='RAW_QPC_TICKS',qpf_before=10_000_000,qpf_after=10_000_000,executed_binary_sha256='e'*64,events_sha256=sha(self.data),launch_id='synthetic-run',start_qpc=10,end_qpc=100)
        self.auth=copy.deepcopy(self.rc)
    def run_gate(self,kind='SYNTHETIC_TEST'):
        return bind_etw(self.rc,self.auth,self.meta,self.data,expected_kind=kind)
    def test_synthetic(self): self.assertEqual(self.run_gate(),(10,100))
    def test_wrong_formatted_pin(self):
        self.rc['sampler_source_sha256']='f'*64
        with self.assertRaisesRegex(ValueError,'pin mismatch'): self.run_gate()
    def test_relabel(self):
        self.rc['capture_kind']='OBSERVED_CAPTURE'
        with self.assertRaisesRegex(ValueError,'kind mismatch'): self.run_gate()
    def test_self_report_no_authority(self):
        self.rc['capture_kind']=self.auth['capture_kind']='OBSERVED_CAPTURE'
        with self.assertRaisesRegex(ValueError,'execution receipt'): self.run_gate('OBSERVED_CAPTURE')
    def test_launch_binding(self):
        self.rc['launch_id']='other'
        with self.assertRaisesRegex(ValueError,'launch binding'): self.run_gate()
    def test_wrong_payload(self):
        self.data=b'changed'
        with self.assertRaisesRegex(ValueError,'event bytes'): self.run_gate()
    def test_clock(self):
        self.rc['qpf_after']+=1
        with self.assertRaisesRegex(ValueError,'clock mismatch'): self.run_gate()
    def test_loss(self):
        for r in (self.rc,self.auth):r.update(capture_kind='CONTROLLED_NATIVE',supervised_native_execution=True,source_pins_verified=True,backend='ETW_NO_MANUAL_SUSPEND',stop_status='OWN_SESSION_STOPPED',events_lost=1,log_buffers_lost=0,realtime_buffers_lost=0,local_overflow=0)
        with self.assertRaisesRegex(ValueError,'loss or unknown'): self.run_gate('CONTROLLED_NATIVE')
    def v2(self):return dict(self.pins,capture_kind='SYNTHETIC_TEST',threads=[{'tid':1},{'tid':2}],attempt_count=3)
    def test_v2_valid(self):self.assertEqual(gate_v2_synthetic(self.v2(),self.pins,{1:2,2:1}),'SYNTHETIC_CONSISTENCY_ONLY')
    def test_v2_wrong_valid_pin(self):
        r=self.v2();r['launcher_source_sha256']='1'*64
        with self.assertRaisesRegex(ValueError,'pin mismatch'):gate_v2_synthetic(r,self.pins,{1:2,2:1})
    def test_v2_observed_always_blocked(self):
        r=self.v2();r['capture_kind']='OBSERVED_CAPTURE'
        with self.assertRaisesRegex(ValueError,'observed route blocked'):gate_v2_synthetic(r,self.pins,{1:2,2:1})
    def test_v2_missing_thread(self):
        with self.assertRaisesRegex(ValueError,'without attempts'):gate_v2_synthetic(self.v2(),self.pins,{1:3})
class Join(unittest.TestCase):
    def setUp(self):
        self.s=dict(pid=5,tid=3,creation=99,qpc=20,ip_rva=0x100)
        self.w=dict(pid=5,tid=3,creation=99,qpc=20,user_frames=[0x100,0x200])
    def join(self,s,w):return correlate(s,w,pid=5,live_threads={(3,99):(10,90),(4,100):(10,90)},lo=10,hi=100)
    def test_match(self):
        r,c,cov=self.join([self.s],[self.w]);self.assertEqual(c['matched'],1);self.assertEqual(cov,{(3,99):1,(4,100):0})
    def test_duplicate(self):self.assertEqual(self.join([self.s],[self.w,self.w])[1]['ambiguous'],1)
    def test_nearest_forbidden(self):self.assertEqual(self.join([self.s],[dict(self.w,qpc=21)])[1]['unmatched_sample'],1)
    def test_foreign(self):self.assertEqual(self.join([self.s],[dict(self.w,pid=8)])[1]['foreign'],1)
    def test_reused(self):self.assertEqual(self.join([self.s],[dict(self.w,creation=101)])[1]['outside_or_generation'],1)
    def test_thread_end(self):self.assertEqual(self.join([dict(self.s,qpc=90)],[dict(self.w,qpc=90)])[1]['outside_or_generation'],2)
    def test_kernel_only(self):self.assertEqual(self.join([self.s],[dict(self.w,user_frames=[])])[1]['no_user_frames'],1)
if __name__=='__main__':unittest.main(verbosity=2)
