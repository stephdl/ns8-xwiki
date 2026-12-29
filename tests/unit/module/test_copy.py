#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A restore, a clone and a move keep the settings of their source, without a certificate."""

import io
import json
import os
import runpy
import sys
import types

import agent
import pytest
from conftest import ROOT

ACTIONS = ROOT / "imageroot/actions"
STEPS = ["clone-module/50Traefik", "restore-module/50traefik"]
SOURCE = {"TRAEFIK_HOST": "wiki.example.org", "JAVA_HEAP_MB": "3072", "SUPERADMIN_PASSWORD_SET": "True"}


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """Run the last step of a clone or a restore with a fake agent."""
    monkeypatch.chdir(tmp_path)
    done = types.SimpleNamespace(env={}, tasks=[], exit_code=0)

    def run_task(**kwargs):
        done.tasks.append(kwargs)
        return {"exit_code": done.exit_code}

    def assert_exp(condition, message=""):
        assert condition, message

    monkeypatch.setattr(agent, "set_env", done.env.__setitem__, raising=False)
    monkeypatch.setattr(agent, "assert_exp", assert_exp, raising=False)
    monkeypatch.setattr(agent.tasks, "run", run_task, raising=False)

    def run(step, source):
        # What the core leaves in the copy: only the variables create-module did not set
        agent.write_envfile("environment.clone-module", source)
        env = {**source, "AGENT_ID": "module/xwiki2", "SUPERADMIN_PASSWORD_SET": "False"}
        monkeypatch.setattr(os, "environ", env)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"environment": source})))
        try:
            runpy.run_path(str(ACTIONS / step), run_name="__main__")
        except SystemExit as ex:
            assert not ex.code
        return done

    run.done = done
    return run


@pytest.mark.parametrize("step", STEPS)
def test_a_copy_keeps_the_settings_without_a_certificate(copy, step):
    done = copy(step, SOURCE)
    assert [task["action"] for task in done.tasks] == ["configure-module"]
    assert done.tasks[0]["data"] == {"host": "wiki.example.org", "lets_encrypt": False, "java_heap_mb": 3072}


@pytest.mark.parametrize("step", STEPS)
def test_a_never_configured_instance_is_not_configured(copy, step):
    assert copy(step, {"SUPERADMIN_PASSWORD_SET": "False"}).tasks == []


@pytest.mark.parametrize("step", STEPS)
def test_a_failed_configuration_fails_the_copy(copy, step):
    copy.done.exit_code = 1
    with pytest.raises(AssertionError):
        copy(step, SOURCE)


@pytest.mark.parametrize("value", ["True", "False"])
def test_a_clone_knows_if_the_superadmin_password_was_chosen(copy, value):
    done = copy("clone-module/50Traefik", {**SOURCE, "SUPERADMIN_PASSWORD_SET": value})
    assert done.env == {"SUPERADMIN_PASSWORD_SET": value}


def validate_host(monkeypatch, host, saved):
    """Run the host check of configure-module while another route already uses every host."""
    monkeypatch.setattr(agent, "set_weight", lambda *args: None, raising=False)
    monkeypatch.setattr(agent, "set_status", lambda *args: None, raising=False)
    monkeypatch.setattr(agent, "http_route_in_use", lambda **kwargs: True, raising=False)
    monkeypatch.setattr(os, "environ", {"TRAEFIK_HOST": saved})
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"host": host})))
    runpy.run_path(str(ACTIONS / "configure-module/01Hostname_validation"), run_name="__main__")


def test_a_copy_may_share_the_host_of_its_source(monkeypatch):
    validate_host(monkeypatch, "wiki.example.org", saved="wiki.example.org")


def test_a_new_host_already_in_use_is_refused(monkeypatch, capsys):
    with pytest.raises(SystemExit) as ex:
        validate_host(monkeypatch, "other.example.org", saved="wiki.example.org")
    assert ex.value.code == 2
    assert json.loads(capsys.readouterr().out)[0]["error"] == "domain_already_used_in_traefik"
