"""Check environment stamps without installing packages or invoking pip."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import bootstrap_venv


TEST_TMP = "/tmp/opencode" if Path("/tmp/opencode").is_dir() else None


class BootstrapTests(unittest.TestCase):
    def test_relative_stamp_records_absolute_environment_for_root_commands(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as directory:
            stamp = Path(directory) / "build-test/keycaps/.venv-ready"
            relative = Path(os.path.relpath(stamp))
            with (
                mock.patch.object(bootstrap_venv.venv, "EnvBuilder") as builder,
                mock.patch.object(bootstrap_venv.subprocess, "run") as run,
            ):
                bootstrap_venv.main(relative)
            environment = Path(stamp.read_text().strip())
            self.assertTrue(environment.is_absolute())
            self.assertEqual(environment.parent, stamp.parent / ".venvs")
            self.assertTrue((environment / "tmp").is_dir())
            builder.assert_called_once_with(with_pip=True)
            self.assertEqual(
                Path(builder.return_value.create.call_args.args[0]).resolve(),
                environment,
            )
            self.assertTrue(run.call_args.kwargs["check"])
            self.assertEqual(
                run.call_args.kwargs["env"]["PYTHONDONTWRITEBYTECODE"], "1"
            )

    def test_rebuild_uses_fresh_environment_and_keeps_old_contents(self):
        with tempfile.TemporaryDirectory(dir=TEST_TMP) as directory:
            stamp = Path(directory) / "build-test/keycaps/.venv-ready"
            with (
                mock.patch.object(bootstrap_venv.venv, "EnvBuilder"),
                mock.patch.object(bootstrap_venv.subprocess, "run"),
            ):
                bootstrap_venv.main(stamp)
                previous = Path(stamp.read_text().strip())
                marker = previous / "old-environment"
                marker.write_text("keep")
                bootstrap_venv.main(stamp)
            current = Path(stamp.read_text().strip())
            self.assertNotEqual(current, previous)
            self.assertTrue(current.is_dir())
            self.assertEqual(marker.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
