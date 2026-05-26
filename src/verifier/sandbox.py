from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

EXECUTION_TIMEOUT_SECONDS: int = 5
MAX_MEMORY_BYTES: int = 256 * 1024 * 1024  # 256 MB, enforced on Linux only


@dataclass
class SandboxResult:
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: float
    timed_out: bool


def _apply_memory_limit() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY_BYTES, MAX_MEMORY_BYTES))


def execute_code(code: str, timeout: int = EXECUTION_TIMEOUT_SECONDS) -> SandboxResult:
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py",
            delete=False,
            encoding="utf-8",
        ) as f:
            f.write(code)
            tmp_path = Path(f.name)

        extra_kwargs: dict = {}
        if sys.platform == "linux":
            extra_kwargs["preexec_fn"] = _apply_memory_limit

        start = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable, str(tmp_path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                **extra_kwargs,
            )
            duration_ms = (time.monotonic() - start) * 1000.0
            return SandboxResult(
                stdout=proc.stdout,
                stderr=proc.stderr,
                exit_code=proc.returncode,
                duration_ms=duration_ms,
                timed_out=False,
            )
        except subprocess.TimeoutExpired:
            return SandboxResult(
                stdout="",
                stderr="",
                exit_code=-1,
                duration_ms=float(timeout * 1000),
                timed_out=True,
            )
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
