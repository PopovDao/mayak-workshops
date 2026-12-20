"""Exercise the launcher and edit interactions in a new disposable project root."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))
import projects as pj


def run(argv, cwd, log, env, timeout=150):
    with log.open("w", encoding="utf8") as out:
        p = subprocess.run([str(a) for a in argv], cwd=cwd, env=env, stdout=out,
                           stderr=subprocess.STDOUT, timeout=timeout)
    text = log.read_text("utf8", errors="replace")
    if p.returncode or "SCRIPT ERROR:" in text or "ERROR:" in text:
        raise RuntimeError(f"Check {log}\n{text[-900:]}")


def main():
    if not pj.GODOT.is_file():
        raise RuntimeError("Set MAYAK_GODOT first")
    report = ROOT / "Reports" / ("Interface_" + time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6])
    report.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="mayak-desktop-") as scratch:
        work = Path(scratch).resolve()
        for rel in (ROOT / "Packaging/source-files.txt").read_text("ascii").splitlines():
            if rel.split("/")[0] not in {"Hub","studio","Templates","Examples","Verification"}:
                continue
            source = ROOT / rel
            if source.resolve() != source or ".." in Path(rel).parts or not source.is_file():
                raise ValueError(rel)
            dst = work / rel
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source, dst)
        env = dict(os.environ, MAYAK_GODOT=str(pj.GODOT), MAYAK_TEMPLATES=str(pj.TEMPLATES),
                   MAYAK_SCRATCH=work.as_posix(), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        (work / ".mayak-test").write_text("Disposable UI test", encoding="ascii")
        run([sys.executable,"-B",work/"studio/tool.py","seed"], work, report/"seed.log", env)
        cmd = [pj.GODOT,"--path",work/"Hub","--audio-driver","Dummy","--max-fps","60"]
        run(cmd + ["--headless","--editor","--quit-after","60"],work,report/"import.log",env)
        for script, result in (("launcher","input"), ("interaction","interaction")):
            run(cmd + ["--position","-5280,-3900","--single-window","--windowed",
                       "--resolution","1480x920","--script",work/"Verification"/(script+".gd"),
                       "--",report], work, report/(script+".log"), env)
            data = json.loads((report / (result + ".json")).read_text("utf8"))
            if not data or not all(v is True for v in data.values()):
                raise RuntimeError(data)
            print(script, len(data), "checks passed")
    print(report)


if __name__ == "__main__":
    main()
