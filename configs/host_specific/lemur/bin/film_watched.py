#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# dependencies = ["websockets>=17,<18"]
# ///
# ruff: noqa: D101, D102, D105, D213, S603, T201, TC003
"""AI-generated, not reviewed.

Rate a film on Filmweb and move it from `niewidziane` to `widziane` on ognisko.

NAME is a part of the file or directory name (case and separators do not matter).
All the entries that match (video, subtitles, directory) move together. They must be of one film,
which means the same title and year in the name.

The rating goes through the Filmweb session in the Chromium of playwright-chromium.service.
If nobody is logged in there, the script stops before it changes anything.
The film moves only after Filmweb accepts the rating. A second run with the same arguments is safe.

Usage: film_watched.py NAME RATE [--filmweb-id ID] [--dry-run]
Example: film_watched.py "the devils" 8
"""

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import json
import re
import shlex
import subprocess
import sys
import time
from typing import Any
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from websockets.sync.client import ClientConnection, connect

HOST = "ognisko"
UNWATCHED_DIR = "/home/butla/data/filmy/niewidziane"
WATCHED_DIR = "/home/butla/data/filmy/widziane"

CHROMIUM_SERVICE = "playwright-chromium.service"
CHROMIUM_URL = "http://127.0.0.1:9222"
CHROMIUM_START_SECONDS = 30
FILMWEB_URL = "https://www.filmweb.pl"
MAX_SEARCH_HITS = 10
UNAUTHORIZED = 401

# Calls the API like the Filmweb page does: with the session cookies and the XSRF token.
CALL_API_JS = """
(async (method, path, body) => {
  const xsrf = document.cookie.match(/(?:^|; )XSRF-TOKEN=([^;]+)/)?.[1];
  const headers = {'Content-Type': 'application/json', 'x-locale': 'pl_PL'};
  if (xsrf) headers['X-XSRF-TOKEN'] = decodeURIComponent(xsrf);
  const response = await fetch('/api/v1' + path, {
    method, headers, credentials: 'include', body: body === null ? undefined : JSON.stringify(body),
  });
  return {status: response.status, text: await response.text()};
})
"""


class FilmError(Exception):
    """The film cannot be rated or moved. The message tells the user what to do."""


@dataclass(frozen=True)
class FilmName:
    title: str
    year: int | None


@dataclass(frozen=True)
class FilmwebFilm:
    id: int
    year: int | None
    titles: tuple[str, ...]

    def __str__(self) -> str:
        return f"{' / '.join(self.titles)} ({self.year}), {FILMWEB_URL}/film/x-{self.year}-{self.id}"


def normalize(text: str) -> str:
    """Lowercase words with single spaces, without accents and punctuation."""
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("ł", "l").replace("'", ""))
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[\W_]+", " ", without_accents).strip()


def parse_name(entry: str) -> FilmName:
    """Read the title and the year from a release name, e.g. `The.Devils.1971.1080p.x264.mkv`."""
    match = re.match(r"(.+?)[\W_]+(19\d\d|20[0-3]\d)(?!\d)", entry)
    if match is None:
        return FilmName(normalize(entry), None)
    return FilmName(normalize(match[1]), int(match[2]))


def find_entries(name: str, entries: list[str]) -> tuple[FilmName, list[str]]:
    """Find the entries of one film. Raise if there are none, or if they are of different films."""
    matching = [entry for entry in entries if normalize(name) in normalize(entry)]
    if not matching:
        msg = f"Nothing in {UNWATCHED_DIR} matches '{name}'."
        raise FilmError(msg)
    films = {parse_name(entry) for entry in matching}
    if len(films) > 1:
        msg = f"'{name}' matches more than one film. Give a longer name:\n" + "\n".join(matching)
        raise FilmError(msg)
    return films.pop(), matching


def pick_film(name: FilmName, candidates: list[FilmwebFilm]) -> FilmwebFilm:
    """Pick the only candidate with the same title and year. Never guess: a wrong pick rates a wrong film."""
    exact = [
        film
        for film in candidates
        if film.year == name.year and name.title in {normalize(title) for title in film.titles}
    ]
    if len(exact) != 1:
        found = "\n".join(f"{film.id}: {film}" for film in candidates) or "(no results)"
        msg = f"No single Filmweb film for '{name.title}' ({name.year}). Give --filmweb-id. Results:\n{found}"
        raise FilmError(msg)
    return exact[0]


@dataclass(frozen=True)
class Filmweb:
    """Filmweb API, called from a filmweb.pl tab in Chromium."""

    tab: ClientConnection

    def film(self, film_id: int, matched_title: str | None = None) -> FilmwebFilm:
        info = self._json("GET", f"/title/{film_id}/info")
        titles = (info.get("title"), info.get("originalTitle"), matched_title)
        return FilmwebFilm(film_id, info.get("year"), tuple(dict.fromkeys(title for title in titles if title)))

    def search(self, title: str) -> list[FilmwebFilm]:
        hits = self._json("GET", f"/search?query={urllib.parse.quote(title)}")["searchHits"]
        films = [hit for hit in hits if hit["type"] == "film"][:MAX_SEARCH_HITS]
        return [self.film(hit["id"], hit.get("matchedTitle")) for hit in films]

    def refresh_login(self) -> None:
        """Get a new access token, as the page does when the old one expires."""
        status, text = self._call("POST", "/jwt")
        if status == UNAUTHORIZED:
            msg = f"Not logged in to Filmweb. Log in at {FILMWEB_URL}/login in the Playwright Chromium window."
            raise FilmError(msg)
        self._check(status, text, "/jwt")

    def rate(self, film: FilmwebFilm, rate: int) -> None:
        response = self._json("POST", "/vote", {"entity": film.id, "rate": rate, "entityName": "film"})
        if isinstance(response, dict) and response.get("error"):
            msg = f"Filmweb rejected the rating: {response}"
            raise FilmError(msg)

    def saved_rate(self, film: FilmwebFilm) -> str:
        """Return the response of Filmweb with my rating of the film, as text."""
        path = f"/logged/vote/film/{film.id}/rate"
        status, text = self._call("GET", path)
        self._check(status, text, path)
        return text.strip()

    def _json(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        status, text = self._call(method, path, body)
        self._check(status, text, path)
        return json.loads(text) if text.strip() else None

    @staticmethod
    def _check(status: int, text: str, path: str) -> None:
        if not 200 <= status < 300:  # noqa: PLR2004
            msg = f"Filmweb {path}: HTTP {status} {text.strip()[:200]}"
            raise FilmError(msg)

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, str]:
        arguments = ", ".join(json.dumps(argument) for argument in (method, path, body))
        result = evaluate(self.tab, f"{CALL_API_JS}({arguments})")
        return result["status"], result["text"]


def evaluate(tab: ClientConnection, expression: str) -> Any:
    """Run JavaScript in the tab (Chrome DevTools Protocol) and return its result."""
    params = {"expression": expression, "awaitPromise": True, "returnByValue": True}
    tab.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": params}))
    # No protocol events are enabled, so the next message is the response.
    response = json.loads(tab.recv(timeout=60))
    if "error" in response or "exceptionDetails" in response["result"]:
        msg = f"JavaScript failed in the Filmweb tab: {response}"
        raise FilmError(msg)
    return response["result"]["result"].get("value")


def chromium_request(method: str, path: str) -> bytes:
    request = urllib.request.Request(f"{CHROMIUM_URL}{path}", method=method)  # noqa: S310
    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
        content: bytes = response.read()
    return content


def start_chromium() -> None:
    subprocess.run(["systemctl", "--user", "start", CHROMIUM_SERVICE], check=True)  # noqa: S607
    deadline = time.monotonic() + CHROMIUM_START_SECONDS
    while True:
        try:
            chromium_request("GET", "/json/version")
        except urllib.error.URLError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)
        else:
            return


@contextmanager
def filmweb_tab() -> Iterator[ClientConnection]:
    """Open a Filmweb tab in the background, and close it at the end. The other tabs stay as they are."""
    start_chromium()
    # robots.txt is on the same origin as the API, and it loads no ads and scripts.
    target = json.loads(chromium_request("PUT", f"/json/new?{FILMWEB_URL}/robots.txt"))
    try:
        with connect(target["webSocketDebuggerUrl"], max_size=None) as tab:
            deadline = time.monotonic() + CHROMIUM_START_SECONDS
            while evaluate(tab, "location.origin + ' ' + document.readyState") != f"{FILMWEB_URL} complete":
                if time.monotonic() > deadline:
                    msg = f"{FILMWEB_URL} did not load."
                    raise FilmError(msg)
                time.sleep(0.3)
            yield tab
    finally:
        chromium_request("GET", f"/json/close/{target['id']}")


def run_on_host(*command: str) -> str:
    result = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=10", HOST, shlex.join(command)],  # noqa: S607
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="part of the file or directory name")
    parser.add_argument("rate", type=int, choices=range(1, 11), metavar="RATE", help="Filmweb rating, 1 to 10")
    parser.add_argument("--filmweb-id", type=int, help="when the name does not identify one film on Filmweb")
    parser.add_argument("--dry-run", action="store_true", help="only show the film and the files")
    args = parser.parse_args()

    name, entries = find_entries(args.name, run_on_host("ls", "-1A", UNWATCHED_DIR).splitlines())
    collisions = set(entries) & set(run_on_host("ls", "-1A", WATCHED_DIR).splitlines())
    if collisions:
        msg = f"Already in {WATCHED_DIR}: {', '.join(sorted(collisions))}"
        raise FilmError(msg)

    with filmweb_tab() as tab:
        filmweb = Filmweb(tab)
        film = filmweb.film(args.filmweb_id) if args.filmweb_id else pick_film(name, filmweb.search(name.title))
        print(f"Film: {film}", "Files:", *entries, sep="\n")
        if args.dry_run:
            return
        filmweb.refresh_login()
        filmweb.rate(film, args.rate)
        print(f"Rated {args.rate}. Filmweb now has: {filmweb.saved_rate(film)}")

    sources = [f"{UNWATCHED_DIR}/{entry}" for entry in entries]
    print(run_on_host("mv", "--no-clobber", "--verbose", "--", *sources, f"{WATCHED_DIR}/"), end="")


if __name__ == "__main__":
    try:
        main()
    except FilmError as error:
        sys.exit(str(error))
