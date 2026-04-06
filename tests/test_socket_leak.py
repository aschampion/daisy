"""Test that TCP server sockets are properly closed between blockwise runs.

When run_blockwise() is called multiple times in the same process, the
TCPServer listening sockets must be closed on each run's cleanup. Otherwise
FDs accumulate and eventually exhaust the process's FD limit.
"""

import os

from daisy.tcp import TCPServer


def _count_open_fds():
    """Count open file descriptors for the current process."""
    # Works on both macOS (/dev/fd) and Linux (/proc/self/fd)
    for fd_dir in ("/dev/fd", "/proc/self/fd"):
        if os.path.isdir(fd_dir):
            return len(os.listdir(fd_dir))
    raise RuntimeError("Cannot count open FDs on this platform")


def test_tcpserver_listening_socket_closed_on_disconnect():
    """TCPServer.disconnect() must close listening sockets.

    Creates and disconnects TCPServer instances in a loop. If listening
    sockets leak, the FD count grows linearly. With proper cleanup it
    stays bounded.
    """
    # Warm up: first TCPServer creates the IOLoop singleton + asyncio
    # selector, adding a fixed FD overhead (~7 on macOS).
    warmup = TCPServer()
    warmup.disconnect()

    baseline = _count_open_fds()
    iterations = 20

    for _ in range(iterations):
        server = TCPServer()
        server.disconnect()

    after = _count_open_fds()

    # After warm-up, FD count should stay bounded. Any growth means
    # listening sockets are leaking.
    leaked = after - baseline
    assert leaked <= 2, (
        f"Leaked {leaked} FDs after {iterations} TCPServer create/disconnect cycles "
        f"(baseline={baseline}, after={after})"
    )
