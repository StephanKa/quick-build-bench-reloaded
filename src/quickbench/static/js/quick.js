(() => {
  const code = CodeMirror.fromTextArea(document.getElementById("code"), {
    mode: "quickbench-cpp",
    theme: document.documentElement.dataset.theme === "dark" ? "material-darker" : "default",
    lineNumbers: true,
    indentUnit: 2,
    tabSize: 2,
  });
  const getCode = () => code.getValue();
  let assemblySource = null;
  let sourceMatchesAssembly = false;
  let assemblyRowsBySourceLine = new Map();
  let highlightedAssemblyRows = [];
  let hoveredSourceLine = null;
  let highlightedSourceLine = null;
  const clearAssemblyHighlights = () => {
    highlightedAssemblyRows.forEach((row) => row.classList.remove("assembly-related-highlight"));
    highlightedAssemblyRows = [];
    hoveredSourceLine = null;
  };
  const clearSourceHighlight = () => {
    if (highlightedSourceLine !== null) {
      code.removeLineClass(highlightedSourceLine, "background", "assembly-source-highlight");
      highlightedSourceLine = null;
    }
  };
  const editorWrapper = code.getWrapperElement();
  editorWrapper.addEventListener("mousemove", (event) => {
    if (!sourceMatchesAssembly || !event.target.closest(".CodeMirror-code")) {
      clearAssemblyHighlights();
      clearSourceHighlight();
      return;
    }
    const position = code.coordsChar({ left: event.clientX, top: event.clientY }, "window");
    if (position.outside) {
      clearAssemblyHighlights();
      clearSourceHighlight();
      return;
    }
    if (hoveredSourceLine === position.line) return;
    clearAssemblyHighlights();
    clearSourceHighlight();
    hoveredSourceLine = position.line;
    highlightedAssemblyRows = assemblyRowsBySourceLine.get(position.line) || [];
    highlightedAssemblyRows.forEach((row) => row.classList.add("assembly-related-highlight"));
    if (highlightedAssemblyRows.length) {
      highlightedSourceLine = code.addLineClass(position.line, "background", "assembly-source-highlight");
    }
  });
  editorWrapper.addEventListener("mouseleave", () => {
    clearAssemblyHighlights();
    clearSourceHighlight();
  });
  const compilerSelect = document.getElementById("compiler");
  const standardSelect = document.getElementById("standard");
  const runButton = document.getElementById("run-quick");
  let chartBenchmarks = [];
  const standardsByCompiler = new Map();
  const librariesByCompiler = new Map();
  const stateKey = "qb-quick-state";
  const options = () => ({
    standard: standardSelect.value,
    optimization: document.getElementById("optimization").value,
    library: document.getElementById("library").value,
    flags: document.getElementById("flags").value.trim().split(/\s+/).filter(Boolean),
    samples: Number(document.getElementById("samples").value),
    assembly: document.getElementById("include-assembly").checked,
    profile: document.getElementById("include-profile").checked,
  });
  const size = () => {
    document.getElementById("source-size").textContent = `${new TextEncoder().encode(getCode()).length} bytes`;
    localStorage.setItem(stateKey, JSON.stringify({ code: getCode(), compiler: compilerSelect.value, options: options() }));
  };
  const updateStandards = () => {
    const supported = standardsByCompiler.get(compilerSelect.value) || [];
    for (const option of standardSelect.options) option.disabled = !supported.includes(option.value);
    if (standardSelect.selectedOptions[0]?.disabled) standardSelect.value = supported.includes("c++20") ? "c++20" : supported[0];
  };
  const updateLibrary = () => {
    const library = document.getElementById("library");
    const supportsLibcxx = (librariesByCompiler.get(compilerSelect.value) || []).includes("llvm");
    library.querySelector('option[value="llvm"]').disabled = !supportsLibcxx;
    if (!supportsLibcxx) library.value = "gnu";
  };
  const standardOptions = ["c++14", "c++17", "c++20", "c++23"];
  standardOptions.forEach((value) => standardSelect.add(new Option(value, value)));
  standardSelect.value = "c++20";
  const saved = JSON.parse(localStorage.getItem(stateKey) || "null");
  if (saved?.code) code.setValue(saved.code);
  if (saved?.options?.standard) standardSelect.value = saved.options.standard;
  if (saved?.options?.optimization) document.getElementById("optimization").value = saved.options.optimization;
  if (saved?.options?.flags) document.getElementById("flags").value = saved.options.flags.join(" ");
  if (saved?.options?.samples) document.getElementById("samples").value = String(saved.options.samples);
  if (saved?.options?.assembly) document.getElementById("include-assembly").checked = saved.options.assembly;
  if (saved?.options?.profile) document.getElementById("include-profile").checked = saved.options.profile;

  code.on("change", () => {
    size();
    sourceMatchesAssembly = assemblySource !== null && getCode() === assemblySource;
    clearSourceHighlight();
    clearAssemblyHighlights();
  });
  window.addEventListener("qb-theme-change", () => {
    code.setOption("theme", document.documentElement.dataset.theme === "dark" ? "material-darker" : "default");
  });
  [standardSelect, document.getElementById("optimization"), document.getElementById("library"), document.getElementById("flags"), document.getElementById("samples"), document.getElementById("include-assembly"), document.getElementById("include-profile")]
    .forEach((el) => el.addEventListener("change", size));
  compilerSelect.addEventListener("change", () => {
    updateLibrary();
    updateStandards();
    size();
  });

  const loadEnvironment = async () => {
    try {
      const env = await qb.api("/api/env");
      if (env.docker_available) qb.setStatus("Docker connected", "ready");
      else qb.setStatus("Docker unavailable", "offline");
      for (const compiler of env.compilers) {
        if (!compiler.available) continue;
        compilerSelect.add(new Option(`${compiler.name}`, compiler.name));
        standardsByCompiler.set(compiler.name, compiler.standards || []);
        librariesByCompiler.set(compiler.name, compiler.libraries || ["gnu"]);
        for (const standard of compiler.standards || []) {
          if (!standardSelect.querySelector(`option[value="${standard}"]`)) standardSelect.add(new Option(standard, standard));
        }
        updateStandards();
      }
      if (saved?.compiler && [...compilerSelect.options].some((option) => option.value === saved.compiler)) {
        compilerSelect.value = saved.compiler;
      }
      if (saved?.options?.library) {
        document.getElementById("library").value = saved.options.library;
      }
      updateLibrary();
      updateStandards();
      size();
      if (!compilerSelect.options.length) {
        compilerSelect.add(new Option("No compiler images installed", ""));
        qb.notice(env.docker_error || "Build a compiler image from the Admin page or CLI.", true);
      }
    } catch (error) {
      qb.setStatus("Environment check failed", "offline");
      qb.notice(error.message, true);
    }
  };

  const activateTab = async (name) => {
    document.querySelectorAll(".tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === name));
    document.getElementById("empty-state").classList.toggle("hidden", name !== "chart" || Boolean(window.qbLastResult));
    document.getElementById("chart-view").classList.toggle("hidden", name !== "chart" || !window.qbLastResult);
    document.getElementById("history-view").classList.toggle("hidden", name !== "history");
    document.getElementById("output-view").classList.toggle("hidden", name !== "output");
    document.getElementById("assembly-view").classList.toggle("hidden", name !== "assembly");
    if (name === "history") await showHistory();
  };
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => activateTab(tab.dataset.tab)));

  const chartResults = (result) => {
    const benchmarks = result.benchmarks.filter((entry) => entry.name !== "QuickBenchNoop");
    if (!benchmarks.length) throw new Error("No user benchmarks were measured.");
    for (const entry of benchmarks) {
      if (!Number.isFinite(entry.cpu_time) || entry.cpu_time <= 0) {
        throw new Error(`Cannot chart ${entry.name}: CPU timing must be positive and finite.`);
      }
    }
    const reference = benchmarks.reduce((fastest, entry) => entry.cpu_time < fastest.cpu_time ? entry : fastest);
    return {
      reference,
      benchmarks: benchmarks.map((entry) => ({ ...entry, relative_to_fastest: entry.cpu_time / reference.cpu_time })),
    };
  };

  const renderBenchmarkView = () => {
    const filter = document.getElementById("benchmark-filter").value.trim().toLowerCase();
    const sort = document.getElementById("benchmark-sort").value || "median-asc";
    const benchmarks = chartBenchmarks
      .filter((entry) => entry.name.toLowerCase().includes(filter))
      .sort((left, right) => {
        if (sort === "name") return left.name.localeCompare(right.name);
        if (sort === "median-desc") return right.cpu_time - left.cpu_time;
        if (sort === "variability") return (Number(right.cpu_time_stdev || 0) / right.cpu_time) - (Number(left.cpu_time_stdev || 0) / left.cpu_time);
        return left.cpu_time - right.cpu_time;
      });
    qb.renderVerticalBars(
      document.getElementById("chart"),
      benchmarks,
      "name",
      "relative_to_fastest",
      (value) => `${value.toFixed(2)}× fastest`,
    );
    qb.renderSpread(document.getElementById("sample-spread"), benchmarks);
  };

  document.getElementById("benchmark-filter").addEventListener("input", renderBenchmarkView);
  document.getElementById("benchmark-sort").addEventListener("change", renderBenchmarkView);

  const benchmarkNames = (benchmarks) => [...new Set(benchmarks
    .filter((entry) => entry.name !== "QuickBenchNoop")
    .map((entry) => entry.name.split("/")[0]))];

  const benchmarkForSymbol = (symbol, names) => names.find((name) => {
    const parts = name.split("::");
    const encoded = parts.map((part) => `${new TextEncoder().encode(part).length}${part}`).join("");
    return symbol === name || (symbol.startsWith("_Z") && symbol.includes(encoded));
  });

  const assemblyFunctions = (assembly, benchmarks) => {
    const names = benchmarkNames(benchmarks);
    const functions = new Map();
    const lines = assembly.split("\n");
    const sourceFiles = new Set();
    for (const match of assembly.matchAll(/^\s*\.file\s+(\d+)\s+"([^"]+)"(?:\s+"([^"]+)")?/gm)) {
      const path = match[3] && !match[3].startsWith("/") ? `${match[2]}/${match[3]}` : (match[3] || match[2]);
      if (path === "/tmp/main.cpp" || path === "main.cpp") sourceFiles.add(Number(match[1]));
    }

    for (let index = 0; index < lines.length; index += 1) {
      const type = lines[index].match(/^\s*\.type\s+([^,\s]+)\s*,\s*[@%]function\b/);
      if (!type) continue;
      const name = benchmarkForSymbol(type[1], names);
      if (!name || functions.has(name)) continue;
      const escapedSymbol = type[1].replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const size = new RegExp(`^\\s*\\.size\\s+${escapedSymbol}(?:\\s|,)`);
      let end = index + 1;
      while (end < lines.length && !size.test(lines[end])) end += 1;
      if (end === lines.length) continue;
      const body = [];
      const sourceLines = [];
      let sourceLine = null;
      for (let lineIndex = index; lineIndex <= end; lineIndex += 1) {
        const location = lines[lineIndex].match(/^\s*\.loc\s+(\d+)\s+(\d+)\b/);
        if (location) sourceLine = sourceFiles.has(Number(location[1])) ? Number(location[2]) - 2 : null;
        body.push(lines[lineIndex]);
        sourceLines.push(sourceLine);
      }
      while (body.length && !body.at(-1).trim()) {
        body.pop();
        sourceLines.pop();
      }
      functions.set(name, { text: body.join("\n"), sourceLines });
      index = end;
    }
    return { functions, missing: names.filter((name) => !functions.has(name)) };
  };

  const profiledAssembly = (disassembly, annotation, benchmarks) => {
    const names = benchmarkNames(benchmarks);
    const samples = new Map();
    const addressKey = (address) => address.toLowerCase().replace(/^0+/, "") || "0";
    for (const line of annotation.split("\n")) {
      const match = line.match(/^\s*(\d+(?:\.\d+)?)\s*:\s*([0-9a-f]+):\s+/i);
      if (match) samples.set(addressKey(match[2]), `${match[1]}%`);
    }

    const functions = new Map();
    const metrics = new Map();
    const sourceLines = new Map();
    let name;
    let sourceLine = null;
    for (const line of disassembly.split("\n")) {
      const symbol = line.match(/^\s*[0-9a-f]+\s+<([^>]+)>:$/i);
      if (symbol) {
        name = benchmarkForSymbol(symbol[1], names);
        sourceLine = null;
        if (name && !functions.has(name)) {
          functions.set(name, []);
          metrics.set(name, []);
          sourceLines.set(name, []);
        } else {
          name = undefined;
        }
        continue;
      }
      const location = line.match(/^\s*[^:\s]*main\.cpp:(\d+)\s*$/);
      if (location) {
        sourceLine = Number(location[1]) - 2;
        continue;
      }
      const instruction = line.match(/^\s*([0-9a-f]+):\s+(.+?)\s*$/i);
      if (name && instruction) {
        functions.get(name).push(instruction[2]);
        metrics.get(name).push(samples.get(addressKey(instruction[1])) || "");
        sourceLines.get(name).push(sourceLine);
      }
    }
    for (const [functionName, lines] of functions) {
      if (!lines.length) {
        functions.delete(functionName);
        metrics.delete(functionName);
        sourceLines.delete(functionName);
      } else {
        functions.set(functionName, { text: lines.join("\n"), sourceLines: sourceLines.get(functionName) });
      }
    }
    return { functions, metrics, missing: names.filter((item) => !functions.has(item)) };
  };

  const diffLines = (left, right) => {
    const a = left.split("\n");
    const b = right.split("\n");
    const trace = [];
    const frontier = new Map([[1, 0]]);
    const max = a.length + b.length;
    let traceEntries = 0;
    for (let distance = 0; distance <= max; distance += 1) {
      trace.push(new Map(frontier));
      traceEntries += frontier.size;
      if (traceEntries > 100_000) {
        return [
          ...a.map((line, leftIndex) => ({ type: "removed", line, leftIndex })),
          ...b.map((line, rightIndex) => ({ type: "added", line, rightIndex })),
        ];
      }
      for (let diagonal = -distance; diagonal <= distance; diagonal += 2) {
        let x;
        if (diagonal === -distance || (diagonal !== distance && (frontier.get(diagonal - 1) ?? -Infinity) < (frontier.get(diagonal + 1) ?? -Infinity))) {
          x = frontier.get(diagonal + 1) ?? 0;
        } else {
          x = (frontier.get(diagonal - 1) ?? 0) + 1;
        }
        let y = x - diagonal;
        while (x < a.length && y < b.length && a[x] === b[y]) {
          x += 1;
          y += 1;
        }
        frontier.set(diagonal, x);
        if (x >= a.length && y >= b.length) {
          const operations = [];
          let currentX = a.length;
          let currentY = b.length;
          for (let step = trace.length - 1; step >= 0; step -= 1) {
            const previous = trace[step];
            const currentDiagonal = currentX - currentY;
            const previousDiagonal = currentDiagonal === -step || (currentDiagonal !== step && (previous.get(currentDiagonal - 1) ?? -Infinity) < (previous.get(currentDiagonal + 1) ?? -Infinity))
              ? currentDiagonal + 1
              : currentDiagonal - 1;
            const previousX = previous.get(previousDiagonal) ?? 0;
            const previousY = previousX - previousDiagonal;
            while (currentX > previousX && currentY > previousY) {
              operations.push({ type: "same", line: a[currentX - 1], leftIndex: currentX - 1, rightIndex: currentY - 1 });
              currentX -= 1;
              currentY -= 1;
            }
            if (step === 0) break;
            if (currentX === previousX) {
              operations.push({ type: "added", line: b[currentY - 1], rightIndex: currentY - 1 });
              currentY -= 1;
            } else {
              operations.push({ type: "removed", line: a[currentX - 1], leftIndex: currentX - 1 });
              currentX -= 1;
            }
          }
          return operations.reverse();
        }
      }
    }
    return [];
  };

  const renderAssemblyDiff = ({ functions, missing, metrics }, profileWarning = "") => {
    const controls = document.getElementById("assembly-controls");
    const message = document.getElementById("assembly-message");
    const diff = document.getElementById("assembly-diff");
    const raw = document.getElementById("assembly-raw");
    const names = [...functions.keys()];
    const leftSelect = document.getElementById("assembly-left");
    const rightSelect = document.getElementById("assembly-right");
    message.textContent = "";
    clearSourceHighlight();
    clearAssemblyHighlights();
    assemblyRowsBySourceLine = new Map();
    const showProfileWarning = () => {
      if (!profileWarning) return;
      message.textContent = [message.textContent, profileWarning].filter(Boolean).join(" ");
      message.classList.remove("hidden");
    };
    const render = () => {
      clearSourceHighlight();
      clearAssemblyHighlights();
      assemblyRowsBySourceLine = new Map();
      const leftName = leftSelect.value;
      const rightName = rightSelect.value;
      const leftFunction = functions.get(leftName);
      const rightFunction = functions.get(rightName);
      const operations = leftName === rightName
        ? leftFunction.text.split("\n").map((line, lineIndex) => ({ type: "same", line, leftIndex: lineIndex, rightIndex: lineIndex }))
        : diffLines(leftFunction.text, rightFunction.text);
      diff.replaceChildren();
      const lineNumbers = [0, 0];
      const panes = [document.createElement("pre"), document.createElement("pre")];
      const expectedScroll = new WeakMap();
      panes.forEach((pane, index) => {
        pane.className = "assembly-pane";
        pane.addEventListener("scroll", () => {
          const expected = expectedScroll.get(pane);
          expectedScroll.delete(pane);
          if (expected && pane.scrollTop === expected.top && pane.scrollLeft === expected.left) return;
          const other = panes[1 - index];
          const oldTop = other.scrollTop;
          const oldLeft = other.scrollLeft;
          other.scrollTop = pane.scrollTop;
          other.scrollLeft = pane.scrollLeft;
          if (other.scrollTop !== oldTop || other.scrollLeft !== oldLeft) {
            expectedScroll.set(other, { top: other.scrollTop, left: other.scrollLeft });
          }
        }, { passive: true });
        const label = document.createElement("strong");
        label.textContent = index === 0 ? leftName : rightName;
        pane.append(label);
        diff.append(pane);
      });
      const appendRow = (left, right) => {
        [left, right].forEach((operation, side) => {
          const line = document.createElement("code");
          if (operation) {
            line.textContent = `${operation.type === "same" ? "  " : side === 0 ? "- " : "+ "}${operation.line}`;
            if (operation.type !== "same") line.className = `diff-${operation.type}`;
            const functionData = side === 0 ? leftFunction : rightFunction;
            const lineIndex = side === 0 ? operation.leftIndex : operation.rightIndex;
            const sourceLine = functionData.sourceLines[lineIndex];
            if (Number.isInteger(sourceLine) && sourceLine >= 0) {
              if (!assemblyRowsBySourceLine.has(sourceLine)) assemblyRowsBySourceLine.set(sourceLine, []);
              assemblyRowsBySourceLine.get(sourceLine).push(line);
              line.style.cursor = "pointer";
              line.title = "Hover to highlight this source line";
              line.addEventListener("mouseenter", () => {
                clearSourceHighlight();
                if (!sourceMatchesAssembly) return;
                highlightedSourceLine = code.addLineClass(sourceLine, "background", "assembly-source-highlight");
                code.scrollIntoView({ line: sourceLine, ch: 0 }, 100);
              });
              line.addEventListener("mouseleave", clearSourceHighlight);
            }
            if (metrics) {
              const metric = document.createElement("span");
              metric.className = "assembly-metric";
              metric.textContent = metrics.get(side === 0 ? leftName : rightName)[lineNumbers[side]] || "—";
              line.prepend(metric);
            }
            lineNumbers[side] += 1;
          } else {
            line.textContent = " ";
            line.className = "diff-gap";
            if (metrics) {
              const metric = document.createElement("span");
              metric.className = "assembly-metric";
              line.prepend(metric);
            }
          }
          panes[side].append(line);
        });
      };
      for (let index = 0; index < operations.length;) {
        if (operations[index].type === "same") {
          appendRow(operations[index], operations[index]);
          index += 1;
          continue;
        }
        const removed = [];
        const added = [];
        while (index < operations.length && operations[index].type !== "same") {
          const operation = operations[index];
          (operation.type === "removed" ? removed : added).push(operation);
          index += 1;
        }
        for (let row = 0; row < Math.max(removed.length, added.length); row += 1) appendRow(removed[row], added[row]);
      }
    };

    controls.classList.toggle("hidden", names.length < 2);
    const assembly = window.qbLastResult?.assembly || "";
    raw.classList.toggle("hidden", !assembly || !missing.length);
    raw.textContent = assembly;
    message.classList.toggle("hidden", names.length > 0 && !missing.length);
    if (missing.length && assembly) {
      message.textContent = `Assembly not found for: ${missing.join(", ")}. Output may be truncated or use unsupported symbols; raw assembly is shown below.`;
    }
    if (!names.length) {
      raw.classList.toggle("hidden", !assembly);
      if (!assembly) message.textContent = "Assembly output was not requested.";
      diff.replaceChildren();
      showProfileWarning();
      return;
    }
    leftSelect.replaceChildren(...names.map((name) => new Option(name, name)));
    rightSelect.replaceChildren(...names.map((name) => new Option(name, name)));
    leftSelect.value = names[0];
    rightSelect.value = names[1] || names[0];
    leftSelect.onchange = render;
    rightSelect.onchange = render;
    render();
    showProfileWarning();
  };

  const showHistory = async () => {
    const view = document.getElementById("history-view");
    try {
      const { runs } = await qb.api("/api/runs?kind=quick");
      view.replaceChildren();
      if (!runs.length) view.textContent = "No saved runs yet.";
      const selections = [];
      const compareButton = document.createElement("button");
      compareButton.className = "secondary";
      compareButton.textContent = "Compare selected with latest";
      compareButton.disabled = !window.qbLastResult;
      compareButton.addEventListener("click", async () => {
        const selected = selections.filter((selection) => selection.checkbox.checked);
        const current = window.qbLastResult;
        if (!current) return qb.notice("Run a benchmark before comparing history.", true);
        if (!selected.length) return qb.notice("Select at least one saved run to compare.", true);
        try {
          const previousRuns = await Promise.all(selected.map(({ item }) => qb.api(`/api/runs/${encodeURIComponent(item.id)}`)));
          const datasets = [
            ...previousRuns.map((run, index) => ({
              label: `${run.options.compiler} · ${new Date(selected[index].item.created_at).toLocaleString()}`,
              result: run.result,
            })),
            { label: "Latest", result: current },
          ];
          const latestByName = new Map(chartResults(current).benchmarks.map((entry) => [entry.name, entry]));
          const values = [];
          for (const [name, latest] of latestByName) {
            const series = datasets.flatMap((dataset) => {
              const benchmark = dataset.result.benchmarks?.find((entry) => entry.name === name);
              if (!benchmark || !Number.isFinite(benchmark.cpu_time) || benchmark.cpu_time <= 0) return [];
              return [{
                label: dataset.label,
                value: benchmark.cpu_time,
                change_percent: dataset.label === "Latest" ? null : ((benchmark.cpu_time - latest.cpu_time) / latest.cpu_time) * 100,
              }];
            });
            if (series.length > 1) values.push({ name, series });
          }
          if (!values.length) return qb.notice("No matching benchmark names between selected runs.");
          qb.renderMultiComparison(document.getElementById("chart"), values);
          document.getElementById("benchmark-controls").classList.add("hidden");
          document.getElementById("sample-spread").classList.add("hidden");
          document.getElementById("sample-summary").textContent = `Absolute median CPU time · ${previousRuns.length} saved run${previousRuns.length === 1 ? "" : "s"} plus latest`;
          document.getElementById("result-context").textContent = "Percentage change is measured against the latest run; positive values mean the saved run was slower.";
          await activateTab("chart");
        } catch (error) {
          qb.notice(error.message, true);
        }
      });
      if (runs.length) view.append(compareButton);
      for (const item of runs) {
        const row = document.createElement("div");
        row.className = "history-item";
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.setAttribute("aria-label", `Select saved run from ${item.created_at}`);
        const label = document.createElement("span");
        label.textContent = `${item.options.compiler} · ${item.options.standard} · ${new Date(item.created_at).toLocaleString()}`;
        const details = document.createElement("details");
        details.className = "history-details";
        const summary = document.createElement("summary");
        summary.textContent = "Details";
        const reproducibility = document.createElement("pre");
        reproducibility.className = "output";
        reproducibility.textContent = JSON.stringify(item.result?.reproducibility || { compiler: item.options.compiler, options: item.options }, null, 2);
        details.append(summary, reproducibility);
        row.append(checkbox, label, details);
        view.append(row);
        selections.push({ item, checkbox });
      }
    } catch (error) {
      qb.notice(error.message, true);
    }
  };

  runButton.addEventListener("click", async () => {
    if (!compilerSelect.value) return qb.notice("Select an installed compiler first.", true);
    runButton.disabled = true;
    runButton.textContent = "Running…";
    document.getElementById("run-progress").classList.remove("hidden");
    try {
      const submittedCode = getCode();
      const submission = await qb.api("/api/quick", {
        method: "POST",
        body: JSON.stringify({ code: submittedCode, compiler: compilerSelect.value, options: options() }),
      });
      const result = await qb.pollJob(submission.job_id);
      const { benchmarks, reference } = chartResults(result);
      assemblySource = submittedCode;
      sourceMatchesAssembly = getCode() === submittedCode;
      window.qbLastResult = result;
      document.getElementById("run-actions").classList.remove("hidden");
      document.getElementById("share-run").href = `/share/${encodeURIComponent(result.share_token)}`;
      document.getElementById("export-run").href = `/api/shared/${encodeURIComponent(result.share_token)}/export`;
      document.getElementById("empty-state").classList.add("hidden");
      document.getElementById("chart-view").classList.remove("hidden");
      document.getElementById("sample-spread").classList.remove("hidden");
      chartBenchmarks = benchmarks;
      document.getElementById("benchmark-controls").classList.remove("hidden");
      renderBenchmarkView();
      document.getElementById("sample-summary").textContent = benchmarks
        .map((entry) => `${entry.name}: median ${Number(entry.cpu_time).toFixed(2)} ns · range ${Number(entry.cpu_time_min).toFixed(2)}–${Number(entry.cpu_time_max).toFixed(2)} ns`)
        .join(" | ");
      document.getElementById("result-context").textContent =
        `${result.compiler} · ${result.context?.host_name || "host"} · ${result.sample_count} samples (median) · reference: ${reference.name} (${reference.cpu_time.toFixed(2)} ns)`;
      const reproducibility = document.getElementById("repro-details");
      reproducibility.classList.toggle("hidden", !result.reproducibility);
      document.getElementById("repro-data").textContent = result.reproducibility ? JSON.stringify(result.reproducibility, null, 2) : "";
      document.getElementById("output-view").textContent = result.stdout || "No compiler output.";
      let functions = assemblyFunctions(result.assembly || "", result.benchmarks);
      let profileError = (result.profile_error || "").trim();
      if (/^Percent\s*\|/.test(profileError)) {
        profileError = "perf annotate failed; its diagnostic was mixed with disassembly output.";
      } else if (profileError.length > 300) {
        profileError = `${profileError.slice(0, 300)}…`;
      }
      const profileWarnings = profileError ? [`Perf profiling unavailable: ${profileError}`] : [];
      if (result.perf_disassembly && result.perf_annotation && result.assembly) {
        const profiled = profiledAssembly(result.perf_disassembly, result.perf_annotation, result.benchmarks);
        if (profiled.missing.length) {
          profileWarnings.push(`Perf disassembly not found for: ${profiled.missing.join(", ")}. Compiler assembly is shown without annotations.`);
        } else if (![...profiled.metrics.values()].some((values) => values.some(Boolean))) {
          profileWarnings.push("No perf instruction samples could be matched to the benchmark functions.");
        } else {
          functions = profiled;
        }
      }
      renderAssemblyDiff(functions, profileWarnings.join(" "));
      activateTab("chart");
      qb.notice("Benchmark finished.");
    } catch (error) {
      qb.notice(error.message, true);
      document.getElementById("output-view").textContent = error.message;
    } finally {
      document.getElementById("run-progress").classList.add("hidden");
      runButton.disabled = false;
      runButton.textContent = "Run benchmark";
    }
  });
  code.on("keydown", (_editor, event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      runButton.click();
    }
  });
  loadEnvironment();
})();
