"""A connection whose answer is the final one. While a request makes progress, the engine sends its client an interim answer,
`102 Processing`, every 10 s (ADR-3.4). `http.client` skips `100 Continue` alone and gives a `102`, whose body is empty, as the
answer: a test that reads it fails on a machine that needs 10 s for the request, and there alone."""

from __future__ import annotations

import http.client


class _Final(http.client.HTTPResponse):
    def _read_status(self) -> tuple[str, int, str]:
        while True:
            version, status, reason = super()._read_status()
            if status // 100 != 1:
                return version, status, reason
            http.client.parse_headers(self.fp)


class FinalAnswers(http.client.HTTPConnection):
    """An `HTTPConnection` whose `getresponse` reads every interim answer and gives the final one, as the client does."""

    response_class = _Final
