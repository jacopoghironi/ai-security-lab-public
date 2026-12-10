# Local Git and GitHub repository

Branch: `main`. GitHub owner: `jacopoghironi`.
Repository: https://github.com/jacopoghironi/ai-security-lab
Origin: https://github.com/jacopoghironi/ai-security-lab.git

Git identity is configured only for this repository: Jacopo Ghironi and the
GitHub-provided noreply address. No global Git identity was changed. The real
personal email is not used as the commit author address.

## What the three steps mean

1. Working files: source, tests and documentation on disk.
2. Staging (`git add`): choose exact file versions for the next checkpoint.
3. Commit (`git commit`): record those versions locally with author and message.
4. Push (`git push`): transfer recorded commits to the configured remote.

The initial version captures the title filter, six representative users,
18 English synthetic documents, 17 deterministic tests and documentation.
Workspace increment-delivery folders are separate. Ignore rules
exclude bytecode, environments, local databases, logs and environment files.

## Inspect the saved version

From the canonical project folder:

```text
git status --short
git log -3 --oneline
git show --stat HEAD
git diff
```

An empty status means the working files and index match the current commit.
Commit creation and push are separate operations. The exact observed commit ID
and synchronization outcome are recorded outside the repository in
the external evidence archive (not published); use that current record
instead of older preparation reports. A GitHub account and private repository
were verified on 8 December 2026. No publication of a public repository or
application deployment is part of this checkpoint.

Code, data and tests match the revision with 17 passing tests recorded in
the external evidence archive (not published) and its log. Run tests again when
program behavior, data or tests change.
