# Architecture

[Documentation index](README.md)

## Components

```mermaid
flowchart TD
    Browser["Browser: templates, JavaScript, CodeMirror"]
    Routes["Flask routes: Quick, Build, Admin"]
    Jobs["Job manager / thread pool"]
    DB[("SQLite: runs, jobs, rate limits")]
    Images["Compiler catalogue / image service"]
    Runner["Docker runner"]
    Docker["Docker daemon"]
    Containers["Temporary compiler containers"]

    Browser <-->|HTTP and polling| Routes
    Routes --> Jobs
    Routes <--> DB
    Jobs <--> DB
    Jobs --> Runner
    Routes --> Images
    Runner --> Images
    Images --> Docker
    Runner --> Docker
    Docker --> Containers
```

- Flask serves server-rendered pages, local JavaScript/CSS, and JSON APIs.
- Quick Bench executes Google Benchmark snippets; Build Bench compares
  compilation metrics across selected compilers and analyzes ELF sections and
  symbols in object files and linked executables.
- The image service discovers labelled images described by `compilers.toml`.
  The Docker runner creates temporary containers to compile and run code.
- A thread pool executes submitted jobs. SQLite in WAL mode stores job status,
  rate-limit entries, cached runs, source, and results.
- The UI polls job status and displays results, history, sharing, and export.

## Benchmark flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser
    participant API as Flask API
    participant DB as SQLite
    participant Job as Job manager
    participant Run as Docker runner
    participant C as Compiler container
    User->>UI: Submit source and options
    UI->>API: POST Quick or Build request
    API->>API: Validate, rate-limit, check images
    API->>DB: Look up cached run
    API->>Job: Queue cached result or benchmark
    Job->>DB: Save status
    API-->>UI: Job ID
    opt Cache miss
        Job->>Run: Execute benchmark
        Run->>C: Compile and run with limits
        C-->>Run: Measurements and output
        Run-->>Job: Result
        Job->>DB: Save run
    end
    Job->>DB: Save final job status
    UI->>API: Poll job ID
    API->>DB: Read status
    API-->>UI: Status and result
```

- Run IDs are derived from source and options; matching runs may be reused.
- Job status is stored in SQLite so web workers can poll it. Queued or running
  jobs older than an hour are marked failed during recovery; queued work is
  not automatically resumed.
- History responses omit source, logs, assembly, and share tokens. An unlisted
  share URL gives access to the full result and JSON export.
- Profiling is best-effort; normal results and compiler assembly remain
  available if `perf` sampling fails.
- Build Bench stores ELF section sizes, categories, flags, and a capped list of
  largest section symbols with cached run results. The browser can compare the
  object file or executable across compilers, and shared Build Bench runs expose
  the same breakdown. Non-ELF formats are not analyzed.
- Build Bench can optionally collect GCC phase timings or Clang phase timings
  and its Perfetto-compatible `-ftime-trace` JSON. Traces are captured only for
  a separate compile so instrumentation does not affect measured samples, and
  trace JSON is omitted from lightweight history responses.
