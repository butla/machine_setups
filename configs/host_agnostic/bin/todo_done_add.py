#!/usr/bin/env python3
"""AI-generated with brief review.

Append items (from stdin) to the last group of the DONE section of todo.md: the group of today.
agent_knowledge.py runs it at the end of a Claude Code session, with the new tasks of the session.

The script changes the file only when no neovim instance in tmux session 0 has unsaved changes in it.
Otherwise it exits with an error. After the change, it reloads the file in neovim.
The caller takes the lock (`flock <notes dir>`), as for todo_done_move.py.

Usage: todo_done_add.py <todo.md> < items
"""

import argparse
import os
import re
import sys

import nvim_tmux_buffer
from todo_done_move import DONE_HEADER


def add_done_items(todo_lines: list[str], items: list[str]) -> None:
    header = next(i for i in range(len(todo_lines)) if todo_lines[i : i + 2] == DONE_HEADER)
    first_line = header + 2
    # The section ends at the title of the next section (a line with `===` under it).
    end = first_line
    while end + 1 < len(todo_lines) and not re.fullmatch(r"=+", todo_lines[end + 1]):
        end += 1
    while end > first_line and not todo_lines[end - 1].strip():
        end -= 1
    todo_lines[end:end] = items if end > first_line else ["", *items]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("todo")
    args = parser.parse_args()
    paths = [os.path.abspath(args.todo)]

    items = [line.rstrip() for line in sys.stdin if line.strip()]
    if not items:
        return
    if not nvim_tmux_buffer.all_clean(paths):
        sys.exit("Unsaved changes in neovim. Did not add the DONE items.")

    with open(args.todo) as file:
        todo_lines = file.read().split("\n")
    add_done_items(todo_lines, items)
    with open(args.todo, "w") as file:
        file.write("\n".join(todo_lines))
    print(f"Added {len(items)} lines to DONE in {args.todo}:")
    print("\n".join(items))
    print(f"Reloaded {nvim_tmux_buffer.reload(paths)} neovim buffers.")


if __name__ == "__main__":
    main()
