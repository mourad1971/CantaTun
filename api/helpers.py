"""Conversion en JSON valide : NaN/inf -> null, Timestamp -> 'YYYY-MM-DD', types numpy -> types Python."""
import math

import numpy as np
import pandas as pd


def clean(obj):
    if obj is pd.NaT or obj is None:
        return None
    if isinstance(obj, pd.DataFrame):
        return clean(obj.reset_index().to_dict(orient="records"))
    if isinstance(obj, pd.Series):
        return clean(obj.to_dict())
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, pd.Timestamp):
        return obj.strftime("%Y-%m-%d")
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        return f if math.isfinite(f) else None
    return obj