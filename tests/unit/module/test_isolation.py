#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the code catches every Exception."""

import os
import socket
import subprocess
import urllib.request

import pytest


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked():
    import agent

    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.set_env("X", "y"))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.assert_exp(False))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: agent.tasks.run("module/x", "action"))


def test_dunder_names_stay_attribute_errors():
    import agent

    assert not hasattr(agent, "__wrapped__")
    assert not hasattr(agent.tasks, "__wrapped__")


@pytest.mark.parametrize("name", ["run", "Popen", "call", "check_call", "check_output"])
def test_subprocess_not_faked(name):
    with pytest.raises(pytest.fail.Exception, match="not faked"):
        swallow(lambda: getattr(subprocess, name)(["true"]))


def test_os_system_not_faked():
    with pytest.raises(pytest.fail.Exception, match="not faked"):
        swallow(lambda: os.system("true"))


def test_urlopen_not_faked():
    with pytest.raises(pytest.fail.Exception, match="not faked"):
        swallow(lambda: urllib.request.urlopen("http://127.0.0.1/"))


@pytest.mark.parametrize("name", ["connect", "connect_ex", "sendto"])
def test_socket_not_faked(name):
    sock = socket.socket()
    try:
        with pytest.raises(pytest.fail.Exception, match="not faked"):
            swallow(lambda: getattr(sock, name)(("127.0.0.1", 9)))
    finally:
        sock.close()


def test_getaddrinfo_not_faked():
    with pytest.raises(pytest.fail.Exception, match="not faked"):
        swallow(lambda: socket.getaddrinfo("localhost", 80))
