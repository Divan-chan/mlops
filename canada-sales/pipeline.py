import os
import sys
import subprocess
from pathlib import Path
import joblib
import pandas as pd
from model import digest, folder, predict, read, save, train, windows

def commit():
    if os.getenv('GIT_SHA'):
        return os.environ['GIT_SHA']
    try:
        return subprocess.check_output(['git','rev-parse','HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return 'local'

def versions():
    paths = ['data/1610004401_databaseLoadingData.csv','eval/cases.jsonl','gate.json','model.py','pipeline.py',
             'app.py','tracking.py','requirements.txt','tracking.txt','airflow.txt','dags/sales.py']
    return {Path(p).name: digest(p) for p in paths}

def prepare():
    root = folder()
    root.mkdir(exist_ok=True, parents=True)
    rules = read('gate.json')
    df = windows()
    train_data = df.loc[:rules['train_end']]
    test = df.loc[df.index > rules['train_end']].loc[:rules['test_end']]
    if len(train_data) != 199 or len(test) != 53:
        raise ValueError('Недостаточно данных')
    train_data.to_csv(root/'train.csv')
    test.to_csv(root/'test.csv')
    save(root/'input.json', dict(files=versions(), train=digest(root/'train.csv'), test=digest(root/'test.csv')))
    print('Train', len(train_data), 'Test', len(test))

def evaluate():
    root = folder()
    info = read(root/'input.json')
    if info != dict(files=versions(), train=digest(root/'train.csv'), test=digest(root/'test.csv')):
        raise ValueError('Повторите prepare')
    a, b = [pd.read_csv(root/name, index_col='date', parse_dates=True) for name in ['train.csv','test.csv']]
    model = train(a)
    joblib.dump(model, root/'candidate.joblib')
    result = b[['actual']].copy()
    result['baseline'] = b.lag12
    result['candidate'] = predict(model, b.index, b.iloc[:, :12].values)
    result['broken'] = 0
    result.to_csv(root/'predictions.csv')
    scores = {name: float((result.actual-result[name]).abs().mean()) for name in ['baseline','candidate','broken']}
    data = dict(scores=scores, inputs=info, model=digest(root/'candidate.joblib'), commit=commit(),
                predictions=digest(root/'predictions.csv'), python=sys.version.split()[0], runs={})
    if os.getenv('TRACK') == '1':
        from tracking import record
        data['runs'] = record(data, model)
    save(root/'scores.json', data)
    print(scores)

def allowed(scores, rules, name):
    return name in ('candidate','broken') and 0 <= scores[name] <= min(rules['limit'], scores['baseline']*rules['max_ratio_to_baseline'])

def validate():
    root = folder()
    data = read(root/'scores.json')
    name = os.getenv('RELEASE','candidate')
    if not allowed(data['scores'], read('gate.json'), name):
        raise ValueError('BLOCK: MAE exceeds the release limit')
    if name != 'candidate' or data['inputs']['files'] != versions() or data['model'] != digest(root/'candidate.joblib'):
        raise ValueError('Изменились файлы выпуска')
    if data['predictions'] != digest(root/'predictions.csv'):
        raise ValueError('Изменились прогнозы')
    print('PASS', name)
    return data

def publish():
    data = validate()
    root = folder()
    path = root/(data['model']+'.joblib')
    if not path.exists():
        path.write_bytes((root/'candidate.joblib').read_bytes())
    if digest(path) != data['model']:
        raise ValueError('Проверка модели не пройдена')
    if os.getenv('TRACK') == '1':
        from tracking import register
        data['registry'] = register(data['runs']['candidate'], data['model'])
    save(root/'active.json', data)
    print('Published', data['model'])

def main(steps):
    actions = dict(prepare=prepare, evaluate=evaluate, validate=validate, publish=publish)
    for name in steps or actions:
        actions[name]()

if __name__ == '__main__':
    main(sys.argv[1:])
