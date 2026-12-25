from pathlib import Path
import sys


project_dir = Path(__file__).resolve().parent
project_python = project_dir / ".venv" / "Scripts" / "python.exe"
if project_python.is_file() and Path(sys.executable).resolve() != project_python.resolve():
    import subprocess

    raise SystemExit(subprocess.call([str(project_python), str(Path(__file__).resolve())], cwd=project_dir))

src_dir = project_dir / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from wechat_json_exporter.ui import main


if __name__ == "__main__":
    raise SystemExit(main())
