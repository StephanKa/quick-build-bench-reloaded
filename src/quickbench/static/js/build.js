(() => {
  const code = CodeMirror.fromTextArea(document.getElementById("code"), {
    mode: "quickbench-cpp",
    theme: document.documentElement.dataset.theme === "dark" ? "material-darker" : "default",
    lineNumbers: true,
    indentUnit: 2,
    tabSize: 2,
  });
  const getCode = () => code.getValue();
  const standard = document.getElementById("standard");
  const checks = document.getElementById("compiler-checks");
  const runButton = document.getElementById("run-build");
  const standardsByCompiler = new Map();
  const traceObjectUrls = [];
  const clearTraceDownloads = () => {
    for (const url of traceObjectUrls.splice(0)) URL.revokeObjectURL(url);
    document.getElementById("build-traces").replaceChildren();
    document.getElementById("build-traces").classList.add("hidden");
  };
  const renderCompileTimings = (compilers) => {
    const section = document.getElementById("compile-timing");
    const view = document.getElementById("compile-timing-view");
    view.replaceChildren();
    const phases = compilers.flatMap((item) => (item.timing_phases || []).map((phase) => ({ compiler: item.compiler, ...phase })));
    if (!phases.length) {
      section.classList.add("hidden");
      return;
    }

    const table = document.createElement("table");
    table.className = "binary-table compile-timing-table";
    const header = document.createElement("tr");
    for (const title of ["Compiler", "Phase", "Wall time", "Details"]) {
      const cell = document.createElement("th");
      cell.textContent = title;
      header.append(cell);
    }
    const head = document.createElement("thead");
    head.append(header);
    const body = document.createElement("tbody");
    for (const phase of phases) {
      const row = document.createElement("tr");
      const details = phase.wall_percent !== undefined
        ? `${phase.wall_percent}% of compiler time`
        : (phase.count === null || phase.count === undefined ? "" : `${phase.count} events`);
      for (const value of [
        phase.compiler,
        phase.phase,
        `${(phase.wall_seconds * 1000).toFixed(2)} ms`,
        details,
      ]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      body.append(row);
    }
    table.append(head, body);
    view.append(table);
    section.classList.remove("hidden");
  };
  const formatMilliseconds = (seconds) => `${(seconds * 1000).toFixed(1)} ms`;
  const formatBytes = (bytes) => `${Number(bytes).toLocaleString()} B`;
  const renderBuildStatistics = (compilers) => {
    const metrics = document.getElementById("build-metrics");
    const output = document.getElementById("build-output");
    metrics.replaceChildren();
    output.replaceChildren();

    for (const item of compilers) {
      const card = document.createElement("article");
      card.className = "build-statistics-card";
      const heading = document.createElement("h3");
      heading.textContent = item.compiler;
      const compileSamples = item.compile_samples_seconds || [];
      const values = [
        ["Compile median", formatMilliseconds(item.seconds)],
        ["Compile samples", `${compileSamples.length} ${compileSamples.length === 1 ? "sample" : "samples"}`],
        ["Compile range", `${formatMilliseconds(item.compile_min_seconds)}–${formatMilliseconds(item.compile_max_seconds)}`],
        ["Compile std. dev.", formatMilliseconds(item.compile_stdev_seconds)],
        ["Preprocessing", formatMilliseconds(item.preprocess_seconds)],
        ["Linking", formatMilliseconds(item.link_seconds)],
        ["Peak memory", `${Number(item.peak_memory_kb).toLocaleString()} KiB`],
        ["Object file", formatBytes(item.object_size_bytes)],
        ["Executable", formatBytes(item.executable_size_bytes)],
      ];
      const grid = document.createElement("dl");
      grid.className = "build-statistics-grid";
      for (const [label, value] of values) {
        const entry = document.createElement("div");
        entry.className = "build-statistic";
        const term = document.createElement("dt");
        term.textContent = label;
        const description = document.createElement("dd");
        description.textContent = value;
        entry.append(term, description);
        grid.append(entry);
      }
      card.append(heading, grid);
      metrics.append(card);

      const details = document.createElement("details");
      details.className = "build-compiler-details";
      details.open = true;
      const summary = document.createElement("summary");
      summary.textContent = `${item.compiler} samples and compiler output`;
      const pre = document.createElement("pre");
      pre.className = "output";
      const compileSampleValues = compileSamples.map(formatMilliseconds).join(", ");
      const linkSamples = (item.link_samples_seconds || []).map(formatMilliseconds).join(", ");
      const memorySamples = (item.peak_memory_samples_kb || [])
        .map((value) => `${Number(value).toLocaleString()} KiB`)
        .join(", ");
      pre.textContent = [
        `Compile samples: ${compileSampleValues || "Not available"}`,
        `Link samples: ${linkSamples || "Not available"}`,
        `Peak memory samples: ${memorySamples || "Not available"}`,
        "",
        item.stdout || "Compiled successfully.",
      ].join("\n");
      details.append(summary, pre);
      output.append(details);
    }
  };
  const renderTraceDownloads = (compilers) => {
    clearTraceDownloads();
    const downloads = document.getElementById("build-traces");
    for (const item of compilers) {
      if (!item.time_trace) continue;
      const url = URL.createObjectURL(new Blob([JSON.stringify(item.time_trace, null, 2)], { type: "application/json" }));
      traceObjectUrls.push(url);
      const link = document.createElement("a");
      link.className = "secondary";
      link.href = url;
      link.download = `quickbench-${item.compiler}-ftime-trace.json`;
      link.textContent = `${item.compiler} trace JSON`;
      downloads.append(link);
    }
    if (downloads.children.length) downloads.classList.remove("hidden");
  };
  ["c++14", "c++17", "c++20", "c++23"].forEach((value) => standard.add(new Option(value, value)));
  standard.value = "c++20";
  const flags = () => document.getElementById("flags").value.trim().split(/\s+/).filter(Boolean);
  const size = () => {
    document.getElementById("source-size").textContent = `${new TextEncoder().encode(getCode()).length} bytes`;
    localStorage.setItem("qb-build-code", getCode());
  };
  if (localStorage.getItem("qb-build-code")) code.setValue(localStorage.getItem("qb-build-code"));
  code.on("change", size);
  window.addEventListener("qb-theme-change", () => {
    code.setOption("theme", document.documentElement.dataset.theme === "dark" ? "material-darker" : "default");
  });
  size();
  const updateStandards = () => {
    const selected = [...checks.querySelectorAll("input:checked")].map((input) => standardsByCompiler.get(input.value) || []);
    const supported = selected.length ? selected.reduce((common, values) => common.filter((value) => values.includes(value)), selected[0]) : [];
    for (const option of standard.options) option.disabled = !supported.includes(option.value);
    if (standard.selectedOptions[0]?.disabled) standard.value = supported.includes("c++20") ? "c++20" : supported[0];
  };
  checks.addEventListener("change", updateStandards);
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", async () => {
    const history = tab.dataset.tab === "build-history";
    document.querySelectorAll(".tab").forEach((item) => item.classList.toggle("active", item === tab));
    document.getElementById("build-result-view").classList.toggle("hidden", history);
    document.getElementById("build-history-view").classList.toggle("hidden", !history);
    if (history) await showHistory();
  }));

  const showHistory = async () => {
    const view = document.getElementById("build-history-view");
    try {
      const { runs } = await qb.api("/api/runs?kind=build");
      view.replaceChildren();
      if (!runs.length) view.textContent = "No saved build comparisons yet.";
      for (const item of runs) {
        const row = document.createElement("div");
        row.className = "history-item";
        const label = document.createElement("span");
        label.textContent = `${item.options.compilers.join(", ")} · ${item.options.samples || 1} samples · ${new Date(item.created_at).toLocaleString()}`;
        const button = document.createElement("button");
        button.className = "secondary";
        button.textContent = "Compare with latest";
        button.disabled = !window.qbLastBuildResult;
        button.addEventListener("click", async () => {
          const previous = await qb.api(`/api/runs/${encodeURIComponent(item.id)}`);
          const current = window.qbLastBuildResult;
          if (!current) return;
          const latestByCompiler = new Map(current.compilers.map((entry) => [entry.compiler, entry]));
          const values = previous.result.compilers
            .filter((entry) => latestByCompiler.has(entry.compiler))
            .map((entry) => ({ name: entry.compiler, previous: entry.seconds, current: latestByCompiler.get(entry.compiler).seconds }));
          if (values.length) {
            qb.renderComparison(document.getElementById("build-chart"), values);
            const metrics = document.getElementById("build-metrics");
            const note = document.createElement("p");
            note.className = "muted build-comparison-note";
            note.textContent = `Previous median vs latest median · ${previous.options.samples || 1} vs ${current.sample_count} samples`;
            metrics.replaceChildren(note);
            document.querySelector('[data-tab="build-result"]').click();
          } else {
            qb.notice("No compilers match between these comparisons.", true);
          }
        });
        row.append(label, button);
        view.append(row);
      }
    } catch (error) {
      qb.notice(error.message, true);
    }
  };

  qb.api("/api/env").then((env) => {
    qb.setStatus(env.docker_available ? "Docker connected" : "Docker unavailable", env.docker_available ? "ready" : "offline");
    checks.replaceChildren();
    for (const compiler of env.compilers.filter((item) => item.available)) {
      for (const value of compiler.standards || []) {
        if (!standard.querySelector(`option[value="${value}"]`)) standard.add(new Option(value, value));
      }
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.type = "checkbox";
      input.value = compiler.name;
      input.checked = true;
      standardsByCompiler.set(compiler.name, compiler.standards || []);
      label.append(input, document.createTextNode(compiler.name));
      checks.append(label);
    }
    updateStandards();
    if (!checks.children.length) checks.textContent = "No compiler images are installed.";
  }).catch((error) => qb.notice(error.message, true));

  runButton.addEventListener("click", async () => {
    const compilers = [...checks.querySelectorAll("input:checked")].map((input) => input.value);
    if (!compilers.length) return qb.notice("Select at least one compiler.", true);
    runButton.disabled = true;
    runButton.textContent = "Compiling…";
    document.getElementById("build-progress").classList.remove("hidden");
    document.getElementById("compile-timing").classList.add("hidden");
    clearTraceDownloads();
    try {
      const submission = await qb.api("/api/build", {
        method: "POST",
        body: JSON.stringify({
          code: getCode(),
          compilers,
          options: {
            standard: standard.value,
            optimization: document.getElementById("optimization").value,
            library: "gnu",
            flags: flags(),
            samples: Number(document.getElementById("samples").value),
            compile_trace: document.getElementById("compile-trace").checked,
          },
        }),
      });
      const result = await qb.pollJob(submission.job_id);
      window.qbLastBuildResult = result;
      renderCompileTimings(result.compilers);
      renderTraceDownloads(result.compilers);
      document.getElementById("build-binary-breakdown").classList.remove("hidden");
      qb.renderBinaryBreakdown(document.getElementById("build-binary-view"), result.compilers);
      const values = result.compilers.map((item) => ({ compiler: item.compiler, seconds: item.seconds }));
      qb.renderBars(document.getElementById("build-chart"), values, "compiler", "seconds", (value) => `${(value * 1000).toFixed(1)} ms`);
      renderBuildStatistics(result.compilers);
      document.getElementById("build-actions").classList.remove("hidden");
      document.getElementById("build-share").href = `/share/${encodeURIComponent(result.share_token)}`;
      document.getElementById("build-export").href = `/api/shared/${encodeURIComponent(result.share_token)}/export`;
      qb.notice("Build comparison finished.");
    } catch (error) {
      qb.notice(error.message, true);
      document.getElementById("build-output").textContent = error.message;
    } finally {
      document.getElementById("build-progress").classList.add("hidden");
      runButton.disabled = false;
      runButton.textContent = "Compare build times";
    }
  });
})();
