# condor_landscape_verify

Checks a Condor 3 landscape's tile files against the landscape's hash tables, the same way
Condor checks them during a flight. A tile that fails here is a tile that makes Condor push
the stick full forward when you fly over it (corrupt, modified or partially downloaded
landscape files).

## What it checks

For a landscape folder `Landscapes/<name>/`:

| Table | Files | Check |
|---|---|---|
| `<name>.tha` | `HeightMaps/22.5m/hXXXYYY.tr3f`, else `HeightMaps/hXXXYYY.tr3` | keyed byte-sum hash, within ±1 |
| `<name>.fha` | `ForestMaps/XXXYYY.for` | same keyed hash, within ±1 |
| `<name>.oha` | `Autogen/oXXXYYY.c3d` | MD5, exact |

A tile is reported as `missing`, `unreadable: ...` or `hash mismatch` / `md5 mismatch`.

## Usage

Download `condor_landscape_verify.exe` from the
[Releases](https://github.com/Eldalie/condor_landscape_verify/releases) page (check it against
`SHA256SUMS`), then from a command prompt:

```
condor_landscape_verify.exe "C:\Condor3\Landscapes\AA3"
condor_landscape_verify.exe "C:\Condor3\Landscapes\AA3" --only tha
condor_landscape_verify.exe "C:\Condor3\Landscapes\AA3" --around 127 26 --radius 3
```

- `--only tha|fha|oha`: check one table (repeatable). Default: all three.
- `--around X Y`: only the tiles within `--radius` (default 3) tiles of tile X, Y.

Or with Python 3.12+ (stdlib only, Windows or Linux):
`python condor_landscape_verify.py <landscape folder>`.

It prints each failing tile and a summary `N tiles checked, M failing`. `0 failing` means every
listed tile matches. A full log (every failure, which heightmap file was used, timings per
table) is written to `condor_landscape_verify.log` in the current directory.

The tile hash key depends on the landscape's number of tile rows, read from `<name>.trn`
(terrain height in points / 64), so the `.trn` file must be present.

## Build

- Locally on Linux: `./build.sh` (Docker + wine + PyInstaller) → `dist/condor_landscape_verify.exe`.
- Release: push a tag `vX.Y.Z`; the GitHub Actions workflow builds the exe on Windows and
  attaches it with `SHA256SUMS` to the release.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).
