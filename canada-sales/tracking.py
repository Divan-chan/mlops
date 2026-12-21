import os
import mlflow
from model import folder, read

def setup():
    path = (folder()/'mlflow.db').resolve().as_posix()
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI', 'sqlite:///'+path))
    name = 'canada-sales'
    if not mlflow.get_experiment_by_name(name):
        mlflow.create_experiment(name, artifact_location=(folder()/'runs').resolve().as_uri())
    mlflow.set_experiment(name)

def record(data, model):
    setup()
    runs = {}
    for name, score in data['scores'].items():
        with mlflow.start_run(run_name=name) as run:
            runs[name] = run.info.run_id
            mlflow.set_tags({'commit':data['commit'], 'python':data['python'], 'command':'python pipeline.py evaluate',
                             'eval':data['inputs']['test'], 'source':data['inputs']['files']['1610004401_databaseLoadingData.csv']})
            mlflow.log_params(read('gate.json'))
            mlflow.log_metric('mae', score)
            mlflow.log_dict(data['inputs'], 'versions.json')
            for path in ['requirements.txt','tracking.txt','model.py','eval/cases.jsonl',folder()/'predictions.csv']:
                mlflow.log_artifact(str(path))
            if name == 'candidate':
                mlflow.log_params(model.get_params())
                mlflow.set_tag('sha256', data['model'])
                mlflow.sklearn.log_model(model, 'model', pip_requirements='requirements.txt')
                mlflow.log_artifact(str(folder()/'candidate.joblib'))
            else:
                mlflow.log_param('rule', 'lag12' if name == 'baseline' else 'zero')
    return runs

def register(run, sha):
    setup()
    if mlflow.get_run(run).data.tags['sha256'] != sha:
        raise ValueError('Неверная версия модели')
    version = mlflow.register_model(f'runs:/{run}/model', 'monthly-sales')
    return version.version
