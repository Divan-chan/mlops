from datetime import date
from time import perf_counter
from uuid import uuid4
import json
import os
import joblib
from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, field_validator
from model import digest, folder, predict, read

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')
    month: date
    sales: list[StrictFloat] = Field(min_length=12, max_length=12)

    @field_validator('month', mode='before')
    @classmethod
    def check_month(cls, value):
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value or not value.endswith("-01"):
            raise ValueError('Укажите первое число месяца YYYY-MM-01')
        return value

    @field_validator('sales')
    @classmethod
    def check_sales(cls, values):
        if not all(0.001 <= v <= 10000 for v in values):
            raise ValueError('Нужны продажи от 0.001 до 10000 млн стиков')
        return values

class Output(BaseModel):
    sales: float
    version: str
    request_id: str

def create_app():
    app = FastAPI(title='Canada cigarette sales')
    version = os.getenv('MODEL_VERSION','active')
    model = None
    if version != 'baseline':
        if version != 'active':
            raise ValueError('Допустимы active и baseline')
        version = read(folder()/'active.json')['model']
        path = folder()/(version+'.joblib')
        if digest(path) != version:
            raise ValueError('Неверная версия')
        model = joblib.load(path)

    @app.middleware('http')
    async def log(request, call_next):
        start = perf_counter()
        request.state.id = uuid4().hex
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers['X-Request-ID'] = request.state.id
            return response
        finally:
            row = dict(request_id=request.state.id, version=version, status=status,
                       route=request.scope['route'].path if 'route' in request.scope else 'unknown',
                       ms=round((perf_counter()-start)*1000,3), result=getattr(request.state,'result',None),
                       inference_ms=getattr(request.state,'elapsed',None))
            print(json.dumps(row), flush=True)

    @app.get('/health')
    def health():
        return {'ok':True}

    @app.get('/version')
    def info():
        return {'version':version}

    @app.post('/predict')
    def forecast(data: Input, request: Request) -> Output:
        start = perf_counter()
        request.state.result = float(predict(model, [data.month], [data.sales])[0])
        request.state.elapsed = round((perf_counter()-start)*1000,3)
        return Output(sales=request.state.result, version=version, request_id=request.state.id)

    return app
