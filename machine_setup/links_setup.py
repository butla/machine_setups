"""
Setting up links from this repository, to the broader filesystems.

Mainly used to ensure that any manual config changes will be caught by Git.
"""

from dataclasses import dataclass
import logging
from pathlib import Path
import platform
import re
import subprocess
from typing import TYPE_CHECKING

from machine_setup import machine_info, shell

if TYPE_CHECKING:
    from collections.abc import Iterable

BACKUP_SUFFIX = ".bak"

log = logging.getLogger(__name__)


def setup_all_links() -> None:
    log.info("Ensuring up-to-date configurations and scripts...")
    set_up_links(
        source_dir=Path("configs/host_agnostic/"),
        target_dir=shell.home_path(),
    )
    current_host = platform.node()
    set_up_links(
        source_dir=Path(f"configs/host_specific/{current_host}/"),
        target_dir=shell.home_path(),
    )

    desktop_env = machine_info.get_desktop_environment()
    if desktop_env:
        set_up_links(
            source_dir=Path(f"configs/desktop_env_specific/{desktop_env}"),
            target_dir=shell.home_path(),
        )

    # TODO make sure the files here are chmod 600
    set_up_links(
        source_dir=Path("configs/configs_private/home/"),
        target_dir=shell.home_path(),
    )


def set_up_links(source_dir: Path, target_dir: Path) -> None:
    source_dir = source_dir.absolute()
    target_dir = target_dir.absolute()

    files_and_dirs_to_link = list(source_dir.glob("**/*"))
    files_to_link = [path for path in files_and_dirs_to_link if _should_set_up_link(path)]
    if not files_to_link:
        return
    ignored_files = _get_git_ignored_files(files_to_link, source_dir)
    files_to_link = [path for path in files_to_link if path not in ignored_files]

    links_to_create = _get_links_to_set_up(
        files_to_link=files_to_link,
        files_dir=source_dir,
        links_location=target_dir,
    )

    link_paths = [link.location for link in links_to_create]

    _ensure_parent_dirs(link_paths)
    _remove_broken_links(link_paths)
    _backup_and_remove_existing_targets(link_paths)

    for link_to_create in links_to_create:
        log.info("Creating the link at %s", link_to_create.location)
        # using run_cmd to not create the links as root
        shell.run_cmd(f"ln -s {link_to_create.target} {link_to_create.location}")


def _should_set_up_link(path: Path) -> bool:
    """Given a path in a source directory, says whether a link for it should be created in the target directory."""
    return path.is_file() and path.suffix != ".pyc" and "tests/" not in str(path)


def _get_git_ignored_files(paths: list[Path], repo_dir: Path) -> set[Path]:
    """
    Files that Git ignores (e.g. tool caches) aren't configuration, so they don't get links.

    The setup runs as root, in a repository that root doesn't own, so `safe.directory` stops Git refusing to work.
    """
    result = subprocess.run(
        ["git", "-c", "safe.directory=*", "check-ignore", "-z", "--stdin"],  # noqa: S607
        cwd=repo_dir,
        input="\0".join(str(path) for path in paths),
        capture_output=True,
        text=True,
        check=False,
    )
    # 0: some paths are ignored, 1: none are.
    if result.returncode not in (0, 1):
        message = f"git check-ignore failed in {repo_dir}: {result.stderr}"
        raise RuntimeError(message)
    return {Path(path) for path in result.stdout.split("\0") if path}


@dataclass
class _LinkToSetUp:
    target: Path
    location: Path


def _get_links_to_set_up(
    files_to_link: list[Path],
    files_dir: Path,
    links_location: Path,
) -> list[_LinkToSetUp]:
    file_path_strings = [str(path) for path in files_to_link]
    link_path_strings = [re.sub(f"^{files_dir}", str(links_location), path) for path in file_path_strings]
    link_paths = [Path(path) for path in link_path_strings]

    initial_links = [
        _LinkToSetUp(target=link_target, location=link_path)
        for link_target, link_path in zip(files_to_link, link_paths, strict=True)
    ]
    return [link for link in initial_links if not _is_link_set_up(link)]


def _is_link_set_up(link: _LinkToSetUp) -> bool:
    """Prevents us doing anything if the link is already set up correctly."""
    return (
        link.location.exists() and link.location.is_symlink() and link.location.resolve() == link.target.absolute()
    )


def _ensure_parent_dirs(paths: Iterable[Path]) -> None:
    for path in paths:
        if not path.parent.exists():
            log.info("Creating directory: %s", path.parent)
            shell.ensure_directory(path.parent)


def _backup_and_remove_existing_targets(paths: Iterable[Path]) -> None:
    for path in paths:
        if path.exists():
            log.info("Backing up %s", path)
            backup_path = path.with_name(path.name + BACKUP_SUFFIX)
            path.replace(backup_path)


def _remove_broken_links(paths: Iterable[Path]) -> None:
    for path in paths:
        if path.is_symlink() and not path.readlink().exists():
            log.info("Will replace a broken link at %s", path)
            path.unlink()
