import sys
import pandas as pd
from prophet import Prophet
from models.naive import naive_forecast

LAST_ERROR = None   # آخر خطأ وقع جوه الموديل ده (الفولباك على naive بيسجله هنا)

def prophet_forecast(history, horizon):
    try:
        d = history.reset_index()
        d.columns = ["ds", "y"]
        if not pd.api.types.is_datetime64_any_dtype(d['ds']):
            d['ds'] = pd.to_datetime(d['ds'].astype(str) + '-01-01')
            
        # البيانات سنوية (نقطة كل سنة)، فالـ yearly seasonality مش قابلة للتقدير أصلاً
        # وبترجع نفس النتيجة بالظبط؛ مقفولة عشان الكود يقول الحقيقة
        m = Prophet(yearly_seasonality=False, daily_seasonality=False, weekly_seasonality=False)
        m.fit(d)
        fut = m.make_future_dataframe(periods=horizon, freq="YS")
        preds = m.predict(fut)
        return preds["yhat"].iloc[-horizon:].values
    except Exception as _e:
        global LAST_ERROR
        LAST_ERROR = f"{type(_e).__name__}: {_e}"
        print(f"[models.prophet] وقع خطأ فرجع naive: {LAST_ERROR}", file=sys.stderr)
        return naive_forecast(history, horizon)