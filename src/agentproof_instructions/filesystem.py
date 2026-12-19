"""Guard path traversal using native handles and descriptor-relative opens."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Any

from .model import ScanError

if sys.platform == "win32":

    @contextmanager
    def windows_handle(path: Path, *, directory: bool) -> Iterator[int]:
        import ctypes
        from ctypes import wintypes

        class AttributeTag(ctypes.Structure):
            _fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        create = kernel.CreateFileW
        create.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        create.restype = wintypes.HANDLE
        close = kernel.CloseHandle
        close.argtypes = [wintypes.HANDLE]
        close.restype = wintypes.BOOL
        inspect = kernel.GetFileInformationByHandleEx
        inspect.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        inspect.restype = wintypes.BOOL
        # Directories permit reads/writes but pin their names. File data permits readers only.
        handle = create(
            str(path),
            0 if directory else 0x80000000,
            3 if directory else 1,
            None,
            3,
            0x02000000 | 0x00200000,
            None,
        )
        if handle == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            info = AttributeTag()
            if not inspect(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            if info.attributes & 0x400 or bool(info.attributes & 0x10) != directory:
                raise ScanError("Filesystem input is a link or has changed type.")
            yield handle
        finally:
            close(handle)


@contextmanager
def guarded_path(path: Path, *, directory: bool = False) -> Iterator[int | Path]:
    """Keep every traversed directory pinned until the caller finishes."""
    path = path.absolute()
    if ".." in path.parts:
        raise ScanError("Filesystem reads require a normalized path.")
    parents = [*reversed(path.parents), path] if directory else list(reversed(path.parents))
    with ExitStack() as stack:
        if sys.platform == "win32":
            for parent in parents:
                stack.enter_context(windows_handle(parent, directory=True))
            if directory:
                yield path
            else:
                import msvcrt

                handle = stack.enter_context(windows_handle(path, directory=False))
                # Duplicate ownership so the CRT and the context each close their own handle.
                import _winapi

                duplicate = _winapi.DuplicateHandle(
                    _winapi.GetCurrentProcess(), handle, _winapi.GetCurrentProcess(), 0, False, 2
                )
                fd = msvcrt.open_osfhandle(duplicate, os.O_RDONLY | os.O_BINARY)
                stack.callback(os.close, fd)
                yield fd
        else:
            flags = os.O_RDONLY | vars(os)["O_DIRECTORY"] | vars(os)["O_NOFOLLOW"]
            fd = os.open(path.anchor, flags)
            stack.callback(os.close, fd)
            for segment in path.parts[1:-1]:
                fd = os.open(segment, flags, dir_fd=fd)
                stack.callback(os.close, fd)
            final_flags = (
                flags
                if directory
                else os.O_RDONLY | vars(os)["O_NOFOLLOW"] | vars(os)["O_NONBLOCK"]
            )
            if path != Path(path.anchor):
                fd = os.open(path.name, final_flags, dir_fd=fd)
                stack.callback(os.close, fd)
            yield fd


@contextmanager
def guarded_entries(path: Path) -> Iterator[Any]:
    with guarded_path(path, directory=True) as source, os.scandir(source) as entries:
        yield entries
