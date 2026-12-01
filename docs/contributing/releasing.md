# Releasing

How a version reaches PyPI. [release.yml](../../.github/workflows/release.yml) publishes it from
its tag: it builds the sdist and wheel once, checks them, uploads them to TestPyPI, and uploads
the same files to PyPI once a maintainer approves. Uploads use
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so no token is stored anywhere.

## Set up once

On [PyPI](https://pypi.org) and on [TestPyPI](https://test.pypi.org), which takes an account of
its own, with two-factor authentication on in each:

1. Add a **pending publisher**, under **Account → Publishing**: project `treepos`, owner
   `treepos`, repository `treepos`, workflow `release.yml`, and environment `pypi` on PyPI or
   `testpypi` on TestPyPI. The first release creates the project from it. Until then it doesn't
   reserve the name, and someone who takes the name first voids it.
2. On GitHub, make the environments and protect the release tags:
   [github-setup.md](github-setup.md#5-make-the-release-environments), steps 5 and 6.

A publisher belongs to the project, not to whoever added it, so check each project's publishers
when a maintainer leaves.

## Make a release

1. **Choose the version**: a final one such as `0.2.0`, or a pre-release such as `0.2.0a1`,
   `0.2.0b1` or `0.2.0rc1`. Those are the forms whose tags start the workflow. Until 1.0, what
   counts as breaking is in [git.md](git.md#commit-messages).
2. **Set it**, on a branch: `uv version <version>`, then `uv run pytest --update-golden`, since
   the case golden files record it. Land it on `main` as `build: release <version>`.
3. **Pin the action to it.** [`build.yml`](../../.github/workflows/build.yml) runs the action at
   the commit it pins, which is the code a runner gets ([actions.md](../actions.md)). Point both
   pins at step 2's commit as it landed on `main`, and land that as
   `ci(actions): pin the action to <version>`. The release refuses a tag whose code differs from
   the pinned commit's anywhere but `build.yml`, so land nothing else in between.
4. **Tag the pin commit and push the tag**, once `ci` has passed on it. Only an organization
   owner can push a `v*` tag ([github-setup.md](github-setup.md#6-protect-release-tags)).

   ```sh
   git tag -a v<version> -m v<version>
   git push origin v<version>
   ```

5. **Check TestPyPI, then approve.** Look at <https://test.pypi.org/p/treepos>: the version, the
   README and its links. Then in the run on GitHub, choose **Review deployments** and approve
   `pypi`.

If the run fails before it uploads anything, delete the tag (`git push origin :v<version>`, then
`git tag -d v<version>`), fix the cause, and tag again. Once TestPyPI has the files, a version
can't be reused: if something is wrong, reject the `pypi` deployment, fix it, and release the
next version, since neither index takes a version twice, even once it's deleted. A release
already on PyPI that turns out broken is [yanked](https://pypi.org/help/#yanked), never deleted,
so anyone who pinned it can still install it.
