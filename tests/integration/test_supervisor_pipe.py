"""Regression: Windows named-pipe EOF may surface in poll(), not recv()."""
from types import SimpleNamespace

import pytest

from researchradar.supervisor import Supervisor


class PipeEndingInPoll:
    def __init__(self, error, messages=()):
        self.error = error
        self.messages = list(messages)
        self.closed = False

    def poll(self):
        if self.messages:
            return True
        raise self.error

    def recv(self):
        return self.messages.pop(0)

    def close(self):
        self.closed = True


def windows_error(code):
    exc = OSError('simulated Windows named-pipe error')
    exc.winerror = code
    return exc


@pytest.mark.parametrize('code', [109, 232, 233])
def test_poll_eof_preserves_complete_result(code):
    supervisor = Supervisor(SimpleNamespace(), None)
    result = object()
    pipe = PipeEndingInPoll(windows_error(code), [('result', result)])
    supervisor.receiver = pipe
    supervisor._drain()
    assert supervisor.receiver is None and pipe.closed
    assert supervisor.result is result and not supervisor.worker_error
    supervisor._drain()  # subsequent monitor ticks must not poll a dead pipe


def test_poll_eof_without_result_does_not_invent_success():
    supervisor = Supervisor(SimpleNamespace(), None)
    pipe = PipeEndingInPoll(BrokenPipeError('worker disconnected'))
    supervisor.receiver = pipe
    supervisor._drain()
    assert supervisor.receiver is None and pipe.closed
    assert supervisor.result is None


def test_unexpected_poll_error_fails_closed():
    supervisor = Supervisor(SimpleNamespace(), None)
    pipe = PipeEndingInPoll(windows_error(5), [('result', object())])
    supervisor.receiver = pipe
    with pytest.raises(OSError):
        supervisor._drain()
    assert supervisor.receiver is None and pipe.closed
    assert supervisor.worker_error
