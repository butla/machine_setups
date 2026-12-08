.EXPORT_ALL_VARIABLES:

# so we're sure what shell we're using. Bash should be quite common, right?
SHELL:=/bin/bash

SRC_DIRECTORIES:=machine_setup python_scripts_for_machine tests

LOG_DIR=/var/log/butla_upgrade

# The window gets the raw output (progress bars, prompts); the log gets a clean copy.
# - The pipe runs inside sudo, so sudo's output is the terminal. With a pipe as its output, sudo puts the command
#   in a background process group, and commands run by the script (e.g. "sudo -u butla pamac") then takes the keys.
#   Root makes the log; logrotate (as butla) still rotates it,
#   because LOG_DIR owned by butla. machine_setup's subprocesses (pamac etc.) write directly to the pipe
#   (shell.run_cmd doesn't capture).
# - 2>&1: the log also gets the Python log messages and the subprocess errors (both go to stderr).
# - sed, only for the log: removes the terminal escape codes (colors, cursor moves), then keeps only the last redraw
#   of each line (the text after its last \r). Without this, pamac progress bars made the log 6 GB.
# - pipefail: make fails when machine_setup fails, not only when tee fails.
# - logrotate: after each run (also a failed one), it moves the log to a dated file, one for each run,
#   and deletes the old ones (see butla_upgrade.logrotate). The daily logrotate timer can't do this:
#   it rotates by time, so one file could have many runs.
#   LOG_DIR is mine, so logrotate runs as me. As root, it would ignore the config, because root doesn't own it.
setup_machine:
	sudo install -d -o $(USER) $(LOG_DIR)
	sudo bash -c "set -o pipefail; python3 -m machine_setup 2>&1 | tee >(sed -u -E 's/\x1b\[[0-9;?]*[A-Za-z]//g; s/\r+$$//; s/.*\r//' >> $(LOG_DIR)/butla_upgrade.log)"; \
		status=$$?; logrotate --force --state $(LOG_DIR)/logrotate-state butla_upgrade.logrotate; exit $$status

setup_development:
	uv sync

# The below commands require setting up a virtualenv, activating it, and running `uv sync` in it.

# Static analysis can find errors in the code that can cause multiple tests to fail
# (which would produce a lot of pytest output), so we run it first.
# If we ran "test" first and got many test errors because of issues detectable by the linter,
# analyzing the cause might take longer than if we saw the linter output
# (which we wouldn't get, since "make" normally stops processing on the first error).
check: static_analysis test

check_continously:
	# --keep-going instructs "make" to not stop on the first command that fails, so we get a result for all the checks
	fd '\.py$$' machine_setup/ configs/ tests/ | entr -c make --keep-going check

format:
	@echo ===Formatting code===
	uv run ruff format $(SRC_DIRECTORIES)
	# Import sorting like isort.
	uv run ruff check $(SRC_DIRECTORIES) --select I --fix


test:
	@echo ===Tests===
	uv run pytest -v tests

test_continously:
	fd '\.py$$' $(SRC_DIRECTORIES) | entr -c make test

static_analysis: _type_check _format_check _lint

shell:
	uv run ptpython

_format_check:
	@echo ===Checking formatting===
	uv run ruff format --check $(SRC_DIRECTORIES)

_lint:
	@echo ===Checking linters===
	uv run ruff check $(SRC_DIRECTORIES)

_type_check:
	@echo ===Checking types===
	uv run mypy $(SRC_DIRECTORIES)
