"""Generic test helpers for the loopback preview: a fake monotonic clock and an SSE frame reader."""

import json


class FakeClock:
    """Monotonic seconds, advanced by the test."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, s):
        self.now += s


def read_sse(resp, until):
    """Parse SSE frames from an http.client response until ``until(frames)`` is true."""
    frames, cur = [], {}
    while True:
        line = resp.fp.readline().decode("utf-8")
        if line == "":
            return frames
        line = line.rstrip("\n")
        if line == "":
            if "data" in cur:  # a block without data (e.g. retry only) dispatches no event
                cur["data"] = json.loads(cur["data"])
                frames.append(cur)
                cur = {}
                if until(frames):
                    return frames
            continue
        if line.startswith(":"):
            continue
        k, _, v = line.partition(":")
        cur[k] = v[1:] if v.startswith(" ") else v
