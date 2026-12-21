from datetime import datetime
from pathlib import Path
from airflow.decorators import dag
from airflow.operators.bash import BashOperator

@dag(dag_id='monthly_sales', start_date=datetime(2022,1,1), schedule=None, catchup=False, max_active_runs=1)
def monthly_sales():
    root = Path(__file__).resolve().parents[1]
    stages = []
    for name in ['prepare','evaluate','validate','publish']:
        task = BashOperator(task_id=name, cwd=str(root), bash_command='"$MODEL_PYTHON" pipeline.py '+name,
                            append_env=True, env={'TRACK':'1','RELEASE':"{{ 'broken' if dag_run.conf.get('broken') else 'candidate' }}"})
        stages.append(task)
    stages[0] >> stages[1] >> stages[2] >> stages[3]

if __name__ != '__main__':
    monthly_sales()
