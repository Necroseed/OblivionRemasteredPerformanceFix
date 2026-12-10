"""R394 scratch reference; no capture or product integration. Explicit trust boundary.
The caller supplies independently verified expected pins and a controlled-run receipt;
passing self-reported data as the authority defeats this contract. No cryptographic
attestation against a malicious same-user process is claimed.
"""
from collections import Counter, defaultdict
import hashlib, json, re

HEX = re.compile(r'[0-9a-f]{64}\Z')
PIN_FIELDS = ('sampler_source_sha256','launcher_source_sha256')
IDENTITY = ('session_id','pid','process_created_filetime','qpc_frequency','exe_sha256','dll_sha256')


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def gate_v2_synthetic(receipt, expected_pins, actual_attempt_counts):
    # R393's actual V2 backend remains forbidden for observed game capture.
    require(receipt.get('capture_kind') == 'SYNTHETIC_TEST', 'V2 observed route blocked')
    require(set(expected_pins) == set(PIN_FIELDS), 'missing external pin set')
    for k in PIN_FIELDS:
        v = expected_pins[k]
        require(isinstance(v,str) and HEX.fullmatch(v) and receipt.get(k)==v, 'source pin mismatch')
    tids = [t['tid'] for t in receipt.get('threads',[])]
    require(bool(tids) and len(set(tids))==len(tids), 'invalid thread inventory')
    require(set(actual_attempt_counts)==set(tids) and all(type(n) is int and n>0 for n in actual_attempt_counts.values()), 'selected thread without attempts')
    require(receipt.get('attempt_count')==sum(actual_attempt_counts.values()), 'attempt coverage mismatch')
    return 'SYNTHETIC_CONSISTENCY_ONLY'


def bind_etw(receipt, authority, meta, events_bytes, *, expected_kind):
    """Reference reader gate for a future non-suspending backend.
    authority must be loaded separately from the independently pinned qualification
    package + actual supervised launch evidence, NOT accepted from capture directory.
    This checks binding, not that ETW or the launcher actually ran.
    """
    require(expected_kind in ('SYNTHETIC_TEST','CONTROLLED_NATIVE','OBSERVED_CAPTURE'), 'bad expected kind')
    require(receipt.get('schema')=='OPF_ETW_CPU_PROFILE_1', 'wrong schema')
    require(receipt.get('capture_kind')==expected_kind==authority.get('capture_kind'), 'capture kind mismatch')
    for k in IDENTITY:
        require(k in meta and receipt.get(k)==meta[k]==authority.get(k) and type(receipt[k]) is type(meta[k]), 'identity mismatch: '+k)
    require(type(meta['qpc_frequency']) is int and meta['qpc_frequency']>0, 'bad QPF')
    require(receipt.get('clock')=='RAW_QPC_TICKS' and receipt.get('qpf_before')==receipt.get('qpf_after')==meta['qpc_frequency'], 'clock mismatch')
    for k in PIN_FIELDS+('executed_binary_sha256',):
        v=authority.get(k)
        require(isinstance(v,str) and HEX.fullmatch(v) and receipt.get(k)==v,'source/binary pin mismatch')
    require(receipt.get('events_sha256')==authority.get('events_sha256')==sha(events_bytes), 'event bytes mismatch')
    require(receipt.get('launch_id') and receipt['launch_id']==authority.get('launch_id'), 'launch binding mismatch')
    require(receipt.get('start_qpc')==authority.get('start_qpc') and receipt.get('end_qpc')==authority.get('end_qpc'), 'capture bounds mismatch')
    lo,hi=receipt['start_qpc'],receipt['end_qpc']
    require(type(lo) is int and type(hi) is int and meta['qpc_anchor']<=lo<hi, 'bad bounds')
    if expected_kind!='SYNTHETIC_TEST':
        require(authority.get('supervised_native_execution') is True and authority.get('source_pins_verified') is True and authority.get('backend')=='ETW_NO_MANUAL_SUSPEND', 'no independent execution receipt')
        require(receipt.get('stop_status')=='OWN_SESSION_STOPPED' and authority.get('stop_status')==receipt['stop_status'], 'unclean trace stop')
        require(all(type(receipt.get(k)) is int and receipt[k]==authority.get(k)==0 for k in ('events_lost','log_buffers_lost','realtime_buffers_lost','local_overflow')), 'loss or unknown coverage')
    return lo,hi


def correlate(samples, walks, *, pid, live_threads, lo, hi):
    """Join original timestamp plus TID/creation. Never nearest-neighbor-match.
    Input adapters must independently validate native payload schemas and image map.
    Excludes duplicate/ambiguous keys, foreign process and reused TIDs; no time weighting.
    live_threads: {(tid,creation): (begin_qpc,end_qpc)} for verified lifetime.
    """
    groups=defaultdict(list); stacks=defaultdict(list); counts=Counter()
    def key(x):
        if x.get('pid')!=pid:
            counts['foreign']+=1; return None
        t=x.get('tid'); c=x.get('creation'); q=x.get('qpc')
        require(type(t) is int and type(c) is int and type(q) is int, 'noninteger key')
        interval=live_threads.get((t,c))
        if not interval or not (lo<=q<hi and interval[0]<=q<interval[1]):
            counts['outside_or_generation']+=1; return None
        return (q,t,c)
    for x in samples:
        k=key(x)
        if k is not None: groups[k].append(x)
    for x in walks:
        k=key(x)
        if k is not None: stacks[k].append(x)
    rows=[]
    for k,xs in sorted(groups.items()):
        ys=stacks.pop(k,[])
        if len(xs)!=1 or len(ys)>1:
            counts['ambiguous']+=1;continue
        if not ys:
            counts['unmatched_sample']+=1;continue
        if not ys[0].get('user_frames'):
            counts['no_user_frames']+=1;continue
        rows.append((k,xs[0]['ip_rva'],tuple(ys[0]['user_frames'])))
        counts['matched']+=1
    counts['unmatched_walk']+=sum(map(len,stacks.values()))
    coverage={t:sum(1 for k,_,_ in rows if k[1:]==t) for t in live_threads}
    return rows,dict(counts),coverage
