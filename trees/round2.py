import numpy as np
from evaluate import run


def compare(train, test):
    logd, logh, logv = np.log(train).T
    center = logd.mean()
    x = logd - center
    design = np.column_stack([np.ones(len(train)), x, x*x, logh])
    point = np.log(test[0]) - center
    row = np.array([1., point, point*point, np.log(test[1])])
    predictions = []
    for cols in (3, 4):
        beta, _, rank, _ = np.linalg.lstsq(design[:, :cols], logv, rcond=None)
        assert rank == cols
        predictions.append(np.exp(row[:cols] @ beta))
    return predictions


if __name__ == "__main__":
    run("C2", compare)

