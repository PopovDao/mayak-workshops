"""Regression tests for the Godot editor import log. Requires only Python."""
from pathlib import Path
import sys
import tempfile
from subprocess import CompletedProcess, TimeoutExpired
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
from actions import import_editor

GOOD = b"Godot Engine\n[DONE] loading_editor_layout\n"
STOP = GOOD + b'ERROR: Parameter "singleton" is null.\n  at: is_cmdline_mode (editor/editor_node.cpp:6618)\n'
BAD = b"SCRIPT ERROR: Parse Error: an invalid script\n"


def call(outputs, expect, count):
    with tempfile.TemporaryDirectory(prefix="mayak-diagnostic-") as root:
        folder = Path(root)
        values = [CompletedProcess([], 0, out) if isinstance(out,bytes) else out for out in outputs]
        with patch("actions.subprocess.run", side_effect=values) as mock:
            log = folder / "scan.log"
            try:
                import_editor(["test"], folder, log)
                passed = True
            except ValueError:
                passed = False
            assert passed == expect and mock.call_count == count
            assert log.is_file()
            if count == 2:
                assert "180" in mock.call_args.args[0]
                assert "editor_node.cpp" in log.read_text("utf8")
                assert (folder / "scan.retry.log").is_file()


if __name__ == "__main__":
    call([GOOD], True, 1)
    call([STOP, GOOD], True, 2)
    call([STOP, STOP], False, 2)
    call([STOP + BAD], False, 1)
    call([BAD], False, 1)
    call([STOP.replace(b"editor_node.cpp", b"other.cpp")], False, 1)
    call([CompletedProcess([], 1, STOP)], False, 1)
    call([TimeoutExpired("test", 1, output=STOP)], False, 1)
    print("PASS eight editor import cases")
