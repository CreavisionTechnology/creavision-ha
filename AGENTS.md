# Working in this repository

It is public, and so is everything in it for good: files, commit messages, author addresses, pull request text,
pictures, and versions deleted later.

- **Never in here:** keys, tokens or passwords, also old or test ones; anything from a real home (readings, entity
  and device names, network addresses, Wi-Fi names, places); server code, internal addresses, or links to private
  repositories and projects.
- **Examples are written new,** for a made-up house. Never take a real file and remove things from it. Use the
  addresses and names reserved for documentation, listed in `tools/check_public.py`.
- Commit with GitHub's no-reply address. For merges on the site, GitHub's setting "Keep my email addresses private"
  does the same.
- Before pushing: `python3 tools/check_public.py` and `tools/check_secrets.sh`. Run `git config core.hooksPath .githooks`
  once in every clone, and both run at every push. After the push it is too late: it is public.
- Workflows use GitHub's own machines, read-only rights, actions pinned to a commit and images pinned to a digest.
  No secrets in workflows that run on pull requests.
- If a secret got in, end it first. Deleting the commit does not undo it.
- Changes come through a pull request, and only the owner merges.
