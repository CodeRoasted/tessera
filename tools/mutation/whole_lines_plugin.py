"""The pytest half of whole_lines.py: names the running test, and records its seconds and its failure."""
import json
import os
import time

import whole_lines
import pytest


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    whole_lines.switch(item.nodeid)
    t = time.time()
    yield
    with open(os.environ["WHOLE_LINES_OUT"] + "/times", "a") as f:
        f.write(json.dumps([item.nodeid, time.time() - t]) + "\n")


def pytest_runtest_logreport(report):
    if report.failed:
        with open(os.environ["WHOLE_LINES_OUT"] + "/failed", "a") as f:
            f.write(report.nodeid + "\n")
