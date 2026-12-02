# Releases

## Checking a release you downloaded

Every release has `SHA256SUMS`, and every file in it has a signed
build-provenance attestation.

```
sha256sum -c SHA256SUMS                       # the files are what was published
gh attestation verify Stump-1.0.0-beta.92.zip --repo ruderigo/SandBox_Stump_On   # or --repo ruderigo/LaBuche-Stump
```

The second proves the file was built by that repository's release
workflow from the tagged commit (Sigstore, no key to manage: GitHub's
identity signs it). On macOS `sha256sum` is `shasum -a 256`.

When the release is also signed with the project's **Reticulum
identity**, there's a `SHA256SUMS.rnsig`:

```
pip install rns          # or rnspure
python3 scripts/sign_release.py verify SHA256SUMS SHA256SUMS.rnsig RELEASE_SIGNING_KEY.txt
```

That needs nothing but Reticulum, so it works offline, on a laptop at
the node or a handheld. From 1.0.0-beta.2 on, the release zip itself
carries `scripts/sign_release.py` and `RELEASE_SIGNING_KEY.txt` — but a
key that came inside the download proves nothing about that download:
compare it once with the one published in the repository. The release
identity is `d88b72f6e0deb5991f5a5aed5f3f3cdd`. `MANIFEST.json` gives the size and SHA-256 of
every file *inside* every zip, e.g. to check one file on a node.

**Reproducible:** `python3 scripts/build_arborist.py dist/`, then
`python3 scripts/build_release.py <version> dist/` on the tagged commit,
gives byte-identical files: same `SHA256SUMS`. (The release zip carries
`Arborist-<version>.html` when it's in `dist/`, so build it first.)

## Making a release

1. Set `STUMP_RELEASE` in `final_firmware/example_node.py` (e.g.
   `1.0.0-beta.96`). Changing any firmware file means rebuilding the
   Provisioner's manifest (`tests/README.md`).
2. Add a `## 1.0.0-beta.96` section at the top of `CHANGELOG.md`: it
   becomes the release notes.
3. `python3 tests/run.py` passes.
4. Commit, then tag and push:

   ```
   git tag -a v1.0.0-beta.96 -m "Stump 1.0.0-beta.96"     # or -s to sign the tag with your GPG/SSH key
   git push origin main v1.0.0-beta.96
   ```

The **Release** workflow refuses a tag that doesn't match
`STUMP_RELEASE` or has no changelog section, runs the whole test suite,
builds the files, signs, attests and publishes. A beta is published as a
pre-release here. On LaBuche-Stump every release is a full release: there
the `b` names the beta build that made it to stable.

**The release names** (from 2 Dec 2026): in the sandbox a release reads
`1.0.0-beta.96`, tag `v1.0.0-beta.96`. On LaBuche-Stump the same beta reads
`1.0.0.b.96`, tag `v1.0.0.b.96`: the `b` names the beta build that made it
to stable. The Release workflow refuses the other repository's name.
Everything that reads a release takes both: the Stump OS updater, the chain's
beacon check, FireFly Android (0.7.1 on). A version with no beta number
(`1.0.0`) comes after every beta.

## Stable releases: promoting a beta to LaBuche-Stump

[LaBuche-Stump](https://github.com/ruderigo/LaBuche-Stump) holds the stable
releases. A beta goes there once it has run on real Stumps. Its files go
over unchanged but for its name: a stable release is the beta it came from,
`STUMP_RELEASE` aside.

1. Pick the sandbox tag, e.g. `v1.0.0-beta.96`.
2. On LaBuche-Stump's `main`, one commit whose files are exactly that
   commit's, except two lines: `STUMP_RELEASE = "1.0.0.b.96"` in
   `final_firmware/example_node.py`, and the changelog heading
   `## 1.0.0.b.96`. Message `Stump 1.0.0.b.96`, saying "Promoted from
   SandBox_Stump_On" and naming the sandbox commit. LaBuche-Stump's history
   is its own (one commit per stable release); it shares no commit with
   the sandbox's, so a clone of one can't `git pull` the other.
3. Tag that commit `v1.0.0.b.96`, and push the tag **alone**. GitHub
   starts no workflow for any tag when more than three are pushed in one
   `git push`: in November 2026 a batch push left betas 53 to 87 without
   releases.
4. LaBuche-Stump's Release workflow (the same as the sandbox's) checks,
   builds, signs with the same release identity and publishes, Stump OS
   and its Imager catalogue included.

The README is the same file in both repositories, so it never says "this
repository": it names both.

## The release identity (optional, once)

```
pip install rns
python3 scripts/sign_release.py keygen release.identity
```

- Keep `release.identity` somewhere safe and offline: anyone with it
  can sign as the project. Losing it means a new key that users must
  learn to trust again.
- Put the base64 it prints in the repository secret
  **`STUMP_RELEASE_IDENTITY`** (Settings › Secrets and variables ›
  Actions).
- Commit the public key it prints as **`RELEASE_SIGNING_KEY.txt`** (one
  line, 128 hex digits), so users and the workflow can check signatures.

Without the secret, releases are still hashed and attested; the
workflow just skips `SHA256SUMS.rnsig` and says so.
