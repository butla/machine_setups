import socket


def get_packages_for_host() -> set[str]:
    return HOSTS_TO_PACKAGES.get(socket.gethostname(), FULL_PACKAGES)


PACMAN_NO_GUI_PACKAGES = {
    # =========================
    # lightweight CLI programs
    # =========================
    "neovim",  # text editor
    "httpie",  # nice HTTP calling tool
    "curl",  # traditional HTTP calling tool
    "wget",  # download files from the web
    "htop",  # see system resource usage
    "base-devel",  # basic compilers, etc
    "make",
    "logrotate",  # rotates butla_upgrade.log after each "make setup_machine" run
    "cmake",
    "entr",  # rerunning commands on file changes
    "fd",  # file finder
    "fzf",  # fuzzy search
    "jq",  # JSON processor
    "the_silver_searcher",  # text search in code files
    "git",
    "glab",  # GitLab CLI (MRs, pipelines, job logs); token from GITLAB_TOKEN
    "nmap",  # network scanner
    "sipcalc",  # network/IP address calculator
    "ranger",  # file manager
    "tmux",  # terminal multiplexer
    "tree",  # shows file trees
    "hunspell",  # CLI spellchecker
    "hunspell-en_us",
    "hunspell-pl",
    "pandoc",  # universal document converter
    "whois",  # looks up information about Internet domains
    "nethogs",  # "top"-like thing for showing network transfers
    "iotop",  # "top"-like thing for showing disk IO
    "sshfs",  # mounting remote filesystems with SSH
    "tailscale",  # VPN mesh, lets me reach my machines (e.g. ognisko) from outside of the home network
    "exfat-utils",  # FUSE exFAT driver; mounts exfat without the kernel module (e.g. after a kernel upgrade)
    "borg",  # backup solution
    "wavemon",  # WiFi monitor
    "twine",  # PyPI package release helper
    "yamllint",
    "yq",  # utility for getting stuff from YAMLs
    "strace",  # monitoring process's syscalls
    "python-virtualenvwrapper",  # Python virtualenv manager
    "flake8",
    "python-poetry",  # python dependency manager
    "python-pipx",  # managing Python apps in isolated virtualenvs
    "uv",  # Python package and tool manager. Runs mcp-atlassian for Claude Code.
    "python-eyed3",  # mp3 metadata viewer
    "lm_sensors",  # provides "sensors" for reading temperature readings
    "bluez-utils",  # provides "bluetoothctl"
    "tesseract",  # OCR
    "tesseract-data-pol",
    "tesseract-data-eng",
    "zsh",  # my preferred shell
    "zsh-theme-powerlevel10k",  # a ZSH theme
    "powerline-fonts",  # needed for powerlevel10k theme
    "awesome-terminal-fonts",  # needed for powerlevel10k theme
    "zsh-autosuggestions",  # ZSH plugin for suggestions of past commands
    "zsh-completions",  # additional completions for ZSH
    "lolcat",  # colorful printing in the terminal
    "cowsay",  # ASCII talking animals
    "asciinema",  # recording terminal sessions
    "sl",  # steam locomotive
    "mediainfo",  # CLI for getting info about media files, used by ranger
    "glances",  # single view of multiple system load metrics
    "dog",  # DNS lookup.
    "ldns",  # another DNS lookup. Provides "drill", which gives more info than "dog".
    "gnu-netcat",  # TCP client/listener
    "gendesk",  # desktop file generator for apps, used while building some AUR packages
    "yt-dlp",  # download video and audio from YouTube
    "bat",  # cat with syntax highlighting
    "zip",
    "unzip",
    "rsync",
    # Convert USB drives, so that you make bootable USBs by copying over an (Linux/Windows) ISO file.
    # woeusb from AUR can be an alternative.
    "ventoy",
    "syncthing",  # file synchronization
    "dos2unix",  # convert Windows line endings to Unix ones
    "cronie",  # anacron implementation
    "odt2txt",  # for preview of OpenDocument in ranger
    "hd-idle",  # tool for spinning down hard disks after inactivity or immediately
    "smartmontools",  # has smartctl - utility for getting drive diagnostics
    "manjaro-check-repos",  # has mbn tool for comparing packages across different Manjaro branches
    "toilet",  # printing large letters in terminal
    "pre-commit",  # running pre-commit hooks for development
    "yubikey-manager",  # CLI Yubikey usage. Backup in case yubico-authenticator-bin doesn't work.
    "yubikey-personalization",  # needed for OTP slots to work on yubikey
    # =========================
    # CLI programs for GUIs
    # =========================
    "libnotify",  # desktop notifications
    "xsel",  # working with the desktop clipboard from the CLI
    "xclip",  # as above
    "ueberzug",  # needed for ranger's image previews
    "libcanberra",  # needed for "canberra-gtk-play -i bell" for testing that sound is on
    "xorg-xinput",  # can be used to manage input devices (keyboards, touchpads)
    "jre17-openjdk",  # Java runtime for programs like freeplane
    "swh-plugins",  # some audio plugins for shotcut
    "libva-intel-driver",  # for OBS
    "sndio",  # for OBS
    "v4l2loopback-dkms",  # for OBS
    # =========================
    # heavy CLI programs for development
    # =========================
    "terraform",  # infrastructure management
    "docker",
    "docker-compose",
    "docker-buildx",
    "rust",  # Rust programming language tools
    "go",  # Go programming language tools
    "npm",  # NodeJS package manager. Useful for some tools.
    "nvm",  # NodeJS version management
    "texlive-binextra",  # for generating HTML from Markdown with Pandoc
    "aws-cli-v2",  # for AWS and Digital Ocean CLIs
    "ollama",  # running LLM AI models locally
}

# Python CLI tools installed in isolated virtualenvs
PIPX_PACKAGES = {
    "ptpython",  # nice Python interactive shell
    "ruff",  # Python linter and formatter
}

# NodeJS CLI tools installed globally. Pinned, because they're run by AI agents.
NPM_PACKAGES = {
    "@playwright/mcp@0.0.83",  # browser automation MCP server for Claude Code. Uses "chromium".
    "@mermaid-js/mermaid-cli@11.17.0",  # "mmdc": renders Mermaid diagrams to SVG/PNG/PDF
}

PACMAN_GUI_PACKAGES = {
    # =========================
    # GUI programs
    # =========================
    "kitty",  # my preferred terminal emulator
    "arandr",  # displays' manager
    "brave-browser",  # my preferred browser
    "meld",  # visual diff tool
    # A password manager. Not in this repo: Security/QuickUnlock=false in ~/.local/state/keepassxc/keepassxc.ini
    # (a local setting: KeePassXC 2.8 ignores it in ~/.config). Without it, unlock asks for the login password.
    "keepassxc",
    "pix",  # a good image viewer
    "gimp",  # image editor
    "digikam",  # a photo manager
    "inkscape",  # vector graphics creator
    "snapshot",  # taking photos and videos with the camera/webcam
    "okular",  # my preferred PDF viewer
    "xournalpp",  # PDF editor
    "obsidian",  # Markdown editor with a live preview that renders Mermaid diagrams
    "simple-scan",  # simple scanner operation
    "mpv",  # a nice video player with fast jumping and subtitle adjustment
    "vlc",  # an alternative video player, that's more widely used
    "vlc-plugins-extra",  # VLC plugins. I want universal plug n' play for DLNA access
    "kolourpaint",  # Microsoft Paint clone
    "signal-desktop",  # private communicator
    "discord",  # communicator / chat
    "qbittorrent",
    "qbittorrent-nox",  # non-GUI version of the torrent app
    "virtualbox",
    "libreoffice-still",
    "adapta-maia-theme",  # a theme for XFCE that I like
    "kvantum-manjaro",  # themes for QT apps
    "krita",  # drawing program with tablet support
    "audacity",  # sound editor
    "system-config-printer",  # Manjaro or XFCE printer setup GUI
    "qt6ct",  # QT6 theme configurator, needed for new qbittorent
    "xsensors",  # shows hardware sensor info, like temperatures
    "psensor",  # temperature sensors chart
    "gnome-system-monitor",  # nice GUI to show resource usage charts
    "dconf-editor",  # find and edit Gnome/GTK app settings
    "strawberry",  # music player, Clementine replacement
    "freeplane",  # mind-mapping tool, successor to freemind
    "shotcut",  # a video editor
    "obs-studio",  # video recording
    "chromium",  # browser used by automations with Playwright
    "dbeaver",  # universal DB client. Supports SQL Server
    "drawio-desktop",  # diagramming tool
    "gnome-shell-extension-caffeine",  # prevent system from sleeping
}

AUR_NO_GUI_PACKAGES = {
    "wrk",  # HTTP application benchmarking tool
    "hollywood",  # "Fill your console with Hollywood melodrama technobabble"
    "qbittorrent-cli-bin",  # CLI for the non-GUI torrent client, TODO, make it work
    "battop",  # battery stats
    "dstask",  # task/note manager, git-based
    "mactelnet",  # connec to to MikroTik routers with with their MAC
    "smem",  # shows process memory usage
}

AUR_GUI_PACKAGES = {
    "slack-desktop",
    "spotify",
    "tor-browser-bin",
    "zoom",  # video conferencing
    # OTP with a Yubikey connected over USB, replaces faulty "yubioath-desktop"
    # https://bugs.archlinux.org/task/76325
    "yubico-authenticator-bin",
}

PACMAN_WORK_PACKAGES: set[str] = set()

# Removed, because it stopped working: "rambox-pro-bin" (client for multiple Microsoft Suite accounts).
AUR_WORK_PACKAGES: set[str] = set()

WORK_PACKAGES = PACMAN_WORK_PACKAGES | AUR_WORK_PACKAGES

NO_GUI_PACKAGES = PACMAN_NO_GUI_PACKAGES | AUR_NO_GUI_PACKAGES
FULL_PACKAGES = NO_GUI_PACKAGES | PACMAN_GUI_PACKAGES | AUR_GUI_PACKAGES

NOT_PRESENT_IN_MANJARO_ARM_PACKAGES = {
    "pandoc",
    "hollywood",
    "manjaro-check-repos",
    "battop",
    "libva-intel-driver",
}
_arm_exclusions_not_present_in_list_of_all = NOT_PRESENT_IN_MANJARO_ARM_PACKAGES - FULL_PACKAGES
_arm_excluded_packages_are_in_list_of_all = not bool(_arm_exclusions_not_present_in_list_of_all)
if not _arm_excluded_packages_are_in_list_of_all:
    message = (
        "Some of the packages excluded on ARM aren't in the list of all packages. "
        f"Remove outdated exclusions!: {_arm_exclusions_not_present_in_list_of_all}"
    )
    raise ValueError(message)

MAIN_MACHINE_ADDITIONAL_AUR_PACKAGES = {"dropbox", "dropbox-cli", "exodus"}
MAIN_MACHINE_PACKAGES = FULL_PACKAGES | MAIN_MACHINE_ADDITIONAL_AUR_PACKAGES

# For os_configuration.use_systemd_resolved. It conflicts with openresolv, which lemur has.
OGNISKO_ADDITIONAL_PACKAGES = {"systemd-resolvconf"}

HOSTS_TO_PACKAGES = {
    "ognisko": (NO_GUI_PACKAGES - NOT_PRESENT_IN_MANJARO_ARM_PACKAGES) | OGNISKO_ADDITIONAL_PACKAGES,
    "alien": MAIN_MACHINE_PACKAGES,
    "lemur": MAIN_MACHINE_PACKAGES | WORK_PACKAGES,
}
