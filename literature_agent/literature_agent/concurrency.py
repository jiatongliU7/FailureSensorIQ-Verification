"""Bounded scheduling across independent runs; each run's loop stays sequential."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock


def ordered_batch(items, function, workers, store):
    """Return input order; stop claiming jobs after an unexpected exception.

    Each worker reuses its own SQLite connection, with the existing per-operation
    commits. No transaction is held across a model/provider call. In-flight runs
    finish before an error propagates; their normal reports/traces remain saved.
    """
    if type(workers) is not int or not 1 <= workers <= 16:
        raise ValueError('batch_workers must be an integer between 1 and 16')
    if not items: return []
    count = min(workers, len(items))
    if count == 1:
        with store.session():
            return [function(item) for item in items]

    jobs = iter(enumerate(items))
    results = [None] * len(items)
    lock, stopped, failures = Lock(), Event(), []

    def worker():
        index = -1
        try:
            with store.session():
                while True:
                    with lock:
                        if stopped.is_set(): return
                        try: index, item = next(jobs)
                        except StopIteration: return
                    results[index] = function(item)
        except BaseException as exc:
            with lock:
                failures.append((index, exc))
                stopped.set()

    # Only count worker futures are submitted, not a future for every relation.
    with ThreadPoolExecutor(max_workers=count, thread_name_prefix='literature-batch') as pool:
        try:
            futures = [pool.submit(worker) for _ in range(count)]
            for future in futures: future.result()
        except BaseException:
            # A caller interrupt or executor failure also stops further dispatch.
            stopped.set()
            raise
    if failures:
        raise min(failures, key=lambda x: x[0])[1]
    return results
