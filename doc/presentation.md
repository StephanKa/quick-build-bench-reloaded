# Quick Bench Reloaded: how a run works

A short tour of the two C++ measurement modes, the run lifecycle, and the
metrics shown in the UI.

## 1. Two kinds of comparison

Quick Bench measures runtime performance of Google Benchmark functions.
Build Bench measures the cost and size of compiling the same C++ source with
multiple compiler images.

```mermaid
flowchart LR
    User["Source + options"]
    Quick["Quick Bench"]
    Build["Build Bench"]
    Runtime["Compile and run benchmark"]
    Compile["Preprocess, compile, link"]
    RuntimeMetrics["Per-function timings"]
    BuildMetrics["Time, memory, binary sizes"]

    User --> Quick --> Runtime --> RuntimeMetrics
    User --> Build --> Compile --> BuildMetrics
```

## 2. From submission to result

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser
    participant API as Flask API
    participant Store as SQLite
    participant Queue as Job worker
    participant Runner as Docker runner
    participant Compiler as Isolated compiler container

    User->>UI: Submit C++ and compiler options
    UI->>API: POST /api/quick or /api/build
    API->>API: Validate request and apply rate limits
    API->>Store: Check for cached result
    API->>Queue: Queue cache hit or new run
    API-->>UI: Return job ID
    opt New run
        Queue->>Runner: Execute benchmark or compile
        Runner->>Compiler: Run with resource and network limits
        Compiler-->>Runner: Measurements and compiler output
        Runner-->>Queue: Result
        Queue->>Store: Save result and job status
    end
    UI->>API: Poll job status
    API->>Store: Read status and result
    API-->>UI: Return completed result
    UI->>User: Render charts, metrics, and details
```

## 3. What the numbers mean

- **Quick Bench:** each benchmark's median CPU time in ns, its sample range,
  and comparisons normalized to the fastest user benchmark. The internal
  harness no-op is excluded from the chart.
- **Build Bench:** median compile time and range, preprocessing and link time,
  object and executable sizes, and peak compiler memory (RSS). ELF breakdowns
  show sections and their symbols; optional compiler traces show compile
  phases.
- **Repeatability:** each selected sample count contributes to the medians and
  ranges. Compiler, options, host context, and run metadata are available in
  the result details.

## 4. UI snapshots

These screenshots are rendered by the browser smoke tests using their mocked
API responses. They demonstrate the UI and metric presentation, not measured
performance. The Docker integration tests separately run real compiler
containers and verify that Quick Bench returns timing data and Build Bench
returns compile time, object size, and peak memory.

### Quick Bench

Three simulated samples show two benchmark medians and their ranges.

![Quick Bench results with benchmark timings and sample ranges](images/presentation-quick-bench.png)

### Build Bench

Three simulated samples compare GCC and Clang compile times, memory, link time,
and output sizes, with an ELF section breakdown.

![Build Bench results with compiler metrics and binary sections](images/presentation-build-bench.png)

### Assembly and source highlighting

The Assembly tab compares two benchmark functions. Red and green rows mark
changed instructions; hovering an instruction highlights its corresponding
C++ source line. This screenshot is captured after the browser test verifies
the source highlight and the changed instructions.

![Assembly comparison with a highlighted C++ source line](images/presentation-assembly.png)

### Performance statistics on assembly

With Linux perf profiling enabled, the Assembly tab shows sampled percentages
beside binary instructions. Here the mocked samples attribute 75% to the add
instruction and 90% to the multiply instruction in their respective profiles.
These percentages are illustrative sampled shares, not wall-clock timings,
and must not be interpreted as a speed comparison. Real perf collection is
best-effort; unavailable samples are shown as a dash.

![Assembly with simulated perf sample percentages and source highlighting](images/presentation-perf-statistics.png)

## Regenerating all screenshots

Install the prerequisites once from the repository root:

```sh
uv sync --dev
npm install --no-save --no-package-lock playwright
npx playwright install chromium
```

Then run:

```sh
node scripts/generate_screenshots.js
```

The script starts its own loopback-only Flask server on an automatically
assigned port, uses a temporary database, runs the mocked browser tests, saves
all four PNGs to `doc/images`, and stops the server. No Docker daemon, compiler
images, or existing application server is required. Failures produce a
nonzero exit code.

Pass an optional output directory (relative to the repository root or absolute):

```sh
node scripts/generate_screenshots.js doc/images
```

For an already-running server, the browser tests also accept `QB_BASE_URL` and
`QB_PRESENTATION_SCREENSHOTS`; see [Testing](testing.md#presentation-screenshots).

See [Architecture](architecture.md) for component and persistence details.
