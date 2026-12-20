"""LSTM على التغيّر السنوي (first differences).

السلسلة السنوية مش ساكنة (فيها اتجاه)، وتدريب LSTM على المستوى الخام
بيدي توقعات بتنهار أو بتقلب، وبتتغير كتير مع الـ seed.
هنا الموديل بيتدرّب على الفرق بين سنة واللي قبلها، والتوقع بيتبني بجمع
الفروق المتوقعة على آخر قيمة حقيقية.
"""
import sys
import numpy as np
from models.naive import naive_forecast

LAST_ERROR = None   # آخر خطأ وقع جوه الموديل ده (الفولباك على naive بيسجله هنا)

LOOKBACK = 5


class LSTMForecaster:
    def __init__(self, horizon=3, epochs=200, seed=42):
        self.horizon, self.epochs, self.seed = horizon, epochs, seed

    def fit(self, s, y=None):
        from tensorflow import keras
        v = np.asarray(s.values, float)
        self.last = float(v[-1])
        d = np.diff(v)
        self.mu = float(d.mean())
        self.sd = float(d.std()) or 1.0
        z = (d - self.mu) / self.sd

        xs, ys = [], []
        for i in range(LOOKBACK, len(z) - self.horizon + 1):
            xs.append(z[i - LOOKBACK:i])
            ys.append(z[i:i + self.horizon])

        self.ok = len(xs) > 0
        if not self.ok:
            return self

        keras.utils.set_random_seed(self.seed)
        self.m = keras.Sequential([
            keras.layers.Input((LOOKBACK, 1)),
            keras.layers.LSTM(16),
            keras.layers.Dense(self.horizon),
        ])
        self.m.compile(optimizer="adam", loss="mae")
        self.m.fit(np.array(xs)[..., None], np.array(ys), epochs=self.epochs, batch_size=8, verbose=0)
        self.z_last = z[-LOOKBACK:]
        return self

    def predict(self, history, horizon, country_name=None, anchor=True):
        try:
            if not getattr(self, "ok", False):
                return naive_forecast(history, horizon)
            steps = self.m.predict(self.z_last.reshape(1, LOOKBACK, 1), verbose=0)[0][:horizon]
            out = self.last + np.cumsum(steps * self.sd + self.mu)
            out = np.maximum(out, 0.0)
            # ربط أول نقطة بآخر قيمة حقيقية (لو الاتنين مش نفس السلسلة)
            if anchor:
                out = out + (float(history.iloc[-1]) - self.last)
            return out
        except Exception as _e:
            global LAST_ERROR
            LAST_ERROR = f"{type(_e).__name__}: {_e}"
            print(f"[models.lstm] وقع خطأ فرجع naive: {LAST_ERROR}", file=sys.stderr)
            return naive_forecast(history, horizon)
