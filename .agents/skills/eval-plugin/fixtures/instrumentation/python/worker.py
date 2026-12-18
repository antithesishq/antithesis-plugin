import os
import time

try:
    from antithesis.assertions import reachable
except ImportError:  # the SDK is optional

    def reachable(message, details):
        pass


def step(i):
    if i % 3 == 0:
        reachable("python branch 0", {})
    elif i % 3 == 1:
        reachable("python branch 1", {})
    else:
        reachable("python branch 2", {})


# Takes one branch per step, in turn, every 50 ms: forever, or for $ITERATIONS steps.
reachable("python started", {})
n = int(os.environ.get("ITERATIONS") or 0)
i = 0
while n == 0 or i < n:
    step(i)
    time.sleep(0.05)
    i += 1
