"""
Download the files of several components at the same time.

Only the downloads are done in advance. The components are created one at a time and in
order, as several ones can have the same footprint.
"""

import logging
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from itertools import islice

from . import download

# Number of requests at the same time
MAX_DOWNLOADS = 8
# The 3D models can be large, so only the ones of the next components are in memory
COMPONENTS_IN_ADVANCE = 8


def in_advance(part_numbers, start_downloads):
    """
    Yield the part numbers in order, once all their downloads are started.

    start_downloads(part_number, start) has to call start(url) for each file of the
    component. It can read the first files to know the next ones, with `download.get`.
    """
    remaining = iter(part_numbers)
    waiting = deque()
    planners = ThreadPoolExecutor(COMPONENTS_IN_ADVANCE)
    pool = ThreadPoolExecutor(MAX_DOWNLOADS)
    try:
        while True:
            for part_number in islice(remaining, COMPONENTS_IN_ADVANCE - len(waiting)):
                plan = planners.submit(_start_all, pool, part_number, start_downloads)
                waiting.append((part_number, plan))
            if not waiting:
                return
            # `plan` keeps the downloaded data until the component is created
            part_number, plan = waiting.popleft()
            plan.result()
            yield part_number
    finally:
        # Do not start the other downloads after an interruption
        pool.shutdown(wait=False)
        for _, plan in waiting:
            plan.cancel()
        planners.shutdown(wait=False)


def _start_all(pool, part_number, start_downloads):
    """Start all the downloads of a component, and return their Futures"""
    futures = []
    try:
        start_downloads(
            part_number, lambda url: futures.append(download.start(pool, url))
        )
    except Exception as e:
        # The error is reported when this component is created
        logging.debug(f"downloads of {part_number} not started : {e!r}")
    return futures
