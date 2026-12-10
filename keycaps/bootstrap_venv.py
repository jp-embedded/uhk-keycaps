#!/usr/bin/env python3
"""Prepare the local Python environment used by Tup."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import venv


def main(stamp):
    here = Path(__file__).resolve().parent
    # Tup passes the stamp inside the variant directory (for example ../build-test/keycaps).
    build = stamp.parent
    environments = build / ".venvs"
    environments.mkdir(parents=True, exist_ok=True)
    environment = Path(tempfile.mkdtemp(prefix="env-", dir=environments))
    stamp.unlink(missing_ok=True)
    # Tup cannot modify opaque files from earlier jobs. Each dependency update
    # gets a fresh environment, leaving the previous one untouched.
    venv.EnvBuilder(with_pip=True).create(environment)
    temporary = environment / "tmp"
    temporary.mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(temporary), PYTHONDONTWRITEBYTECODE="1")
    subprocess.run(
        [
            str(environment / "bin" / "python"),
            "-m",
            "pip",
            "--disable-pip-version-check",
            "install",
            "--no-cache-dir",
            "-r",
            str(here / "requirements.txt"),
        ],
        env=env,
        check=True,
    )
    # Commands may read this stamp from different working directories (the
    # variant's keycaps directory in Tup, or the project root for tests).
    stamp.write_text(str(environment.resolve()) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("build/.venv-ready"))
