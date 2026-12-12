import sys
from pathlib import Path

import pytest

from medicure.domain.exceptions import MediaToolError
from medicure.infrastructure.mkvmerge_service import SubprocessMkvMergeService


def test_subprocess_mkvmerge_executes_and_reports_failures(
    tmp_path: Path,
) -> None:
    """Execute explicit argv without a shell and wrap binary/exit errors."""
    service = SubprocessMkvMergeService(executable=sys.executable)
    with pytest.raises(MediaToolError, match="must not be empty"):
        service.run([])

    service.run(["mkvmerge", "-c", "print('ok')"])
    service.run([sys.executable, "-c", "print('direct')"])
    service.run(["mkvmerge", "-c", "import sys; sys.exit(1)"])

    with pytest.raises(MediaToolError, match="exited with status 2"):
        service.run(
            ["mkvmerge", "-c", "import sys; sys.stderr.write('boom'); sys.exit(2)"]
        )

    missing = SubprocessMkvMergeService(
        executable=str(tmp_path / "does-not-exist-mkvmerge")
    )
    with pytest.raises(MediaToolError, match="Failed to execute"):
        missing.run(["mkvmerge", "--version"])
