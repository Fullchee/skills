#!/usr/bin/env bash
# Fast-forwards the local default branch to origin, so work merged from other worktrees shows up in the main checkout.
# hooks.json runs it with "async": true, so Claude never waits for the fetch. Its last run is in claude-sync-main.log
# in the shared git folder.
set -euo pipefail

THROTTLE_SECONDS=120

common_dir=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || exit 0
git remote get-url origin >/dev/null 2>&1 || exit 0

stamp="${common_dir}/claude-sync-main.stamp"
last=0
if [[ -f ${stamp} ]]; then
	last=$(<"${stamp}")
fi
now=$(date +%s)
((now - ${last:-0} >= THROTTLE_SECONDS)) || exit 0
echo "${now}" >"${stamp}"

exec >"${common_dir}/claude-sync-main.log" 2>&1 </dev/null
# Being offline or having local commits on the default branch is normal, so a failed sync is logged, not raised.
trap 'echo "failed: exit $?"; exit 0' ERR
date "+--- %F %T from ${PWD//%/%%}"

default=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo origin/main)
default=${default#origin/}

# A hook has no terminal, so a credential prompt would hang until the timeout.
GIT_TERMINAL_PROMPT=0 git fetch --quiet origin "${default}"

checkout=$(git for-each-ref --format='%(worktreepath)' "refs/heads/${default}")
if [[ -z ${checkout} ]]; then
	git fetch --quiet . "refs/remotes/origin/${default}:refs/heads/${default}"
	exit 0
fi
if [[ ! -d ${checkout} ]]; then
	echo "skipped: ${checkout} no longer exists"
	exit 0
fi

git_dir=$(git -C "${checkout}" rev-parse --absolute-git-dir)
for operation in MERGE_HEAD rebase-merge rebase-apply CHERRY_PICK_HEAD REVERT_HEAD BISECT_LOG; do
	if [[ -e ${git_dir}/${operation} ]]; then
		echo "skipped: ${checkout} is in the middle of a git operation (${operation})"
		exit 0
	fi
done

# Another session may be editing this checkout; never change files under it.
edits=$(git -C "${checkout}" status --porcelain --untracked-files=no)
if [[ -n ${edits} ]]; then
	echo "skipped: ${checkout} has uncommitted edits"
	exit 0
fi

git -C "${checkout}" merge --ff-only --quiet "refs/remotes/origin/${default}"
