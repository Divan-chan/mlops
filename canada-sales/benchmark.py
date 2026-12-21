import pandas as pd
from model import windows, train, predict, read

def compare():
    df = windows().loc[:read('gate.json')['train_end']]
    rows = []
    for end in [len(df)-36, len(df)-24, len(df)-12]:
        a, b = df.iloc[:end], df.iloc[end:end+12]
        for alpha in [None, 0.1, 1, 10]:
            model = None if alpha is None else train(a, alpha)
            pred = predict(model, b.index, b.iloc[:,:12].values)
            name = 'SeasonalNaive' if alpha is None else f'Ridge {alpha}'
            rows.append([a.index[-1], b.index[0], b.index[-1], name, (b.actual-pred).abs().mean()])
    result = pd.DataFrame(rows, columns=['train_end','start','end','model','mae'])
    result.to_csv('artifacts/validation.csv', index=False)
    print(result.groupby('model').mae.mean().sort_values())

if __name__ == '__main__':
    compare()
