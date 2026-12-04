#!/usr/bin/env python3
"""AI-generated with brief review.

Keeps a Claude Code session log and files it in a knowledge repository:
~/development/agent-knowledge-work (my contracting work) or ~/development/agent-knowledge-life (everything else).

As a Claude Code hook for SessionStart, it creates the session log in ~/.claude/state/agent-knowledge/
(or finds it on resume) and gives its path to Claude.
The log has the `domain` (a guess from the working directory), `## Tasks` and `## Decisions`.
The rules in ~/.claude/CLAUDE.md tell Claude what to write there.

As a hook for SessionEnd, it:
- deletes a log without tasks and decisions,
- copies the log to `sessions/` of the repository of its domain,
- for the work domain, adds the new task bullets to the DONE section of todo.md (todo_done_add.py),
  in the background, after neovim has no unsaved changes in todo.md,
- starts a headless Claude (Haiku) that updates `notes/` of the repository from the log and the user's messages,
  then runs agent_knowledge_commit.
The background jobs log to ~/.claude/state/agent-knowledge/jobs.log.

As a hook for PostToolUse (Write and Edit), it runs agent_knowledge_commit when the file is in a knowledge
repository, and shows its output (the commit and the descriptions of the changed notes) to the user.
Headless sessions (`claude -p`, e.g. the note writer itself) are skipped.
"""

import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

HOME = Path.home()
STATE_DIR = HOME / ".claude/state/agent-knowledge"
REPOS = {domain: HOME / f"development/agent-knowledge-{domain}" for domain in ("work", "life")}
WORK_DIRS = [HOME / "development/bt", HOME / "Documents/notki/bt_2024_work_notes"]
NOTES_DIR = HOME / "Documents/notki/bt_2024_work_notes"
COMMIT_SCRIPT = HOME / "bin/agent_knowledge_commit"
ADD_DONE_COMMAND = "~/bin/nvim_tmux_buffer.py wait todo.md && flock . ~/bin/todo_done_add.py todo.md"
SKIP_ENV = "AGENT_KNOWLEDGE_NOTE_WRITER"
MAX_USER_MESSAGES_CHARS = 30_000

NOTE_WRITER_PROMPT = """\
This directory is a knowledge repository. The input has a Claude Code session log (tasks and decisions)
and the user's messages from that session. Update notes/ with the durable facts from it.
Follow the knowledge notes rules in your CLAUDE.md. If nothing is worth keeping, change nothing.
"""


def log_path(session_id: str) -> Path | None:
    return next(STATE_DIR.glob(f"*_{session_id}.md"), None)


def section_lines(log: str, heading: str) -> list[str]:
    """Return the non-empty lines of a `## <heading>` section."""
    match = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", log, re.MULTILINE | re.DOTALL)
    return [line for line in match.group(1).splitlines() if line.strip()] if match else []


def log_domain(log: str) -> str:
    match = re.search(r"^domain: (\w+)$", log, re.MULTILINE)
    if not match:
        raise ValueError(f"No domain in the session log:\n{log}")
    return match.group(1)


def start(event: dict) -> None:
    path = log_path(event["session_id"])
    if not path:
        cwd = Path(event["cwd"])
        domain = "work" if any(cwd.is_relative_to(d) for d in WORK_DIRS) else "life"
        today = datetime.date.today().isoformat()
        path = STATE_DIR / f"{today}_{event['session_id']}.md"
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\nsession_id: {event['session_id']}\ndate: {today}\ncwd: {cwd}\ndomain: {domain}\n---\n\n"
            "## Tasks\n\n## Decisions\n"
        )
    print(f"Session log: {path} . Follow the session log rules in ~/.claude/CLAUDE.md.")


def user_messages(transcript_path: str) -> str:
    """Return the text of the messages that the user typed (not tool results or command output)."""
    messages = []
    with open(transcript_path) as file:
        for line in file:
            entry = json.loads(line)
            content = entry.get("message", {}).get("content")
            typed = entry.get("type") == "user" and not entry.get("isMeta") and isinstance(content, str)
            if typed and not content.startswith("<"):
                messages.append(content)
    return "\n\n---\n\n".join(messages)[-MAX_USER_MESSAGES_CHARS:]


def run_in_background(command: list[str], cwd: Path, stdin: str, env: dict[str, str] | None = None) -> None:
    """Start the command in a new session, so that it continues after Claude Code exits."""
    with open(STATE_DIR / "jobs.log", "a") as job_log:
        job_log.write(f"\n=== {datetime.datetime.now().isoformat()} {Path(command[0]).name} in {cwd}\n")
        job_log.flush()
        process = subprocess.Popen(  # noqa: S603
            command,
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=job_log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            text=True,
            env=env,
        )
    assert process.stdin  # Set by stdin=PIPE.
    process.stdin.write(stdin)
    process.stdin.close()


def end(event: dict) -> None:
    path = log_path(event["session_id"])
    if not path:
        return
    log = path.read_text()
    tasks = section_lines(log, "Tasks")
    if not tasks and not section_lines(log, "Decisions"):
        path.unlink()
        return

    domain = log_domain(log)
    repo = REPOS[domain]
    for other_repo in REPOS.values():
        (other_repo / "sessions" / path.name).unlink(missing_ok=True)
    shutil.copy(path, repo / "sessions" / path.name)

    added_path = path.with_suffix(".added")
    added = int(added_path.read_text()) if added_path.exists() else 0
    if domain == "work" and tasks[added:]:
        run_in_background(["bash", "-c", ADD_DONE_COMMAND], NOTES_DIR, "\n".join(tasks[added:]) + "\n")
        added_path.write_text(str(len(tasks)))

    # The note writer must not rename the tmux window (a rule in ~/.claude/CLAUDE.md).
    env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE")} | {SKIP_ENV: "1"}
    claude = shutil.which("claude") or str(HOME / ".local/bin/claude")
    note_writer = [
        claude,
        "-p",
        NOTE_WRITER_PROMPT,
        "--model",
        "haiku",
        "--allowedTools",
        "Read,Write,Edit,Glob,Grep",
    ]
    stdin = f"# Session log\n\n{log}\n\n# User messages\n\n{user_messages(event['transcript_path'])}\n"
    # The commit also runs when the note writer fails, for the session log.
    run_in_background(["bash", "-c", f'"$@"; {COMMIT_SCRIPT}', "bash", *note_writer], repo, stdin, env)


def tool_used(event: dict) -> None:
    file_path = Path(event["tool_input"]["file_path"])
    if any(file_path.is_relative_to(repo) for repo in REPOS.values()):
        commit = subprocess.run([COMMIT_SCRIPT], capture_output=True, text=True, check=True)  # noqa: S603
        print(json.dumps({"systemMessage": commit.stdout}))


def main() -> None:
    if os.environ.get("CLAUDE_CODE_ENTRYPOINT") != "cli" or os.environ.get(SKIP_ENV):
        return
    event = json.load(sys.stdin)
    {"SessionStart": start, "SessionEnd": end, "PostToolUse": tool_used}[event["hook_event_name"]](event)


if __name__ == "__main__":
    main()
