"""Shared pytest setup.

Each run gets its own `tmp_path` base folder, removed when the run ends, so
the suite leaves nothing behind in the system temp folder (pytest's default
`pytest-of-<user>` folder keeps the last three runs). A per-run folder also
keeps parallel runs from different worktrees out of each other's way.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
import tempfile

_created_basetemp: str | None = None


def pytest_configure(config):
    global _created_basetemp
    if config.option.basetemp is None:
        _created_basetemp = tempfile.mkdtemp(prefix="upv-auto-pytest-")
        config.option.basetemp = _created_basetemp


def _clear_readonly_and_retry(func, path, _exc_info):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def pytest_unconfigure(config):
    global _created_basetemp
    if _created_basetemp is not None:
        # `onexc` replaces the deprecated `onerror` from Python 3.12 on.
        if sys.version_info >= (3, 12):
            shutil.rmtree(_created_basetemp, onexc=_clear_readonly_and_retry)
        else:
            shutil.rmtree(_created_basetemp, onerror=_clear_readonly_and_retry)
        _created_basetemp = None
