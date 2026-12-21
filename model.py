import hashlib
import json
import os
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def folder():
    return Path(os.getenv('STATE_DIR', 'state'))

def series():
    df = pd.read_csv('data/1610004401_databaseLoadingData.csv', encoding='utf-8-sig')
    rows = (df.GEO == 'Canada') & (df['Tobacco products'] == 'Cigarettes [2402.20]')
    df = df.loc[rows & (df['Production, sales and inventories activities'] == 'Total sales')].copy()
    if set(df.SCALAR_FACTOR) != {'thousands'} or set(df.VECTOR) != {'v28536414'}:
        raise ValueError('Проверьте показатель и единицы измерения')
    df['date'] = pd.to_datetime(df.REF_DATE, format='%Y-%m')
    y = df.set_index('date').VALUE.sort_index().asfreq('MS') / 1000
    if not y.index.equals(pd.date_range('2004-01-01','2025-12-01',freq='MS')) or not y.gt(0).all():
        raise ValueError('Проверьте даты и объёмы продаж')
    return y

def windows():
    y = series()
    df = pd.DataFrame({f'lag{i}':y.shift(i) for i in range(12,0,-1)})
    df['actual'] = y
    return df.dropna()

def features(dates, sales):
    x = np.asarray(sales, dtype=float)
    avg = x.mean(axis=1)
    month = np.eye(12)[pd.DatetimeIndex(dates).month - 1]
    return np.column_stack([month, x[:,0]/avg, x[:,-1]/avg, x[:,-3:].mean(axis=1)/avg])

def train(df, alpha=0.1):
    x = df.iloc[:,:12].values
    model = Ridge(alpha=alpha, solver='svd')
    return model.fit(features(df.index, x), df.actual.values/x.mean(axis=1))

def predict(model, dates, sales):
    x = np.asarray(sales, dtype=float)
    if model is None:
        return x[:,0]
    ratio = model.predict(features(dates, x))
    return np.maximum(0, ratio*x.mean(axis=1)).round(3)
