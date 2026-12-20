# Releasing AURIXON (plugin + preset converter)

## Version bump on every change

The plugin version lives in `mpc-plugin/AURIXON/plugin.json`. **Every change bumps it**; CI runs
`tools/check_version.py` and fails when the version is not greater than the base commit's version.

```powershell
python tools/bump_version.py            # patch: 1.0.0 -> 1.0.1
python tools/bump_version.py --minor    # 1.0.1 -> 1.1.0
python tools/bump_version.py --major    # 1.1.0 -> 2.0.0
```

The version is read dynamically by `package.py` (plugin ZIP name) and by the converter packaging
job (converter archive names). `RELEASE_NOTES.md` records the current version and package hash.

Release tags must be `mpc-v<plugin version>`, e.g. `mpc-v1.0.1`; CI rejects a tag that does not match
`plugin.json`.

```powershell
git add -A
git commit -m "feat: ..."
git tag mpc-v1.0.1
git push origin main --follow-tags
```

## GitHub Actions CI/CD (`.github/workflows/mpc-plugin.yml`)

| Job | Runner | Result |
| --- | --- | --- |
| `build` | `ubuntu-latest` | Reads/validates version, builds native + ARMv7 + ARM64, runs `host_sim test`, packages `aurixon-<version>-mpc.zip` (factory presets only) |
| `converter` (matrix) | `windows-latest`, `macos-latest`, `ubuntu-latest` | Builds a **standalone PyInstaller binary**, smoke-tests it, packages `AURIXON-Preset-Converter-<version>-windows.zip`, `…-macos.tar.gz`, `…-linux.tar.gz`, each with `.sha256` |
| `release` | `ubuntu-latest` | On `mpc-v*` tags or a published Release: downloads the plugin + all three converter packages and creates/updates the GitHub Release with **all** assets |

Triggers: push to `main`, `mpc-v*` tags, pull requests to `main`, published releases, and manual
`workflow_dispatch`. Pull requests and pushes to `main` run the build + converter jobs and fail on a
missing version bump; only tag/release events publish.

### Release assets

- `aurixon-<version>-mpc.zip` — MPC plugin (15 factory presets, no migrated/converted presets)
- `AURIXON-Preset-Converter-<version>-windows.zip`
- `AURIXON-Preset-Converter-<version>-macos.tar.gz`
- `AURIXON-Preset-Converter-<version>-linux.tar.gz`
- the matching `.sha256` files

The converter archives contain the standalone binary (`AURIXON-Preset-Converter` / `.exe`) with the CLI + Tkinter GUI, vendored engine, runtime and plugin metadata bundled; plus README, QUICKSTART and licence. Users do not need Python. The converter job runs
`tools/serum_converter/update_plugin_meta.py` before packaging so standalone XPL generation
(no SDK/native build needed on Windows/macOS) uses the current plugin version/fingerprint. Converted presets are never
committed: users run the converter locally, which auto-packages `.aurixon` + `.aurixontable` +
MPC `.xpl` files into a ready-to-copy ZIP.

## Manual verification before tagging

```powershell
python tools/check_version.py --base HEAD~1        # after bumping
python tools/check_version.py --tag mpc-v1.0.1
python -m pip install -r tools/serum_converter/requirements.txt
cd tools\serum_converter
python -m py_compile converter.py gui.py
python converter.py "<samples folder>" --out "<out folder>" --xpl-start 16
```

For the plugin build, run `./mpc-plugin/AURIXON/build_mpc.sh`, `host_sim test`, and
`package.py` (CI does this automatically on Ubuntu).

## Local converter packaging check

```bash
cd tools/serum_converter
python -m pip install -r requirements.txt
python converter.py --help
# optional: build a per-platform archive the same way CI does
```
