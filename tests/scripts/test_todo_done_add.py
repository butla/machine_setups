"""AI-generated with brief review."""

from pathlib import Path
import subprocess

SCRIPT = Path(__file__).parents[2] / "configs/host_agnostic/bin/todo_done_add.py"
NEW_ITEMS = "- fixed the test\n    - details\n"
OTHER_SECTIONS = "PULL REQUESTS\n=============\n\nkafka MR\n"


def _run(tmp_path: Path, todo: str) -> str:
    todo_path = tmp_path / "todo.md"
    todo_path.write_text(todo)
    subprocess.run([SCRIPT, todo_path], input=NEW_ITEMS, text=True, check=True)  # noqa: S603
    return todo_path.read_text()


def test_appends_to_last_group(tmp_path: Path) -> None:
    previous_day_items = "- review MR\n"
    today_items = "- doc done\n"

    todo = _run(tmp_path, f"DONE\n====\n\n{previous_day_items}\n{today_items}\n{OTHER_SECTIONS}")

    assert todo == f"DONE\n====\n\n{previous_day_items}\n{today_items}{NEW_ITEMS}\n{OTHER_SECTIONS}"


def test_empty_section_gets_first_group(tmp_path: Path) -> None:
    todo = _run(tmp_path, f"DONE\n====\n\n{OTHER_SECTIONS}")

    assert todo == f"DONE\n====\n\n{NEW_ITEMS}\n{OTHER_SECTIONS}"
