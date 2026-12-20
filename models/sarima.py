import sys
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX
from models.naive import naive_forecast

LAST_ERROR = None   # آخر خطأ وقع جوه الموديل ده (الفولباك على naive بيسجله هنا)

def sarima_forecast(history, horizon):
    try:
        y = history.iloc[-30:] # أحدث 30 سنة
        # statsmodels 0.15 بيرفض يعمل forecast على فهرس مش زمني (سنين أرقام)
        # وبيرجع للـ naive بصمت، فبنبني فهرس زمني هنا لو مش موجود
        if not isinstance(y.index, pd.DatetimeIndex):
            first = int(y.index[0])
            y = pd.Series(y.values, index=pd.date_range(f"{first}-01-01", periods=len(y), freq="YS"))
        m = SARIMAX(y, order=(1, 1, 1)).fit(disp=False)
        return m.forecast(horizon).values
    except Exception as _e:
        global LAST_ERROR
        LAST_ERROR = f"{type(_e).__name__}: {_e}"
        print(f"[models.sarima] وقع خطأ فرجع naive: {LAST_ERROR}", file=sys.stderr)
        return naive_forecast(history, horizon)
