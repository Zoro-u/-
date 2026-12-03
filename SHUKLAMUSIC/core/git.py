# -----------------------------------------------
# 🔸 StrangerMusic Project
# 🔹 Developed & Maintained by: Shashank Shukla (https://github.com/itzshukla)
# 📅 Copyright © 2022 – All Rights Reserved
#
# 📖 License:
# This source code is open for educational and non-commercial use ONLY.
# You are required to retain this credit in all copies or substantial portions of this file.
# Commercial use, redistribution, or removal of this notice is strictly prohibited
# without prior written permission from the author.
#
# ❤️ Made with dedication and love by ItzShukla
# -----------------------------------------------
import asyncio
import shlex
from typing import Tuple
from git import Repo
from git.exc import GitCommandError, InvalidGitRepositoryError
import config
from ..logging import LOGGER


def install_req(cmd: str) -> Tuple[str, str, int, int]:
    async def install_requirements():
        args = shlex.split(cmd)
        process = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await process.communicate()
        return (
            stdout.decode("utf-8", "replace").strip(),
            stderr.decode("utf-8", "replace").strip(),
            process.returncode,
            process.pid,
        )

    return asyncio.get_event_loop().run_until_complete(install_requirements())

def git():
    import os
    import subprocess
    try:
        subprocess.run(
            ["git", "config", "--global", "--add", "safe.directory", os.getcwd()],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    try:
        repo = Repo(search_parent_directories=True)
        try:
            commit = repo.head.commit.hexsha[:7]
            LOGGER(__name__).info(f"Git Client Found [VPS DEPLOYER] commit {commit}")
        except Exception:
            LOGGER(__name__).info("Git Client Found [VPS DEPLOYER]")
    except (InvalidGitRepositoryError, Exception) as ex:
        # Not a git checkout (e.g. Docker image / zip deploy) — harmless.
        LOGGER(__name__).debug(f"Git repo check skipped ({type(ex).__name__})")
