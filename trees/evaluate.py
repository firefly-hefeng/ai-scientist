"""Paired leave-one-tree-out errors, plus an outer deletion sensitivity analysis."""
from pathlib import Path
import json
import platform
import numpy as np


def run(name, predict_pair):
    root = Path(__file__).resolve().parent
    a = np.loadtxt(root / "trees.csv", delimiter=",", skiprows=1)
    assert a.shape == (31,4) and len(np.unique(a[:,0])) == len(a)
    assert np.isfinite(a).all() and (a[:,1:] > 0).all()

    def loo(rows):
        predictions = []
        for row in rows:
            train = rows[rows[:,0] != row[0], 1:]
            base, candidate = predict_pair(train, row[1:3])
            predictions.append([base, candidate])
        predictions = np.array(predictions)
        assert predictions.shape == (len(rows), 2) and np.isfinite(predictions).all()
        errors = np.abs(predictions - rows[:,3:4])
        mae = errors.mean(axis=0)
        return mae, float(mae[0]-mae[1]), np.column_stack([rows, predictions, errors, errors[:,0]-errors[:,1]])

    mae, delta, details = loo(a)
    deleted = {str(int(i)): loo(a[a[:,0] != i])[1] for i in a[:,0]}
    result = dict(name=name, trees=len(a), mae_base=mae[0], mae_candidate=mae[1], delta=delta,
                  improved=int((details[:,-1] > 0).sum()), worst_deletion=min(deleted.values()),
                  best_deletion=max(deleted.values()), deletion_delta=deleted,
                  python=platform.python_version(), numpy=np.__version__)
    np.savetxt(root / (name+".csv"), details, delimiter=",", comments="",
               header="id,diameter_in,height_ft,volume_ft3,base,candidate,ae_base,ae_candidate,gain")
    (root / (name+".json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print({k:v for k,v in result.items() if k!="deletion_delta"})

