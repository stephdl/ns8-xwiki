#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import os
import re
import stat

import pytest

# Written by hand, not read from the script: a change of the list must show up here
PLUGINS = (
    "com.xpn.xwiki.plugin.skinx.JsFX,"
    "com.xpn.xwiki.plugin.skinx.CssFX,"
    "com.xpn.xwiki.plugin.skinx.SkinFileJsFX,"
    "com.xpn.xwiki.plugin.skinx.SkinFileCssFX,"
    "com.xpn.xwiki.plugin.skinx.LinkFX,"
    "com.xpn.xwiki.plugin.feed.FeedPlugin,"
    "com.xpn.xwiki.plugin.fileupload.FileUploadPlugin,"
    "com.xpn.xwiki.plugin.zipexplorer.ZipExplorerPlugin,"
    "com.xpn.xwiki.plugin.diff.DiffPlugin,"
    "com.xpn.xwiki.plugin.rightsmanager.RightsManagerPlugin,"
    "com.xpn.xwiki.plugin.jodatime.JodaTimePlugin,"
    "com.xpn.xwiki.plugin.scheduler.SchedulerPlugin,"
    "com.xpn.xwiki.plugin.mailsender.MailSenderPlugin,"
    "com.xpn.xwiki.plugin.activitystream.ActivityStreamPlugin"
)
OWN = "xwiki.plugins=org.example.Own\n"
HOME = "xwiki.home=https://wiki.example.org/\n"


def java_properties(raw):
    """A small reader of the Java properties format, to read back what Java would read."""
    # Continuation lines: an odd number of backslashes at the end joins the next line
    lines = []
    pending = None
    for physical in raw.split("\n"):
        line = physical if pending is None else pending + physical.lstrip(" \t\f")
        trailing = len(line) - len(line.rstrip("\\"))
        if trailing % 2 == 1:
            pending = line[:-1]
            continue
        pending = None
        lines.append(line)
    props = {}
    for line in lines:
        line = line.lstrip(" \t\f")
        if line == "" or line[0] in "#!":
            continue
        i = 0
        key = []
        while i < len(line) and line[i] not in "=: \t\f":
            if line[i] == "\\":
                i += 1
                key.append(unescape(line, i))
                i += 5 if line[i] == "u" else 1
                continue
            key.append(line[i])
            i += 1
        # One separator, with the white space around it
        while i < len(line) and line[i] in " \t\f":
            i += 1
        if i < len(line) and line[i] in "=:":
            i += 1
        while i < len(line) and line[i] in " \t\f":
            i += 1
        value = []
        while i < len(line):
            if line[i] == "\\":
                i += 1
                value.append(unescape(line, i))
                i += 5 if line[i] == "u" else 1
                continue
            value.append(line[i])
            i += 1
        props["".join(key)] = "".join(value)
    return props


def unescape(line, i):
    char = line[i]
    if char == "u":
        return chr(int(line[i + 1:i + 5], 16))
    return {"n": "\n", "t": "\t", "r": "\r", "f": "\f"}.get(char, char)


def test_properties_reader():
    props = java_properties("# c\n! c\na = b\nc:d\ne\\\\f=g\\u00e9h\nlong=x\\\n   y\n")
    assert props == {"a": "b", "c": "d", "e\\f": "g\u00e9h", "long": "xy"}
    assert java_properties("k=a\\\\b\\u0041\n") == {"k": "a\\bA"}


HOME_FORMS = [
    "xwiki.home=http://localhost:8080/",
    "#xwiki.home=http://localhost:8080/",
    "# xwiki.home=http://localhost:8080/",
    "xwiki.home = http://localhost:8080/",
    "#xwiki.home = http://localhost:8080/",
    "# xwiki.home =",
    "xwiki.home=",
]


@pytest.mark.parametrize("form", HOME_FORMS)
def test_home_replaced_in_place(module, form):
    module.write_cfg(f"first=1\n{OWN}{form}\nlast=2\n")
    module.run(host="wiki.example.org")
    assert module.text() == f"first=1\n{OWN}{HOME}last=2\n"


def test_home_added_when_missing(module):
    module.write_cfg(f"first=1\n{OWN}last=2\n")
    module.run(host="wiki.example.org")
    assert module.text() == f"first=1\n{OWN}last=2\n{HOME}"


def test_home_added_after_a_last_line_without_newline(module):
    module.write_cfg(f"first=1\n{OWN}last=2")
    module.run(host="wiki.example.org")
    assert module.text() == f"first=1\n{OWN}last=2\n{HOME}"


def test_home_replaced_once_with_two_entries(module):
    module.write_cfg(f"{OWN}xwiki.home=http://one/\n#xwiki.home=http://two/\n")
    module.run(host="wiki.example.org")
    assert module.text() == f"{OWN}{HOME}{HOME}"


@pytest.mark.parametrize("host", [None, ""])
def test_home_commented_out_without_host(module, host):
    module.write_cfg(f"first=1\n{OWN}xwiki.home=http://localhost:8080/\nlast=2\n")
    module.run(host=host)
    assert module.text() == f"first=1\n{OWN}# xwiki.home=http://localhost:8080/\nlast=2\n"


def test_home_with_spaces_commented_out_without_host(module):
    module.write_cfg(f"{OWN}xwiki.home = http://localhost/\n")
    module.run()
    assert module.text() == f"{OWN}# xwiki.home = http://localhost/\n"


@pytest.mark.parametrize("line", ["#xwiki.home=http://x/", "# xwiki.home=http://x/", "# xwiki.home ="])
def test_commented_home_stays_without_host(module, line):
    module.write_cfg(f"{OWN}{line}\n")
    module.run()
    assert module.text() == f"{OWN}{line}\n"


def test_home_not_added_without_host(module):
    module.write_cfg(f"first=1\n{OWN}")
    module.run()
    assert module.text() == f"first=1\n{OWN}"


OTHER_KEYS = (
    "xwiki.homepage=keep1\n"
    "xwiki.home.alias=keep2\n"
    "#xwiki.homepage=keep3\n"
    "my.xwiki.home=keep4\n"
    "xwiki.superadminpassword2=keep5\n"
    "xwiki.superadminpassword.old=keep6\n"
)


def test_other_keys_with_the_same_start_stay_with_host(module):
    module.write_cfg(OWN + OTHER_KEYS)
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=secret\n")
    module.run(host="wiki.example.org")
    assert module.text() == f"{OWN}{OTHER_KEYS}{HOME}xwiki.superadminpassword=secret\n"


def test_other_keys_with_the_same_start_stay_without_host(module):
    module.write_cfg(OWN + OTHER_KEYS + "xwiki.home=http://x/\n")
    module.run()
    assert module.text() == f"{OWN}{OTHER_KEYS}# xwiki.home=http://x/\n"


PASSWORDS = [
    "plain",
    "back\\slash",
    "two\\\\slashes",
    "trailing\\",
    "\\u0041 text",
    "\\n and \\t text",
    "caf\u00e9 \u00e0 \u00fc",
    "price \u20ac",
    "a=b",
    "a:b",
    "$HOME $1 \\1 \\g<0> ${x}",
    "with space inside",
    "#not-a-comment",
    "!not-a-comment",
]


@pytest.mark.parametrize("password", PASSWORDS)
def test_password_read_back_by_java(module, password):
    module.write_cfg(f"{OWN}xwiki.superadminpassword=old\n")
    module.write_passwords(f"XWIKI_SUPERADMIN_PASSWORD={password}\n")
    module.run(host="wiki.example.org")
    props = java_properties(module.text())
    assert props["xwiki.superadminpassword"] == password
    assert props["xwiki.plugins"] == "org.example.Own"
    assert props["xwiki.home"] == "https://wiki.example.org/"
    assert len(re.findall(r"^xwiki\.superadminpassword=", module.text(), re.MULTILINE)) == 1


def test_password_text_with_backslash(module):
    module.write_cfg(OWN)
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=a\\b\\\\c\n")
    module.run()
    assert module.text() == f"{OWN}xwiki.superadminpassword=a\\\\b\\\\\\\\c\n"


def test_password_text_with_accent(module):
    module.write_cfg(OWN)
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=caf\u00e9 \u20ac\n")
    module.run()
    assert module.text() == f"{OWN}xwiki.superadminpassword=caf\\u00e9 \\u20ac\n"


@pytest.mark.parametrize("form", [
    "xwiki.superadminpassword=old",
    "#xwiki.superadminpassword=old",
    "# xwiki.superadminpassword = old",
])
def test_password_replaced_in_place(module, form):
    module.write_cfg(f"first=1\n{OWN}{form}\nlast=2\n")
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=new\n")
    module.run()
    assert module.text() == f"first=1\n{OWN}xwiki.superadminpassword=new\nlast=2\n"


def test_password_added_when_missing(module):
    module.write_cfg(f"first=1\n{OWN}")
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=new\n")
    module.run()
    assert module.text() == f"first=1\n{OWN}xwiki.superadminpassword=new\n"


def test_password_taken_from_its_own_variable_only(module):
    module.write_cfg(OWN)
    module.write_passwords(
        "XWIKI_SUPERADMIN_PASSWORD_OLD=wrong1\n"
        "OTHER=wrong2\n"
        "XWIKI_SUPERADMIN_PASSWORD=right\n"
        "XWIKI_SUPERADMIN_PASSWORD=wrong3\n"
    )
    module.run()
    assert module.text() == f"{OWN}xwiki.superadminpassword=right\n"


@pytest.mark.parametrize("passwords", [None, "", "XWIKI_SUPERADMIN_PASSWORD=\n", "OTHER=value\n"])
def test_no_password_leaves_the_line(module, passwords):
    module.write_cfg(f"{OWN}xwiki.superadminpassword=kept\n")
    if passwords is not None:
        module.write_passwords(passwords)
    module.run()
    assert module.text() == f"{OWN}xwiki.superadminpassword=kept\n"


def test_no_password_adds_no_line(module):
    module.write_cfg(OWN)
    module.run()
    assert module.text() == OWN


@pytest.mark.parametrize("start", [None, ""])
def test_plugins_written_in_an_empty_file(module, start):
    if start is not None:
        module.write_cfg(start)
    module.run(host="wiki.example.org")
    props = java_properties(module.text())
    assert props["xwiki.plugins"] == PLUGINS
    assert props["xwiki.home"] == "https://wiki.example.org/"
    assert len(re.findall(r"^xwiki\.plugins=", module.text(), re.MULTILINE)) == 1


def test_plugins_line_in_an_empty_file(module):
    module.run()
    assert module.text().strip("\n") == f"xwiki.plugins={PLUGINS}"


def test_plugins_kept_in_a_full_file(module):
    full = f"first=1\n{OWN}last=2\n"
    module.write_cfg(full)
    module.run()
    assert module.text() == full


def test_plugins_kept_when_the_line_is_empty(module):
    module.write_cfg("first=1\nxwiki.plugins=\nlast=2\n")
    module.run()
    assert module.text() == "first=1\nxwiki.plugins=\nlast=2\n"


@pytest.mark.parametrize("case", ["empty", "own", "full"])
def test_second_run_changes_nothing(module, case):
    if case == "own":
        module.write_cfg(f"first=1\n{OWN}xwiki.home=http://x/\nlast=2\n")
    elif case == "full":
        module.write_cfg(f"first=1\n#xwiki.home=http://x/\n# xwiki.superadminpassword =\n{OWN}last=2\n")
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=caf\u00e9\\x\n")
    module.run(host="wiki.example.org")
    first = module.cfg.read_bytes()
    module.run(host="wiki.example.org")
    assert module.cfg.read_bytes() == first


def test_second_run_without_host_changes_nothing(module):
    module.write_cfg(f"{OWN}xwiki.home=http://x/\n")
    module.run()
    first = module.cfg.read_bytes()
    module.run()
    assert module.cfg.read_bytes() == first


def test_other_lines_stay(module):
    other = (
        "# a comment with xwiki.home in it\n"
        "\n"
        "xwiki.encoding=UTF-8\n"
        "xwiki.store.hibernate.path=C:\\dir\\1\\g<0>\n"
        "   indented=value\n"
        "xwiki.authentication.validationKey=$secret\n"
    )
    module.write_cfg(f"{other}{OWN}xwiki.home=http://x/\n")
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=pw\n")
    module.run(host="wiki.example.org")
    assert module.text() == f"{other}{OWN}{HOME}xwiki.superadminpassword=pw\n"


@pytest.mark.parametrize("umask", [0o022, 0o000])
def test_file_is_private(module, umask):
    os.umask(umask)
    module.write_cfg(OWN)
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=pw\n")
    module.run(host="wiki.example.org")
    assert stat.S_IMODE(module.cfg.stat().st_mode) == 0o600


def test_world_readable_file_becomes_private(module):
    module.write_cfg(OWN)
    module.cfg.chmod(0o644)
    module.run()
    assert stat.S_IMODE(module.cfg.stat().st_mode) == 0o600


def test_no_temporary_file_left(module):
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=pw\n")
    module.run(host="wiki.example.org")
    module.run(host="wiki.example.org")
    assert sorted(os.listdir(module.state)) == ["passwords.env", "xwiki.cfg"]


def test_passwords_file_is_not_changed(module):
    module.write_passwords("XWIKI_SUPERADMIN_PASSWORD=pw\n")
    module.run(host="wiki.example.org")
    assert (module.state / "passwords.env").read_text() == "XWIKI_SUPERADMIN_PASSWORD=pw\n"
