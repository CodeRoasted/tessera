"""The pytest half of `mutcov`: names the running test, and records its time and its failure (mutate.py)."""
import json
import os
import time

import mutcov
import pytest


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    mutcov.switch(item.nodeid)
    t = time.time()
    yield
    with open(os.environ["MUTCOV_OUT"] + "/times", "a") as f:
        f.write(json.dumps([item.nodeid, time.time() - t]) + "\n")


def pytest_runtest_logreport(report):
    if report.failed:
        with open(os.environ["MUTCOV_OUT"] + "/failed", "a") as f:
            f.write(report.nodeid + "\n")
