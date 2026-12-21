FROM python:3.12-slim AS base
WORKDIR /app
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p artifacts
ARG GIT_SHA=local
ENV GIT_SHA=$GIT_SHA
FROM base AS lab
RUN pip install --no-cache-dir -r tracking.txt && python -m venv /opt/air && /opt/air/bin/pip install --no-cache-dir -r airflow.txt
ENV MODEL_PYTHON=/usr/local/bin/python AIRFLOW_HOME=/app/state/airflow AIRFLOW__CORE__LOAD_EXAMPLES=False AIRFLOW__CORE__DAGS_FOLDER=/app/dags
CMD ["sh","-ec","/opt/air/bin/airflow db migrate && /opt/air/bin/python airflow_check.py && python export.py"]
FROM base AS api
RUN python pipeline.py && python -m unittest
CMD ["python","-m","uvicorn","app:create_app","--factory","--host","0.0.0.0","--port","8000","--no-access-log"]
