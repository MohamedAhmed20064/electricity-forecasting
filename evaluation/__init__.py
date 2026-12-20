"""حزمة التقييم: مقاييس، تشغيل الموديلات بنفس منطق التطبيق، اختبار خلفي، دلالة إحصائية،
جودة بيانات، وتحليل حساسية.

Evaluation package: metrics, one canonical dispatch to the project's models, an
expanding-origin backtest of the path the app actually ships, paired significance
tests, a data-quality audit and sensitivity checks.

Every number produced here is written to results/ by run_evaluation.py, and the
tests in tests/ check the parts that can be checked mechanically.
"""

__all__ = ["metrics", "harness", "backtest", "significance", "data_quality", "sensitivity"]