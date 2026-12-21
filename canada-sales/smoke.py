import json
import time
import sys
import urllib.request
import urllib.error
from statistics import mean
from model import save

def call(route, data=None):
    raw = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request('http://127.0.0.1:8000/'+route, raw, {'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as error:
        return error.code, {}

def main(mode):
    for i in range(60):
        try:
            if call('health') == (200, {'ok':True}):
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError('API недоступен')
    version = call('version')[1]['version']
    assert (version == 'baseline') == (mode == 'baseline')
    with open('eval/cases.jsonl', encoding='utf-8') as f:
        cases = [json.loads(line) for line in f]
    times, rows = [], []
    for case in cases:
        start = time.perf_counter()
        status, result = call('predict', case['body'])
        elapsed = (time.perf_counter()-start)*1000
        assert status == case['status']
        if status == 200:
            assert result['version'] == version and result['request_id']
            if mode == 'baseline':
                assert result['sales'] == case['body']['sales'][0]
            times.append(elapsed)
        rows.append(dict(case=case['id'], status=status, ms=round(elapsed,3), **result))
    summary = dict(version=version, valid=len(times), rejected=len(rows)-len(times), mean_ms=round(mean(times),3))
    save('artifacts/smoke_'+mode+'.json', dict(summary=summary, requests=rows))
    print(summary)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv)>1 else 'active')
