from pathlib import Path
import mlflow
import numpy as np
import pandas as pd
from model import folder, read, save, features
from tracking import setup

def main():
    setup()
    root = folder()
    active = read(root/'active.json')
    version = str(active['registry'])
    model = mlflow.sklearn.load_model('models:/monthly-sales/'+version)
    test = pd.read_csv(root/'test.csv', parse_dates=['date'])
    history = test.iloc[:,1:13].values
    expected = pd.read_csv(root/'predictions.csv').candidate
    result = model.predict(features(test.date,history))*history.mean(axis=1)
    if not np.allclose(expected, np.maximum(0,result).round(3), rtol=0, atol=1e-8):
        raise ValueError('Прогноз из Registry отличается')
    client = mlflow.MlflowClient()
    if client.get_model_version('monthly-sales',version).run_id != active['runs']['candidate']:
        raise ValueError('Неверный run ID')
    summary = []
    for item in read('artifacts/airflow.json')['history']:
        for name, run_id in item['runs'].items():
            run = client.get_run(run_id)
            summary.append(dict(name=name, id=run_id, status=run.info.status, metrics=run.data.metrics,
                                params=run.data.params, commit=run.data.tags['commit'], eval=run.data.tags['eval']))
    save('artifacts/mlflow.json', dict(model='monthly-sales', version=version, checked_rows=len(test), runs=summary))
    save('artifacts/release.json', active)
    for name in ['test.csv','predictions.csv']:
        Path('artifacts',name).write_bytes((root/name).read_bytes())
    print('Registry OK',version,active['runs']['candidate'])

if __name__ == '__main__':
    main()
