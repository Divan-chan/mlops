import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as dates

def draw():
    df = pd.read_csv('artifacts/predictions.csv', parse_dates=['date'])
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11,5.8), sharex=True, height_ratios=[2.5,1])
    fig.subplots_adjust(left=.085, right=.97, top=.8, bottom=.10, hspace=.16)
    fig.text(.085,.927,'Продажи сигарет в Канаде', fontsize=18, weight='bold', color='#16334b')
    fig.text(.085,.87,'Прогноз на один месяц   /   с августа 2021 по декабрь 2025   /   млн стиков', color='#475e72')
    top.plot(df.date, df.actual, color='#152d48', lw=2, label='Факт')
    top.plot(df.date, df.candidate, color='#00877e', lw=2, label='Ridge')
    top.plot(df.date, df.baseline, color='#a9a2a3', lw=1.2, ls='--', label='Год назад')
    top.legend(ncol=3, loc='upper right', frameon=False)
    diff = df.candidate-df.actual
    bottom.bar(df.date, diff, width=21, color=['#c15a32' if v>0 else '#007d79' for v in diff])
    bottom.axhline(0, color='#132a43', lw=.8)
    bottom.set_title('Ошибка Ridge   /   прогноз минус факт', loc='left', fontsize=10)
    bottom.xaxis.set_major_locator(dates.MonthLocator(bymonth=[1,7]))
    bottom.xaxis.set_major_formatter(dates.DateFormatter('%m.%Y'))
    for ax in [top,bottom]:
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, labelcolor='#475e72')
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#e3eaf0')
        ax.margins(x=.01)
    fig.savefig('artifacts/forecast.png', dpi=150)

if __name__ == '__main__':
    draw()
