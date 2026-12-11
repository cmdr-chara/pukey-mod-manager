import ctypes
import ctypes.wintypes as wt
import json
import threading
from typing import Any, Optional

PIPE_NAME = r"\\.\pipe\BacchusModManagerIPC"

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

kernel32 = ctypes.windll.kernel32
kernel32.CreateFileW.argtypes = [
    wt.LPCWSTR,
    wt.DWORD,
    wt.DWORD,
    wt.LPVOID,
    wt.DWORD,
    wt.DWORD,
    wt.HANDLE,
]
kernel32.CreateFileW.restype = wt.HANDLE
kernel32.WaitNamedPipeW.argtypes = [wt.LPCWSTR, wt.DWORD]
kernel32.WaitNamedPipeW.restype = wt.BOOL
kernel32.WriteFile.argtypes = [
    wt.HANDLE,
    wt.LPCVOID,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    wt.LPVOID,
]
kernel32.WriteFile.restype = wt.BOOL
kernel32.ReadFile.argtypes = [
    wt.HANDLE,
    wt.LPVOID,
    wt.DWORD,
    ctypes.POINTER(wt.DWORD),
    wt.LPVOID,
]
kernel32.ReadFile.restype = wt.BOOL
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CloseHandle.restype = wt.BOOL


class GameIPCClient:
    """Thread-safe Windows Named Pipe client for BacchusFreeCamRooms.dll."""

    def __init__(self, pipe_name: str = PIPE_NAME) -> None:
        self.pipe_name = pipe_name
        self._handle: Optional[int] = None
        self._lock = threading.Lock()
        self._buf = b""

    def is_connected(self) -> bool:
        return self._handle is not None

    def close(self) -> None:
        with self._lock:
            self._close_unlocked()

    def _close_unlocked(self) -> None:
        if self._handle is not None:
            try:
                kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None
        self._buf = b""

    def _ensure_connected_unlocked(self) -> bool:
        if self._handle is not None:
            return True
        if not kernel32.WaitNamedPipeW(self.pipe_name, 50):
            return False
        h = kernel32.CreateFileW(
            self.pipe_name,
            GENERIC_READ | GENERIC_WRITE,
            0,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if h == INVALID_HANDLE_VALUE or h == 0:
            return False
        self._handle = h
        self._buf = b""
        return True

    def send_command(self, payload: dict[str, Any]) -> Optional[dict[str, Any]]:
        raw = (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8")
        with self._lock:
            if not self._ensure_connected_unlocked():
                return None
            written = wt.DWORD(0)
            ok = kernel32.WriteFile(
                self._handle,
                raw,
                len(raw),
                ctypes.byref(written),
                None,
            )
            if not ok or written.value != len(raw):
                self._close_unlocked()
                return None

            chunk = ctypes.create_string_buffer(16384)
            read_bytes = wt.DWORD(0)
            while b"\n" not in self._buf:
                ok = kernel32.ReadFile(
                    self._handle,
                    chunk,
                    len(chunk),
                    ctypes.byref(read_bytes),
                    None,
                )
                if not ok or read_bytes.value == 0:
                    self._close_unlocked()
                    return None
                self._buf += chunk.raw[: read_bytes.value]

            line, _, rest = self._buf.partition(b"\n")
            self._buf = rest
            try:
                return json.loads(line.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                return None
