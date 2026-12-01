"""Back up, check and restore the Diwan database.

  python3 scripts/backup.py backup  [DIR]      write DIR/diwan-YYYYmmdd-HHMMSS.db (default DIR: backups/)
  python3 scripts/backup.py check   FILE       integrity, row counts and audit-chain check of a backup
  python3 scripts/backup.py restore FILE       replace the live database with FILE (checks it first)
  python3 scripts/backup.py drill   [DIR]      back up, restore into a scratch copy, and compare: proves a restore works

Run "backup" daily from cron and "drill" monthly. Keep backups on a different disk from the live database.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from diwan import db  # noqa: E402


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "help"
    if cmd == "backup":
        d = Path(argv[2] if len(argv) > 2 else "backups")
        dest = d / time.strftime("diwan-%Y%m%d-%H%M%S.db")
        print(json.dumps({"file": str(dest), **db.backup(dest)}, indent=2))
    elif cmd == "check":
        print(json.dumps(db.check(argv[2]), indent=2))
    elif cmd == "restore":
        print(json.dumps(db.restore(argv[2]), indent=2))
    elif cmd == "drill":
        d = Path(argv[2] if len(argv) > 2 else "backups")
        dest = d / time.strftime("drill-%Y%m%d-%H%M%S.db")
        before = db.backup(dest)
        # restore into a scratch database, never the live one, then compare
        scratch = Path(tempfile.mkdtemp()) / "restored.db"
        live_path = db.DB_PATH
        try:
            db.DB_PATH = scratch
            after = db.restore(dest)
        finally:
            db.DB_PATH = live_path
        ok = before["counts"] == after["counts"] and after["integrity"] == "ok" and after["audit"]["ok"]
        print(json.dumps({"backup": str(dest), "restored_to": str(scratch), "match": ok, "counts": after["counts"]}, indent=2))
        sys.exit(0 if ok else 1)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
