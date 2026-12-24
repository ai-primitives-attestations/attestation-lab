# E0 local findings

Status: **local validation only; end-to-end release not validated**.
Date: 2026-12-24. Runtime: Python 3.10.12.

Three local repetitions each passed 27/27 checks. Each repetition built from
two separate fixture copies; all six builds had the same ZIP SHA-256:
`3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`.
The repetitions ran concurrently, so their timings are not suitable for
performance comparisons. Individual machine-readable reports are generated
locally under `out/` by the test command.

Both simulated server and client processes rejected the tested altered
archive, absent inventory, mismatched contents, traversal, absolute path,
duplicate path, symlink, excessive size and conflicting-path cases. They
accepted a replacement archive with a matching replacement inventory, as
expected for this deliberately unsigned control. This is a demonstrated
authenticity gap, not a successful security control.

The GitHub workflow passes static actionlint checks. It has not been run on
GitHub; release publication, independent release download, tag protection,
immutability, real CI permissions and failure recovery remain unverified.
There is no signing, provenance, trust policy, live server or independent
production client in E0. No SLSA level is claimed.
