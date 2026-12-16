"""Process-local runtime guard: stdio only, with no network or child processes.

This is defense in depth for the fixed lookup implementation, not a sandbox for
untrusted arbitrary Python/native extensions. Nothing evaluates user code.
"""
import sys

_installed = False
_DENIED = {
    "socket.connect", "socket.bind", "socket.sendto", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo",
    "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn",
}


def _audit(event, arguments):
    if event in _DENIED:
        raise PermissionError(f"Offline lookup service forbids {event}")


def install():
    global _installed
    if not _installed:
        sys.addaudithook(_audit)
        _installed = True
