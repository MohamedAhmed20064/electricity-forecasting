"""XGBoost على التغيّر السنوي (first differences) مش على المستوى الخام.

المشكلة في النسخة القديمة: الشجرة بتتعلم على المستوى نفسه، و«السنة» كانت
من ضمن الخصائص. أي سنة بعد آخر سنة تدريب بتقع برة نطاق اللي الشجرة شافته،
فبترجع نفس الورقة الأخيرة وتطلع توقع ثابت (242.57 في العشر سنين كلهم).

الحل هنا مش تغيير الموديل ولا ضبط عشوائي: بنعلّم الشجرة **الفرق بين سنة
واللي قبلها** (Δy) بدل المستوى، وبناخد سنة كخاصية (تسمح للشجرة تتعلم إن
معدل النمو نفسه بيتغيّر مع الوقت)، وبعدين بنجمع الفرق المتوقع على آخر قيمة
حقيقية. يعني الشجرة بتتوقع «الزيادة السنوية» مش «الاستهلاك»، والزيادة
بتفضل في نطاق اللي اتعلمت عليه فمفيش مشكلة استقراء.
"""
import numpy as np
import pandas as pd
import xgboost as xgb

# الخصائص كلها معروفة قبل السنة اللي بنتوقعها (lags + المستوى السابق)
FEATS = ["year", "d_lag1", "d_lag2", "d_lag3", "level_lag1"]


def _years(index):
    return index.year if hasattr(index, "year") else index


def create_diff_features(s):
    """Δy مع خصائصه: سنة، فروق سابقة، ومستوى السنة اللي قبلها."""
    d = s.diff()
    f = pd.DataFrame(index=s.index)
    f["year"] = _years(s.index)
    f["d_lag1"] = d.shift(1)
    f["d_lag2"] = d.shift(2)
    f["d_lag3"] = d.shift(3)
    f["level_lag1"] = s.shift(1)
    return f.assign(y=d).dropna()


class XGBForecaster:
    """نفس الهايبربارامترز القديمة بالظبط — الفرق في الهدف والخصائص بس."""

    def __init__(self):
        self.m = xgb.XGBRegressor(n_estimators=150, max_depth=4, learning_rate=0.05, random_state=42)

    def fit(self, s, y=None):
        f = create_diff_features(s)
        if len(f) > 0:
            self.m.fit(f[FEATS], f["y"])
        return self

    def predict(self, history, horizon):
        vals = list(history.astype(float).values)
        last_year = int(_years(history.index)[-1])
        if len(vals) < 4:
            return np.repeat(vals[-1], horizon)
        out = []
        for i in range(1, horizon + 1):
            d1, d2, d3 = vals[-1] - vals[-2], vals[-2] - vals[-3], vals[-3] - vals[-4]
            row = {"year": last_year + i, "d_lag1": d1, "d_lag2": d2, "d_lag3": d3,
                   "level_lag1": vals[-1]}
            step = float(self.m.predict(pd.DataFrame([row])[FEATS])[0])
            p = max(0.0, vals[-1] + step)      # الاستهلاك مينفعش يبقى سالب
            out.append(p)
            vals.append(p)
        return np.array(out)
