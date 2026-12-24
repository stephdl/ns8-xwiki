#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import pathlib
import runpy
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/unit/stubs")]

import agent  # noqa: E402,F401  the stub, so a real core library is never found

SCRIPT = ROOT / "imageroot/bin/generate-xwiki-cfg"


def _not_faked(*args, **kwargs):
    pytest.fail(f"command or connection not faked by this test: {args}")


@pytest.fixture(autouse=True)
def no_real_command(monkeypatch):
    for name in ("run", "Popen", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, _not_faked)
    monkeypatch.setattr(os, "system", _not_faked)
    import socket
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", _not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, _not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", _not_faked)


class Module:
    """An empty state directory, and the script run whole in it."""

    def __init__(self, state, monkeypatch):
        self.state = state
        self.monkeypatch = monkeypatch
        self.cfg = state / "xwiki.cfg"

    def write_cfg(self, text):
        self.cfg.write_text(text)

    def write_passwords(self, text):
        (self.state / "passwords.env").write_text(text)

    def run(self, host=None):
        if host is None:
            self.monkeypatch.delenv("TRAEFIK_HOST", raising=False)
        else:
            self.monkeypatch.setenv("TRAEFIK_HOST", host)
        runpy.run_path(str(SCRIPT), run_name="__main__")

    def text(self):
        # The file is read as ISO-8859-1 by Java: it must also be plain ASCII
        return self.cfg.read_bytes().decode("ascii")


@pytest.fixture
def module(tmp_path, monkeypatch, request):
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setenv("AGENT_STATE_DIR", str(state))
    monkeypatch.chdir(tmp_path)
    # A fixed umask, restored at the end: a test sees what the script sets itself
    old_umask = os.umask(0o022)
    request.addfinalizer(lambda: os.umask(old_umask))
    return Module(state, monkeypatch)
