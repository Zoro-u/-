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
    REPO_LINK = config.UPSTREAM_REPO
    if config.GIT_TOKEN:
        GIT_USERNAME = REPO_LINK.split("com/")[1].split("/")[0]
        TEMP_REPO = REPO_LINK.split("https://")[1]
        UPSTREAM_REPO = f"https://{GIT_USERNAME}:{config.GIT_TOKEN}@{TEMP_REPO}"
    else:
        UPSTREAM_REPO = config.UPSTREAM_REPO
    try:
        repo = Repo()
        LOGGER(__name__).info(f"Git Client Found [VPS DEPLOYER]")
    except (GitCommandError, InvalidGitRepositoryError):
        LOGGER(__name__).info(f"Invalid Git Command")
        try:
            _bootstrap_repo(UPSTREAM_REPO)
        except Exception as error:
            LOGGER(__name__).warning(
                f"Upstream git bootstrap skipped "
                f"({type(error).__name__}: {error}); continuing with the "
                "code already on disk."
            )
    except Exception as error:
        # Missing git binary, dubious ownership, read-only filesystem, etc.
        # None of these should stop the bot from starting.
        LOGGER(__name__).warning(
            f"Git check skipped ({type(error).__name__}: {error}); "
            "continuing with the code already on disk."
        )


def _bootstrap_repo(UPSTREAM_REPO):
    """Initialise a repo from upstream when running without .git."""
    repo = Repo.init()
    if "origin" in repo.remotes:
        origin = repo.remote("origin")
    else:
        origin = repo.create_remote("origin", UPSTREAM_REPO)
    origin.fetch()
    repo.create_head(
        config.UPSTREAM_BRANCH,
        origin.refs[config.UPSTREAM_BRANCH],
    )
    repo.heads[config.UPSTREAM_BRANCH].set_tracking_branch(
        origin.refs[config.UPSTREAM_BRANCH]
    )
    repo.heads[config.UPSTREAM_BRANCH].checkout(True)
    try:
        repo.create_remote("origin", config.UPSTREAM_REPO)
    except BaseException:
        pass
    nrs = repo.remote("origin")
    nrs.fetch(config.UPSTREAM_BRANCH)
    try:
        nrs.pull(config.UPSTREAM_BRANCH)
    except GitCommandError:
        repo.git.reset("--hard", "FETCH_HEAD")
    install_req("pip3 install --no-cache-dir -r requirements.txt")
    LOGGER(__name__).info(f"Fetching updates from upstream repository...")
