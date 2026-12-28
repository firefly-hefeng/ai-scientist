import numpy as np
from evaluate import run


def compare(train, test):
    logd, logh, logv = np.log(train).T
    design = np.column_stack([np.ones(len(train)), logd, logh])
    row = np.r_[1, np.log(test)]
    predictions = []
    for cols in (2, 3):
        beta, _, rank, _ = np.linalg.lstsq(design[:, :cols], logv, rcond=None)
        assert rank == cols
        predictions.append(np.exp(row[:cols] @ beta))
    return predictions


if __name__ == "__main__":
    run("A1", compare)

