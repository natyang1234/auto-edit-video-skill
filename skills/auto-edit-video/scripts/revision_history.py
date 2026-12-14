"""Select a verified render without altering the source, Studio or any approvals."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import tempfile

SCHEMA = "auto-edit/render-history/v1"


def media(path: Path) -> dict:
    path = path.resolve(strict=True)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Missing or empty file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": str(path), "sha256": digest.hexdigest()}


@contextmanager
def exclusive(path: Path):
    lock = path.with_name(path.name + ".lock")
    with lock.open("x") as handle:
        try:
            handle.write(str(os.getpid()))
            yield
        finally:
            lock.unlink()


def update(path: Path, action: str, before: Path | None = None, after: Path | None = None) -> dict:
    if action not in ("record", "undo", "redo", "status"):
        raise ValueError("Unknown operation")
    if path.is_symlink() or path.suffix.lower() != ".json":
        raise ValueError("Use a dedicated JSON history, not a link")
    path = path.absolute()
    if action == "record":
        if before is None or after is None:
            raise ValueError("record needs --before and --after")
        path.parent.mkdir(parents=True, exist_ok=True)
    elif before is not None or after is not None:
        raise ValueError("Only record accepts media paths")
    with exclusive(path):
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or data.get("schema") != SCHEMA:
                raise ValueError("Not a render history")
            rows, index = data.get("versions"), data.get("index")
            if (not isinstance(rows, list) or type(index) is not int or not 0 <= index < len(rows)
                    or any(not isinstance(r, dict) or not isinstance(r.get("path"), str)
                           or not isinstance(r.get("sha256"), str) for r in rows)):
                raise ValueError("Invalid render history")
        elif action == "record":
            rows, index = [media(before)], 0
        else:
            raise ValueError("No history to select from")

        if action == "record":
            if index != len(rows) - 1:
                raise ValueError("Redo first, or start a new history to keep both branches")
            if media(before) != rows[index]:
                raise ValueError("Input is not the selected version or has changed")
            candidate = media(after)
            if any(Path(r["path"]) == Path(candidate["path"]) for r in rows):
                raise ValueError("Use a new render file")
            rows.append(candidate)
            index += 1
        else:
            index += {"undo": -1, "redo": 1, "status": 0}[action]
            if not 0 <= index < len(rows):
                raise ValueError(f"Nothing to {action}")
            if media(Path(rows[index]["path"])) != rows[index]:
                raise ValueError("Selected media changed; history has not moved")

        if action != "status":
            data = {"schema": SCHEMA, "index": index, "versions": rows}
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                             delete=False) as out:
                temp = Path(out.name)
                try:
                    json.dump(data, out, indent=2, ensure_ascii=False)
                    out.flush()
                    os.fsync(out.fileno())
                    out.close()
                    os.replace(temp, path)
                finally:
                    temp.unlink(missing_ok=True)
        return {"active": rows[index], "index": index, "versions": len(rows),
                "approval": "not_granted"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["record", "undo", "redo", "status"])
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--after", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(update(args.history, args.action, args.before, args.after), ensure_ascii=False))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
