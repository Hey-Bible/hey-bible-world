# Sources

Every outside source Hey Bible World uses is listed in [`registry.yaml`](registry.yaml). A claim in `data/` can cite a source only if it is in the registry with `status: imported`.

## Adding a source

1. **Read the license on the source itself**, not on a third-party page. Record what you read and where in `license_verified` (a file and commit, or a page and date).
2. **Check that the license is compatible.** Our data is CC BY-SA 4.0, so imported sources must be CC0, CC BY, CC BY-SA or public domain. NonCommercial (NC) and NoDerivatives (ND) licenses are not compatible. Record an incompatible source with `status: rejected` and a `rejected_reason`, so nobody checks it again.
3. **Pin every file** by URL (at a fixed commit where possible), SHA-256 and size. `shasum -a 256 <file>` gives the hash.
4. **Write the attribution** the source asks for. Some sources require exact wording (Tyndale does).
5. Run `bun run sources:attribution` and commit the updated [`ATTRIBUTION.md`](../ATTRIBUTION.md).

## Downloading

```sh
bun run sources:fetch                    # every imported source (about 220 MB)
bun run sources:fetch stepbible-tagnt    # just one
```

Files land in `sources/cache/<source-id>/`, which git ignores. A file already there with the right hash is not downloaded again. Transient failures (network errors, HTTP 429 and 5xx) are retried with backoff.

If a download no longer matches its pinned hash, the fetch stops with an error: the source changed. Look at what changed before updating the pin, because a changed source can change what our citations say.
