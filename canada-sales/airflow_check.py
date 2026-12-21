import os
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from airflow.models import DagBag

def main():
    bag = DagBag('dags', include_examples=False)
    if bag.import_errors:
        raise RuntimeError(bag.import_errors)
    dag = bag.dags['monthly_sales']
    link = {task.task_id:sorted(task.downstream_task_ids) for task in dag.tasks}
    out = Path('artifacts/airflow.json')
    history = []
    root = Path(os.getenv('STATE_DIR','state'))
    start = datetime.now(timezone.utc) - timedelta(minutes=5)
    for i, bad in enumerate([False, True, False]):
        run = dag.test(execution_date=start+timedelta(minutes=i), run_conf={'broken':bad})
        states = {t.task_id:t.state for t in run.get_task_instances()}
        active = json.loads((root/'active.json').read_text())
        trial = json.loads((root/'scores.json').read_text())
        if bad:
            if states['validate'] != 'failed' or states['publish'] != 'upstream_failed' or active['runs'] != history[-1]['runs']:
                raise RuntimeError('Блокировка не подтверждена')
        elif run.state != 'success' or active['runs'] != trial['runs'] or not active.get('registry'):
            raise RuntimeError('Выпуск не подтверждён')
        history.append(dict(id=run.run_id, tasks=states, runs=trial['runs'], active_run=active['runs']['candidate'],
                            registry=active['registry'], commit=trial['commit'], scores=trial['scores'], model=active['model']))
        out.write_text(json.dumps(dict(graph=link, history=history), indent=2))
    print('Airflow OK', history[-1]['active_run'])

if __name__ == '__main__':
    main()
