"""
Installs software and applies configuration that I want in any of my Manjaro computers (machines).

"Computer" sounds weird here, even though it would be an accurate name :)
So I prefer to use "machine".
"""

from functools import partial
import json
import logging
import subprocess
import sys
from typing import TYPE_CHECKING

import machine_setup
from machine_setup import logs, os_configuration, pamac_override, shell

if TYPE_CHECKING:
    from collections.abc import Callable

log = logging.getLogger(__name__)


# TODO use stop_on_errors in run_setup_first_time!
def main(stop_on_errors: bool = False) -> None:
    logs.setup()
    log.info("Starting system upgrade...")

    upgrade_steps: list[Callable] = [
        sync_packages,
        sync_pipx_packages,
        sync_npm_packages,
        install_oh_my_zsh,
        machine_setup.links_setup.setup_all_links,
        os_configuration.setup_tmux_plugins,
        os_configuration.set_zsh_as_shell,
        os_configuration.set_gsettings,
        os_configuration.enable_services,
        os_configuration.use_systemd_resolved,
        os_configuration.ensure_ntp,
        os_configuration.setup_user_timers,
        os_configuration.set_java_version,
        os_configuration.apply_app_specific_config_patches,
        os_configuration.setup_neovim,
        describe_manual_steps,
    ]
    steps_succeeded = True
    for upgrade_step_function in upgrade_steps:
        try:
            upgrade_step_function()
        # we don't want to skip next steps if any step fails, usually
        except Exception:
            log.exception("ERROR! One of the steps has failed!")
            steps_succeeded = False

            if stop_on_errors:
                # The traceback is already logged above.
                log.error("Stopping execution of further steps...")  # noqa: TRY400
                break

    if steps_succeeded:
        log.info("All done.")
    else:
        # TODO why is this not ending the process with a non-zero code?
        sys.exit("ERROR! Some steps have failed!")


def sync_packages() -> None:
    # TODO list the packages getting installed, updated.
    # Pipe the command output somewhere else. Log file.
    # Say "updating packages, log location /var/log/bobr_machine_setup
    log.info("Making sure pamac can install from AUR...")
    # uncommenting some lines
    shell.replace_in_file("^.*EnableAUR", "EnableAUR", "/etc/pamac.conf")
    shell.replace_in_file("^.*CheckAURUpdates", "CheckAURUpdates", "/etc/pamac.conf")
    # TODO set the line that disables database signatures in pacman.conf
    # first SigLevel, from [options] section. Can an ini reader get that?
    # Capture group after [options] before next [
    # Or just copy the whole config file.

    with pamac_override.override_pamac_password():
        log.info("Updating the package index and packages...")
        # webkit2gtk and libsoup (the 4.0 and 2.4 ABIs) are AUR packages now, only for Citrix (icaclient selfservice
        # and the wfica connection dialog). A webkit2gtk build takes many hours, and the installed binaries keep
        # working, so they don't get updates. Rebuild them only if a library update breaks them.
        # Also, the libsoup 2.74.3-5 PKGBUILD has an empty "depends" that breaks the pamac dependency resolution.
        shell.run_cmd("pamac upgrade --ignore webkit2gtk,libsoup")

        if shell.check_command_exists("flatpak"):
            log.info("Updating flatpak packages...")
            shell.run_cmd("flatpak update --assumeyes")

        log.info("Adding GPG keys for some packages...")
        _add_package_keys()

        log.info("Installing the necessary packages...")
        packages_string = " ".join(machine_setup.packages.get_packages_for_host())
        shell.run_cmd(f"pamac install --no-confirm {packages_string}")

    log.info("Removing unused packages...")
    shell.run_cmd("pamac remove --orphans --unneeded --no-confirm", allow_fail=True, as_root=True)


def sync_pipx_packages() -> None:
    log.info("Installing pipx packages...")
    for package in machine_setup.packages.PIPX_PACKAGES:
        # does nothing for packages that are already installed
        shell.run_cmd(f"pipx install {package}")

    # Reinstalling also upgrades the packages, and repairs the venvs after a Python upgrade.
    log.info("Reinstalling pipx packages...")
    shell.run_cmd("pipx reinstall-all")


def sync_npm_packages() -> None:
    # "npm install --global" reinstalls packages that are already there, which takes a minute.
    missing_packages = sorted(machine_setup.packages.NPM_PACKAGES - _get_global_npm_packages())
    if not missing_packages:
        log.info("npm packages are up to date.")
        return

    log.info("Installing npm packages: %s", ", ".join(missing_packages))
    # npm shows no progress when its output isn't a terminal (e.g. piped to tee), so we log each HTTP request.
    shell.run_cmd(f"npm install --global --loglevel=http {' '.join(missing_packages)}", as_root=True)


def _get_global_npm_packages() -> set[str]:
    """Return the global npm packages as "name@version", the format of NPM_PACKAGES."""
    result = subprocess.run(
        ["npm", "ls", "--global", "--depth=0", "--json"],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    )
    dependencies = json.loads(result.stdout).get("dependencies", {})
    return {f"{name}@{info['version']}" for name, info in dependencies.items()}


def _add_package_keys() -> None:
    # The commands use pipes, so they need a shell.
    run_key_cmd = partial(subprocess.run, shell=True, check=True)  # noqa: S604
    keys_from_web = [
        "https://download.spotify.com/debian/pubkey_7A3A762FAFD4A51F.gpg",
    ]
    for key_url in keys_from_web:
        run_key_cmd(f"curl -sS {key_url} | gpg --import -")

    # TODO this key should be only added for hosts that install Dropbox
    gpg_keys = [
        # dropbox
        "1C61A2656FB57B7E4DE0F4C1FC918B335044912E",
    ]
    for key in gpg_keys:
        run_key_cmd(f"gpg --recv-keys {key}")

    run_key_cmd("gpg --auto-key-locate nodefault,wkd --locate-keys torbrowser@torproject.org")


def install_oh_my_zsh() -> None:
    oh_my_zsh_path = shell.home_path() / ".oh-my-zsh"
    shell.clone_or_update_git_repo("https://github.com/ohmyzsh/ohmyzsh.git", oh_my_zsh_path)


def describe_manual_steps() -> None:
    log.info(
        "Check out docs/initial_setup.md to check the steps you need to do manually "
        "after running the initial setup."
    )


if __name__ == "__main__":
    main()


# TODOs
# - setting to automate: Tweaks / Appearance / Legacy applications: Adapta-Nokto-Maia (affects Meld)
# - add precommit: mypy, ruff
# - make package update faster: skip it if the last "synchronizing package lists" in /var/log/pacman.log
#   is no older than 8 hours
# - make neovim plugin update not mess up the script's output
# - Rename "configs" to "files_to_link"
#   - dedicated dir: files_to_link|files_to_copy/{gnome, xfce, common}.
#   - Pull "manually_linked" into files_to_copy from current "manually_linked". Set them up with root.
#   - files are copied only when they are different
# - desktop detection needs to work over SSH - use inxi --system?
# - digikam settings sync:
#   - /home/butla/.config/digikamrc
#   - set only some sections/options, create a file if empty (implement ensure_line_in_ini_file)
# - signal settings - allow access to mic and cam / autostart / notifications should only contain the name
# - see TODOs from sync packages
# - setup my GPG secret keys in the keychain and gpg config
# - add the method of getting keys with the packages. Ones with keys should be a dict.
#   There needs to be an intermediate step that wraps the simple string or dict into a Package representation,
#   that's hashable on the name.
# - more python tools with pipx packages:
#   - ocrmypdf
#   - ptpython: inject sympy and others (through pipx inject)
#   - pgcli (nice Postgres CLI client)
#   - litecli (nice SQLite CLI client)
#   - isort
#   - subliminal
# - extract code and tests into an "src" directory?
# - qbittorrent settings (~/.config/qBittorrent); settings/behavior/"prevent sleep"
# - KeyboardInterrupt handling.
#   Check if commands get interrupted when exiting with ctrl+c. If I kill the script, pamac should exit as well.
# - setup syncthing shares between hosts automatically?
# - replacement to pix that doesn't glitch/hang for a few seconds when opening a heavy video
# - Graph of tasks. Async status display of all.
#   Have a graph of tasks? (check if preconditions for working are met - mark dependencies)
#   Do everything possible in parallel.
# - open any image / copy to clipboard with FZF.
#   Or better - bemenu, with meta+m (for media) (maybe upper case, lower is move)
#   check "grafika" and whatever photo folders are available
# - On failed steps ask whether to restart or skip them. Or maybe cancel the whole run.
# - font configs in alacritty that switch when a monitor is attached?
#   Have configs for alien, lemur, iiyama (monitor)
