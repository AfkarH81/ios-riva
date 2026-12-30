# XNU for riva / sweet

The kernel is built by `.github/workflows/xnu.yml` on a `macos-15-intel`
GitHub Actions runner, using
[blacktop/darwin-xnu-build](https://github.com/blacktop/darwin-xnu-build) (MIT)
pinned at `663906528d1cd5ea8fde7de6f16de73db9511549`.

- `MACOS_VERSION=13.5` selects XNU `xnu-8796.141.3` (the iOS 16 / macOS 13.5
  generation).
- `xnu/patches/*.patch` are applied in numeric order to the XNU tree with
  `git apply`. A skipped Santoni/riva bring-up patch fails the run in the
  "Fail if any Santoni bring-up patch was skipped" step.
- A successful run whose head commit message contains `[publish-kernel]`
  publishes `kernel.development.santoni` to the `riva-kernel` branch of the
  repository running the workflow (`AfkarH81/ios-riva`).
- For a riva boot image, pass the kernel to `shim/build.sh` and wrap the result
  with `tools/mkgzimage.py`; the normal riva command line is selected by
  `DEVICE=riva ADT_DEVICE=iphone8plus`.
- Host-side validation: `python3 tools/check_patch.py xnu/patches/*.patch` and
  `SWEET_SKIP_GRAPHICS_TESTS=1 bash tests/run_tests.sh` (the two gofile-upload
  tests require `jq`). The macOS workflow runs the full suite.

Current project status: [../status.md](../status.md).
