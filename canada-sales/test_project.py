import os
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import pandas as pd
from app import create_app
from model import folder, read, windows, series
from pipeline import allowed, publish, validate

class Tests(unittest.TestCase):
    def test_api(self):
        client = TestClient(create_app())
        self.assertEqual(client.get('/health').json(), {'ok':True})
        self.assertEqual(client.get('/version').json()['version'], read(folder()/'active.json')['model'])

    def test_cases(self):
        result = pd.read_csv(folder()/'predictions.csv', index_col='date')
        with open('eval/cases.jsonl', encoding='utf-8') as file:
            cases = [json.loads(line) for line in file]
        self.assertEqual(len({case['id'] for case in cases}), 20)
        for version, name in [('active','candidate'),('baseline','baseline')]:
            with patch.dict(os.environ, MODEL_VERSION=version):
                client = TestClient(create_app())
            for case in cases:
                with self.subTest(case=case['id'], version=version):
                    body = case['body']
                    res = client.post('/predict', json=body)
                    self.assertEqual(res.status_code, case['status'])
                    if res.status_code == 200:
                        row = res.json()
                        self.assertEqual(row['request_id'], res.headers['X-Request-ID'])
                        self.assertGreaterEqual(row['sales'], 0)
                        if 'actual' in case:
                            self.assertEqual(case['actual'], result.at[body['month'],'actual'])
                            self.assertEqual(row['sales'], result.at[body['month'],name])

    def test_empty(self):
        with patch('app.predict') as call:
            client = TestClient(create_app())
            self.assertEqual(client.post('/predict').status_code, 422)
            call.assert_not_called()

    def test_bad_input(self):
        client = TestClient(create_app())
        for data in [[1]*5000, [1]*11+['DROP TABLE'], [1]*11+[True], [-1]*12, [10000001]*12]:
            self.assertEqual(client.post('/predict', json=dict(month='2023-01-01',sales=data)).status_code, 422)

    def test_windows(self):
        df = windows()
        raw = series()
        for i in range(1,13):
            self.assertTrue((raw.shift(i).loc[df.index] == df[f'lag{i}']).all())
        self.assertEqual(len(df.loc['2021-08-01':]), 53)

    def test_limits(self):
        rules = read('gate.json')
        for base, score, ok in [(160,150,True),(160,151,False),(130,131,False)]:
            self.assertEqual(allowed(dict(baseline=base,candidate=score), rules, 'candidate'), ok)

    def test_block(self):
        old = read(folder()/'active.json')
        with patch.dict(os.environ, RELEASE='broken'), self.assertRaisesRegex(ValueError,'BLOCK'):
            publish()
        self.assertEqual(old, read(folder()/'active.json'))

    def test_tamper(self):
        with patch('pipeline.digest', return_value='wrong'), self.assertRaises(ValueError):
            validate()
