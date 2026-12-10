#!/usr/bin/env python3
"""Optional trusted-runner adapter for explicitly authorized Python unittest tests.
Discover tests or run an explicit list. Never execute from a receipt or policy.
Use 'list' to produce an inventory for independent review, not automatic authority.
"""
import argparse
import json
from pathlib import Path
import sys
import unittest


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):yield from flatten(test)
        else:yield test


class MarkerResult(unittest.TextTestResult):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw);self.outcomes={};self.order=[]
    def startTest(self,test):
        super().startTest(test);self.order.append(test.id());self.outcomes[test.id()]='NOT_RUN'
    def addSuccess(self,test):super().addSuccess(test);self._set(test,'PASS')
    def addFailure(self,test,err):super().addFailure(test,err);self._set(test,'FAIL')
    def addError(self,test,err):super().addError(test,err);self._set(test,'FAIL')
    def addSkip(self,test,reason):
        super().addSkip(test,reason)
        parent=getattr(test,'test_case',test);self._set(parent,'PARTIAL' if parent is not test else 'NOT_RUN')
    def addExpectedFailure(self,test,err):super().addExpectedFailure(test,err);self._set(test,'PARTIAL')
    def addUnexpectedSuccess(self,test):super().addUnexpectedSuccess(test);self._set(test,'FAIL')
    def addSubTest(self,test,subtest,err):
        super().addSubTest(test,subtest,err)
        if err is not None:self._set(test,'FAIL')
    def stopTest(self,test):
        super().stopTest(test)
    def _set(self,test,status):
        key=test.id();old=self.outcomes.get(key)
        if old=='FAIL' or (old=='PARTIAL' and status=='PASS'):return
        self.outcomes[key]=status
        if key not in self.order:self.order.append(key)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['list','run']);p.add_argument('--start-dir',required=True);p.add_argument('--pattern',default='test*.py');a=p.parse_args()
    root=Path(a.start_dir).resolve()
    if not root.is_dir():p.error('test directory missing')
    suite=unittest.defaultTestLoader.discover(str(root),pattern=a.pattern);ids=[t.id() for t in flatten(suite)]
    if not ids or len(ids)!=len(set(ids)) or unittest.defaultTestLoader.errors:
        print(json.dumps({'status':'BLOCKED','reason':'empty, duplicate or discovery-error test inventory'}));return 2
    if a.mode=='list':print(json.dumps({'status':'DISCOVERY_ONLY_NOT_AUTHORITY','test_ids':ids},sort_keys=True));return 0
    result=unittest.TextTestRunner(verbosity=2,resultclass=MarkerResult).run(suite)
    # Omitted tests (e.g. setUpClass skip) remain NOT_RUN; suite-level failures
    # are represented by nonzero exit; unexpected IDs cannot make a PASS.
    for tid in ids:
        print('OBV_COVERAGE\t'+tid+'\t'+result.outcomes.get(tid,'NOT_RUN'))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':raise SystemExit(main())
