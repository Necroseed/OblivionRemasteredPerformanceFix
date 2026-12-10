# SPDX-License-Identifier: MIT
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from frame_time_report import analyze_csv, statistics_ms, QPC, DURATION


class Metrics(unittest.TestCase):
    def test_constant(self):
        r = statistics_ms([16] * 1000)
        for k in ('average_fps', 'reciprocal_p99_fps_legacy_index', 'reciprocal_p99_9_fps_legacy_index', 'slowest_1pct_mean_fps','slowest_0_1pct_mean_fps'):
            self.assertEqual(r[k], 62.5)

    def test_legacy_index_and_tail(self):
        r = statistics_ms([16]*990+[40]*9+[200])
        self.assertEqual(r['p99_frame_time_ms_legacy_index'], 40)
        self.assertEqual(r['reciprocal_p99_fps_legacy_index'], 25)
        self.assertEqual(r['p99_9_frame_time_ms_legacy_index'], 200)
        self.assertEqual(r['slowest_1pct_mean_ms'], 56)
        self.assertAlmostEqual(r['slowest_1pct_mean_fps'], 1000/56)
        self.assertEqual(r['slowest_0_1pct_mean_fps'], 5)

    def test_ceil_tail_count(self):
        r = statistics_ms([20]*1001)
        self.assertEqual((r['slowest_1pct_frame_count'], r['slowest_0_1pct_frame_count']), (11,2))

    def test_one_frame(self):
        r=statistics_ms([50])
        self.assertEqual(r['slowest_1pct_frame_count'],1)
        self.assertEqual(r['slowest_1pct_mean_fps'],20)

    def test_average_not_mean_instantaneous_fps(self):
        self.assertAlmostEqual(statistics_ms([10,30])['average_fps'],50)

    def test_unsorted_durations(self):
        self.assertEqual(statistics_ms([40,16,30]),statistics_ms([16,30,40]))

    def test_invalid_values(self):
        for v in (0,-1,'NA',None,math.inf,-math.inf,math.nan):
            with self.subTest(v=v), self.assertRaises(ValueError):
                statistics_ms([16,v])

    def test_empty(self):
        with self.assertRaises(ValueError): statistics_ms([])

    def test_unrepresentable_fps(self):
        with self.assertRaises((ValueError, OverflowError)): statistics_ms([5e-324])


class Csv(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.p=Path(d.name)/'synthetic.csv'
    def write(self, rows, header=(QPC,DURATION)):
        with self.p.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(header);w.writerows(rows)
    def test_minimal_legacy_schema(self):
        self.write([(100,16),(116,40)])
        r=analyze_csv(self.p)
        self.assertEqual(r['frame_count'],2)
        self.assertEqual(r['stream_identity_status'],'IDENTITY_INCOMPLETE')
        self.assertEqual(r['capture_coverage'],'UNKNOWN')
        self.assertEqual(r['frame_generation'],'UNKNOWN')
        self.assertEqual(r['causal_performance_gain'],'NOT_MEASURED')
    def test_inclusive_window(self):
        self.write([(100,16),(116,40),(156,20),(176,10)])
        r=analyze_csv(self.p,start_ms=116,end_ms=156)
        self.assertEqual((r['frame_count'],r['rows_outside_window']),(2,2))
    def test_invalid_windows(self):
        self.write([(100,16)])
        for kwargs in ({'start_ms':100},{'start_ms':100,'end_ms':99},{'start_ms':math.nan,'end_ms':200}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): analyze_csv(self.p,**kwargs)
    def test_missing_column(self):
        self.write([(100,16)],(QPC,'FrameTime'))
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_duplicate_column(self):
        self.write([(100,16,16)],(QPC,DURATION,DURATION))
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_malformed_row(self):
        self.write([(100,16,3)])
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_missing_field(self):
        self.write([(100,)])
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_duplicate_or_unordered(self):
        for rows in ([(100,16),(100,16)],[(100,16),(90,16)]):
            self.write(rows)
            with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_invalid_selected_duration(self):
        self.write([(100,16),(116,'NA')])
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_mixed_stream_refused(self):
        self.write([(100,16,'synthetic.exe','10','0x1'),(116,16,'synthetic.exe','11','0x1')],(QPC,DURATION,'Application','ProcessID','SwapChainAddress'))
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_explicit_selector(self):
        self.write([(100,16,'synthetic.exe','10','0x1'),(101,16,'synthetic.exe','11','0x1'),(116,16,'synthetic.exe','10','0x1')],(QPC,DURATION,'Application','ProcessID','SwapChainAddress'))
        r=analyze_csv(self.p,pid='10',application='SYNTHETIC.EXE',swap_chain='0x1')
        self.assertEqual((r['frame_count'],r['rows_excluded_by_stream_selector']),(2,1))
        self.assertEqual(r['stream_identity_status'],'SINGLE_OBSERVED_IDENTITY')
        self.assertEqual(r['process_generation'],'UNKNOWN')
        self.assertNotIn('synthetic.exe',json.dumps(r))
    def test_missing_selector_column(self):
        self.write([(100,16)])
        with self.assertRaises(ValueError):analyze_csv(self.p,pid=10)
    def test_empty_identity(self):
        self.write([(100,16,'')],(QPC,DURATION,'ProcessID'))
        with self.assertRaises(ValueError):analyze_csv(self.p)
    def test_empty_after_filter(self):
        self.write([(100,16,'10')],(QPC,DURATION,'ProcessID'))
        with self.assertRaises(ValueError):analyze_csv(self.p,pid='20')
    def test_bom(self):
        self.p.write_bytes(('\ufeff'+QPC+','+DURATION+'\n100,16\n').encode())
        self.assertEqual(analyze_csv(self.p)['frame_count'],1)
    def test_cli_json_and_failure(self):
        tool=Path(__file__).resolve().parents[1]/'tools'/'frame_time_report.py'
        self.write([(100,16),(116,40)])
        good=subprocess.run([sys.executable,str(tool),str(self.p)],capture_output=True,text=True)
        self.assertEqual(good.returncode,0);self.assertEqual(json.loads(good.stdout)['frame_count'],2)
        self.write([(100,'NA')])
        bad=subprocess.run([sys.executable,str(tool),str(self.p)],capture_output=True,text=True)
        self.assertEqual(bad.returncode,2);self.assertEqual(bad.stdout,'');self.assertNotIn(str(self.p),bad.stderr)


if __name__=='__main__':unittest.main()
