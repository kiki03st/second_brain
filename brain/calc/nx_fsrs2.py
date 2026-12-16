"""Due-first review policies for the nx-fsrs2 experiment (second FSRS attempt).

Experiment only: nothing in brain/run.py, the CLI or the roles uses this module.

Reuses the schedulers, the hidden-model simulation and the calibration rule of
brain/calc/nx_fsrs.py. Adds the standard "due-first" policy: an item is due when its
predicted retrievability is <= the threshold (0.9); review up to k due items, highest
predicted retrievability first (rescue the ones still likely recalled); leave the rest
of the budget unused when fewer than k are due. Pure and deterministic: no clock, no
file IO, no global state.
"""

from brain.calc.nx_fsrs import FSRSScheduler, MemoryBankScheduler

DUE_THRESHOLD = 0.9


def due_first(predicted, k, threshold=DUE_THRESHOLD):
    """Up to k keys with predicted <= threshold, highest predicted first; ties go to
    the lowest key. predicted: {key: predicted retrievability}."""
    due = [(-p, key) for key, p in predicted.items() if p <= threshold]
    return [key for _, key in sorted(due)[:k]]


class FSRSDueFirstScheduler(FSRSScheduler):
    name = "fsrs due-first"

    def __init__(self, threshold=DUE_THRESHOLD):
        super().__init__(desired_retention=threshold)
        self.threshold = threshold

    def pick(self, run, candidates, k):
        return due_first({i: self.predict(i, run) for i in candidates}, k, self.threshold)


class MemoryBankDueFirstScheduler(MemoryBankScheduler):
    name = "memorybank due-first"

    def __init__(self, threshold=DUE_THRESHOLD):
        super().__init__()
        self.threshold = threshold

    def pick(self, run, candidates, k):
        return due_first({i: self.predict(i, run) for i in candidates}, k, self.threshold)


def window_reviews(reviews, first, last):
    """The reviews (run, item, predicted, passed) with first <= run <= last."""
    return [rv for rv in reviews if first <= rv[0] <= last]
