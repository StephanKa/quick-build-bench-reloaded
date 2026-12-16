# Changelog

Notable changes to Quick Bench Reloaded are documented here.

## Unreleased

### Added

- Repository-specific AI assistant roles, workflows, scoped instructions, and
  validation for Python, browser JavaScript, and HTML/CSS contributions.
- Build Bench ELF section and symbol breakdowns for object files and
  executables, with compiler comparisons and shared-run support.
- Quick Bench runtime benchmarks and Build Bench compile-time comparisons.
- Repeated measurements, run history, result comparison, JSON export, and
  unlisted share links.
- Compiler image management for GCC and Clang, with Docker-based execution.
- Compiler assembly inspection and optional Linux `perf` annotations.
- Build metrics including preprocessing time, object size, peak compiler
  memory, link time, and executable size.
- Optional Build Bench compiler phase timings from GCC `-ftime-report` and
  Clang `-ftime-trace`, including downloadable Perfetto-compatible Clang JSON.
- Quick Bench reproducibility metadata, sample distributions, and benchmark
  filtering and sorting.
- Light and dark themes, C++ syntax highlighting, and progress indicators.
- CI builds and caches the application and compiler images.
- CI reports its highest achieved quality tier from Bronze through Platinum.
- CI tests Python 3.12–3.15, runs JavaScript and browser smoke tests, and
  exercises real Docker integrations with GCC 14 and Clang 19.
- Python 3.15 is the default for uv, the application image, and non-matrix CI
  jobs; Python 3.12 remains supported and tested.
- CI publishes XML and HTML coverage reports.
- Contributor guidance, Docker/Python/JavaScript specialist agents, and an
  optional local commit-message hook.
- Release instructions and an automated changelog-to-history check.
