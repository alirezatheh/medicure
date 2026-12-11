import subprocess  # nosec B404
from collections.abc import Sequence

from medicure.domain.exceptions import MediaToolError


class SubprocessMkvMergeService:
    """Execute ``mkvmerge`` safely via ``subprocess.run`` without a shell."""

    def __init__(self, *, executable: str = "mkvmerge") -> None:
        self._executable = executable

    def run(self, argv: Sequence[str]) -> None:
        """Run ``mkvmerge`` using an explicit argument vector."""
        if not argv:
            raise MediaToolError("mkvmerge command must not be empty.")
        command = [self._executable, *argv[1:]] if argv[0] == "mkvmerge" else list(argv)
        try:
            result = subprocess.run(  # nosec B603
                command,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError as exc:
            raise MediaToolError(
                f"Failed to execute {self._executable}: {exc}"
            ) from exc

        if result.returncode not in (0, 1):
            detail = (result.stderr or result.stdout).strip()
            raise MediaToolError(
                f"mkvmerge exited with status {result.returncode}: {detail}"
            )
