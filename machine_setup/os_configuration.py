"""Ensuring proper configuration is set up for various programs in the host system."""

import logging
from pathlib import Path
import platform
import pwd
import socket

from machine_setup import constants, machine_info, shell

log = logging.getLogger(__name__)


def set_gsettings() -> None:
    """Set settings with gsettings. These are used by Gnome/GTK apps."""

    def run_gsettings(command: str) -> None:
        shell.run_cmd(f"sudo -Hu {constants.USER} dbus-launch gsettings {command}", as_root=True)

    if not machine_info.check_gui_present():
        log.info("Skipping GSettings setup - no GUI on the machine...")
        return

    log.info("Setting up GTK app settings with GSettings...")
    run_gsettings("set org.x.pix.browser sort-type file::name")

    if "gnome" not in machine_info.get_desktop_environment():
        return

    log.info("Setting up Gnome settings with GSettings...")

    # touchpad scroll
    run_gsettings("set org.gnome.desktop.peripherals.mouse natural-scroll false")
    run_gsettings("set org.gnome.desktop.peripherals.touchpad natural-scroll false")

    # show battery percentage
    run_gsettings("set org.gnome.desktop.interface show-battery-percentage true")

    # TODO after some new updates the screen magnifier is causing Gnome to crash on startup on X11,
    # so I'll disable this part for now.
    #
    # desktop zoom
    # shell.run_cmd('gsettings set org.gnome.desktop.a11y.applications screen-magnifier-enabled true')  # noqa: ERA001
    # shell.run_cmd('gsettings set org.gnome.desktop.a11y.magnifier mag-factor 1.0')  # noqa: ERA001
    # # Forcing this to be false, because it makes the entire desktop choppy or freeze sometimes,
    # # especially when using QT apps and trey icons from AppIndicator plugin.
    # shell.run_cmd('gsettings set org.gnome.desktop.interface toolkit-accessibility false')  # noqa: ERA001
    # _setup_disabling_accessibility_toolkit_on_login()  # noqa: ERA001

    # automatically remove old trash and temp files
    run_gsettings("set org.gnome.desktop.privacy old-files-age 30")
    run_gsettings("set org.gnome.desktop.privacy remove-old-trash-files true")
    run_gsettings("set org.gnome.desktop.privacy remove-old-temp-files true")

    # keybindings
    run_gsettings("set org.gnome.desktop.wm.keybindings maximize \"['<Super>Up']\"")
    run_gsettings("set org.gnome.desktop.wm.keybindings minimize \"['<Super>Down']\"")
    run_gsettings("set org.gnome.desktop.wm.keybindings close \"['<Alt>F4']\"")
    run_gsettings("set org.gnome.desktop.wm.keybindings show-desktop \"['<Super>d']\"")
    run_gsettings("set org.gnome.desktop.wm.keybindings begin-move \"['<Super>m']\"")
    run_gsettings("set org.gnome.settings-daemon.plugins.media-keys magnifier-zoom-out \"['<Super>minus']\"")
    run_gsettings("set org.gnome.settings-daemon.plugins.media-keys magnifier-zoom-in \"['<Super>equal']\"")
    # this makes sure alt-tab doesn't group stuff together
    run_gsettings("set org.gnome.desktop.wm.keybindings switch-windows \"['<Alt>Tab']\"")
    run_gsettings("set org.gnome.desktop.wm.keybindings switch-windows-backward \"['<Shift><Alt>Tab']\"")
    run_gsettings('set org.gnome.desktop.wm.keybindings switch-applications "[]"')
    run_gsettings('set org.gnome.desktop.wm.keybindings switch-applications-backward "[]"')

    # clear bindings for switching workspaces, so that they don't conflict with the custom ones
    for index in range(1, 10):
        run_gsettings(f'set org.gnome.desktop.wm.keybindings switch-to-workspace-{index} "[]"')

    # Custom keybindings, based on https://askubuntu.com/a/597414
    # Gnome restart is required for these to start working.
    custom_keybindings = [
        ("brave", "<Super>1", "brave"),
        ("clementine", "<Super>2", "clementine"),
        ("keepassxc", "<Super>3", "keepassxc"),
        ("calculator", "<Super>4", "gnome-calculator"),
        ("terminal with tmux", "<Super>t", "kitty tmux"),
        ("file explorer", "<Super>f", "nautilus"),
        ("sleep", "<Shift><Super>l", "systemctl suspend"),
        ("reboot", "<Shift><Super>r", "systemctl reboot"),
        ("poweroff", "<Shift><Super>p", "systemctl poweroff"),
    ]
    keybinding_entry_paths = [
        f"/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{index}/"
        for index in range(len(custom_keybindings))
    ]
    # create a number of entries that will be filled with values below
    run_gsettings(
        f'set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "{keybinding_entry_paths!s}"'
    )
    for index, custom_keybinding in enumerate(custom_keybindings):
        set_command_base = (
            "set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
            ":/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom{index}/ "
            '{field_name} "{value}"'
        )
        for field_name, value in zip(["name", "binding", "command"], custom_keybinding, strict=True):
            run_gsettings(set_command_base.format(index=index, field_name=field_name, value=value))


def _setup_disabling_accessibility_toolkit_on_login() -> None:
    """
    Disable the accessibility toolkit on login.

    Gnome enables it on login if the magnifier is enabled, and that leads to GUI issues.
    """
    desktop_file = """[Desktop Entry]
Version=1.0
Exec=/bin/sh -c "gsettings set org.gnome.desktop.interface toolkit-accessibility false"
Name=Gnome Accessibility Toolkit disabler
Terminal=true
Type=Application
"""
    shell.ensure_file_contents(
        shell.home_path() / ".config/autostart/gnome-accessibility-toolkit-disabler.desktop",
        desktop_file,
    )


def setup_tmux_plugins() -> None:
    log.info("Setting up Tmux pluggins...")

    tmux_plugins = ["tpm", "tmux-yank"]
    tmux_plugins_dir = shell.home_path() / ".tmux/plugins"

    for plugin in tmux_plugins:
        plugin_location = tmux_plugins_dir / plugin
        shell.clone_or_update_git_repo(f"https://github.com/tmux-plugins/{plugin}", plugin_location)


def setup_neovim() -> None:
    neovim_virtualenv_path = shell.home_path() / ".virtualenvs/neovim"
    # TODO self healing for when Python is upgraded
    if not neovim_virtualenv_path.exists():
        log.info("Creating a virtualenv for NeoVim Python integration...")
        shell.run_cmd(f"python3 -m venv {neovim_virtualenv_path}")
        shell.run_cmd(f"{neovim_virtualenv_path}/bin/pip install pynvim")
    else:
        log.info("Updating NeoVim Python integration virtualenv...")
        shell.run_cmd(f"{neovim_virtualenv_path}/bin/pip install --upgrade pynvim")

    vim_color_scheme_file = shell.home_path() / ".vim/colors/darcula.vim"
    if not vim_color_scheme_file.exists():
        log.info("Pulling the colorsheme file for NeoVim...")
        shell.ensure_directory(vim_color_scheme_file.parent)
        color_scheme_url = "https://raw.githubusercontent.com/blueshirts/darcula/master/colors/darcula.vim"
        shell.run_cmd(f"wget -O {vim_color_scheme_file} {color_scheme_url}")

    log.info("Synchronizing NeoVim plugins with vim-plug...")
    # UpdateRemotePlugins shouldn't be necessary, because vim-plug is supposed to run it for semshi,
    # but it doesn't.
    # Headless, so the TUI doesn't leave terminal query responses and modes behind in the shell.
    shell.run_cmd("nvim --headless +PlugUpgrade +PlugClean! +PlugUpdate +UpdateRemotePlugins +qall")


def ensure_ntp() -> None:
    log.info("Ensuring time is synced with NTP.")
    shell.run_cmd("timedatectl set-ntp true", as_root=True)


def set_zsh_as_shell() -> None:
    current_shell = pwd.getpwnam(constants.USER).pw_shell
    shell_to_set = "/usr/bin/zsh"

    if current_shell != shell_to_set:
        log.info("Setting up ZSH as the default shell...")
        # TODO this messes up the script's output. Fix it.
        shell.run_cmd(f"chsh -s {shell_to_set} {constants.USER}")


def enable_services() -> None:
    log.info("Making sure certain services are enabled, running, and usable...")

    # No working docker on ARM? Something errors out if I try to enable Docker...
    if not machine_info.check_is_arm_cpu():
        # TODO looks like this might fail during the run on a clean system
        shell.run_cmd("systemctl enable --now docker", as_root=True)
        shell.run_cmd(f"usermod -a -G docker {constants.USER}", as_root=True)

    # needed so that yubico-authenticator can talk with the yubikey
    shell.run_cmd("systemctl enable --now pcscd", as_root=True)

    # Ognisko will have syncthing started by a script that runs after boot.
    # Starting syncthing when the storage isn't mounted yet causes problems.
    if socket.gethostname() != "ognisko":
        shell.run_cmd(f"systemctl enable --now syncthing@{constants.USER}", as_root=True)

    # Logging in (`sudo tailscale up`) is a manual one-time step, the credentials stay in /var/lib/tailscale.
    shell.run_cmd("systemctl enable --now tailscaled", as_root=True)

    # so that the hosts get DNS entries like <hostname>.local in the local subnet
    shell.run_cmd("systemctl enable --now avahi-daemon.service", as_root=True)

    # The GNOME file indexer crawls all of $HOME at each login and takes a full CPU core.
    # Mask, not disable: D-Bus activation and XDG autostart start a disabled unit.
    if "gnome" in machine_info.get_desktop_environment():
        shell.run_cmd(
            f"systemctl --user --machine={constants.USER}@ mask --now localsearch-3.service",
            as_root=True,
        )


# The service that gets the DNS servers from DHCP on each host where systemd-resolved manages DNS.
HOSTS_TO_DHCP_SERVICE = {"lemur": "NetworkManager", "ognisko": "dhcpcd"}


def use_systemd_resolved() -> None:
    """
    Let systemd-resolved own /etc/resolv.conf, so that each program sets the DNS only for its own interface.

    Without it, VPNs (Tailscale, PIA) and DHCP clients all write /etc/resolv.conf and undo each other's changes.
    After the link change, systemd-resolved restarts first, because it keeps the servers of the old file
    as global DNS servers. Then the DHCP service and Tailscale restart, because they check the link at start.
    """
    dhcp_service = HOSTS_TO_DHCP_SERVICE.get(socket.gethostname())
    if dhcp_service is None:
        return

    log.info("Ensuring systemd-resolved manages DNS...")
    shell.run_cmd("systemctl enable --now systemd-resolved", as_root=True)

    resolv_conf = Path("/etc/resolv.conf")
    resolved_stub = Path("/run/systemd/resolve/stub-resolv.conf")
    if resolv_conf.is_symlink() and resolv_conf.readlink() == resolved_stub:
        return
    shell.run_cmd(f"ln -sf {resolved_stub} {resolv_conf}", as_root=True)
    shell.run_cmd("systemctl restart systemd-resolved", as_root=True)
    shell.run_cmd(f"systemctl restart {dhcp_service} tailscaled", as_root=True)


def setup_user_timers() -> None:
    """
    Enable the systemd user timers (periodic jobs) from the configs.

    links_setup links their unit files into ~/.config/systemd/user.
    `Persistent=true` in a timer runs a job at the next boot or wake if the machine was off or asleep at the time.
    """
    log.info("Ensuring the periodic jobs with systemd user timers.")
    timer_dirs = [
        Path("configs/host_agnostic/.config/systemd/user"),
        Path(f"configs/host_specific/{platform.node()}/.config/systemd/user"),
    ]
    timers = sorted(timer.name for timer_dir in timer_dirs for timer in timer_dir.glob("*.timer"))
    user_systemctl = f"systemctl --user --machine={constants.USER}@"
    shell.run_cmd(f"{user_systemctl} daemon-reload", as_root=True)
    shell.run_cmd(f"{user_systemctl} enable --now {' '.join(timers)}", as_root=True)


def set_java_version() -> None:
    """
    Set the Java version that Freeplane needs.

    https://forum.manjaro.org/t/freeplane-refuse-to-start-after-update/116595/2
    """
    java_version = "java-17-openjdk"
    log.info(f"Ensuring Java runtime being used is {java_version}")
    shell.run_cmd(f"archlinux-java set {java_version}", as_root=True)


def apply_app_specific_config_patches() -> None:
    freeplane_config = shell.home_path() / ".config/freeplane/1.10.x/auto.properties"
    shell.ensure_file_line(
        path=freeplane_config,
        line_matcher=r"lookandfeel=.*",
        line_content="lookandfeel=com.formdev.flatlaf.FlatDarculaLaf",
    )
    shell.ensure_file_line(
        path=freeplane_config,
        line_matcher=r"standard_template=.*",
        line_content="standard_template=dark_nord_template.mm",
    )
