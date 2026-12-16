const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");

const source = readFileSync(join(__dirname, "..", "src", "quickbench", "static", "js", "quick.js"), "utf8");
const buildSource = readFileSync(join(__dirname, "..", "src", "quickbench", "static", "js", "build.js"), "utf8");
const commonSource = readFileSync(join(__dirname, "..", "src", "quickbench", "static", "js", "common.js"), "utf8");

const element = (value = "") => {
  const classes = new Set();
  const listeners = new Map();
  return {
    value,
    options: [],
    selectedOptions: [],
    children: [],
    style: {},
    scrollTop: 0,
    scrollLeft: 0,
    classList: {
      add: (name) => classes.add(name),
      remove: (name) => classes.delete(name),
      contains: (name) => classes.has(name),
      toggle(name, force) {
        if (force) classes.add(name);
        else classes.delete(name);
      },
    },
    addEventListener: (name, callback) => listeners.set(name, callback),
    setAttribute() {},
    click: () => listeners.get("click")(),
    dispatch: (name, event) => listeners.get(name)(event),
    append(...children) { this.children.push(...children); },
    prepend(...children) { this.children.unshift(...children); },
    replaceChildren(...children) { this.children = children; },
    add(option) { this.options.push(option); },
    querySelector: () => ({ disabled: false }),
  };
};

const setup = async (benchmarks, previous = null, assembly = "", overrides = {}) => {
  const nodes = new Map();
  const getElementById = (id) => {
    if (!nodes.has(id)) nodes.set(id, element());
    return nodes.get(id);
  };
  getElementById("compiler").value = "gcc-14";
  getElementById("samples").value = "3";
  getElementById("run-progress").classList.add("hidden");
  const tabs = ["chart", "history", "output", "assembly"].map((name) => ({
    ...element(),
    dataset: { tab: name },
  }));
  const result = {
    compiler: "gcc-14",
    sample_count: 3,
    noop_cpu_time: 1,
    share_token: "test",
    assembly,
    reproducibility: {
      compiler: "gcc-14",
      compiler_version: "g++ (GCC) 14.2.0",
      image_id: "sha256:test-image",
      options: { standard: "c++20", optimization: "3", library: "gnu", flags: [], samples: 3 },
    },
    benchmarks: benchmarks || [
      { name: "QuickBenchNoop", cpu_time: 1, relative_to_noop: 1 },
      { name: "BM_VectorPushBack", cpu_time: 1000, cpu_time_min: 950, cpu_time_max: 1050, relative_to_noop: 1000 },
      { name: "BM_VectorPushBack2", cpu_time: 2000, cpu_time_min: 1950, cpu_time_max: 2050, relative_to_noop: 2000 },
    ],
  };
  const rendered = [];
  const comparisons = [];
  const multiComparisons = [];
  const spreads = [];
  const notices = [];
  const codeHighlights = [];
  const editorWrapper = element();
  const editorListeners = new Map();
  let editorText = "line one\nline two\nline three\nline four\nBENCHMARK(BM_VectorPushBack);";
  const editSource = (text) => {
    editorText = text;
    editorListeners.get("change")();
  };
  runInNewContext(source, {
    document: {
      getElementById,
      createElement: () => element(),
      documentElement: { dataset: { theme: "light" } },
      querySelectorAll: () => tabs,
    },
    window: { addEventListener() {} },
    CodeMirror: { fromTextArea: () => ({
      getValue: () => editorText,
      getWrapperElement: () => editorWrapper,
      coordsChar: ({ top }) => ({ line: top }),
      on: (name, callback) => editorListeners.set(name, callback),
      addLineClass: (...args) => { codeHighlights.push(["add", ...args]); return args[0]; },
      removeLineClass: (...args) => codeHighlights.push(["remove", ...args]),
      scrollIntoView: (...args) => codeHighlights.push(["scroll", ...args]),
    }) },
    localStorage: { getItem: () => null, setItem() {} },
    TextEncoder,
    Option: function Option(text, value) { return { text, value }; },
    qb: {
      api: async (path) => {
        if (path === "/api/env") {
          return {
            docker_available: true,
            compilers: [{ name: "gcc-14", available: true, standards: ["c++20"], libraries: ["gnu"] }],
          };
        }
        if (path === "/api/quick") return overrides.submit ? overrides.submit() : { job_id: "test" };
        if (path === "/api/runs?kind=quick") {
          return {
            runs: overrides.historyRuns || [{ id: "previous", options: { compiler: "gcc-14", standard: "c++20" }, created_at: "2026-11-27" }],
          };
        }
        if (path.startsWith("/api/runs/")) {
          const id = path.slice("/api/runs/".length);
          if (overrides.runDetails?.[id]) return overrides.runDetails[id];
          if (id === "previous") return { options: { compiler: "gcc-14" }, result: { benchmarks: previous } };
        }
        throw new Error(`Unexpected API request: ${path}`);
      },
      pollJob: async () => overrides.poll ? overrides.poll(result) : result,
      renderVerticalBars: (...args) => rendered.push(args),
      renderComparison: (...args) => comparisons.push(args),
      renderMultiComparison: (...args) => multiComparisons.push(args),
      renderSpread: (...args) => spreads.push(args),
      setStatus() {},
      notice: (message, isError) => notices.push({ message, isError }),
    },
  });

  await Promise.resolve();
  return { getElementById, tabs, rendered, comparisons, multiComparisons, spreads, notices, result, codeHighlights, editorWrapper, editSource };
};

test("Benchmark progress is visible during submission and polling, then hidden on success", async () => {
  let submit;
  let finish;
  const submission = new Promise((resolve) => { submit = resolve; });
  const polling = new Promise((resolve) => { finish = resolve; });
  const { getElementById, result } = await setup(undefined, null, "", {
    submit: () => submission,
    poll: () => polling,
  });
  const progress = getElementById("run-progress");
  const button = getElementById("run-quick");
  assert.equal(progress.classList.contains("hidden"), true);
  const run = button.click();
  assert.equal(progress.classList.contains("hidden"), false);
  assert.equal(button.disabled, true);
  submit({ job_id: "test" });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(progress.classList.contains("hidden"), false);
  finish(result);
  await run;
  assert.equal(progress.classList.contains("hidden"), true);
  assert.equal(button.disabled, false);
});

test("Benchmark progress is hidden after submission or polling errors", async () => {
  for (const overrides of [
    { submit: async () => { throw new Error("Submission failed"); } },
    { poll: async () => { throw new Error("Job failed"); } },
  ]) {
    const { getElementById, notices } = await setup(undefined, null, "", overrides);
    await getElementById("run-quick").click();
    assert.equal(getElementById("run-progress").classList.contains("hidden"), true);
    assert.equal(getElementById("run-quick").disabled, false);
    assert.equal(notices.at(-1).isError, true);
  }
});

const setupBuild = async (overrides = {}, selected = [{ value: "gcc-14" }]) => {
  const nodes = new Map();
  const getElementById = (id) => {
    if (!nodes.has(id)) nodes.set(id, element());
    return nodes.get(id);
  };
  getElementById("build-progress").classList.add("hidden");
  getElementById("compiler-checks").querySelectorAll = () => selected;
  const notices = [];
  const breakdowns = [];
  runInNewContext(buildSource, {
    document: {
      getElementById,
      createElement: (tagName) => Object.assign(element(), { tagName }),
      documentElement: { dataset: { theme: "light" } },
      querySelectorAll: () => [],
    },
    window: { addEventListener() {} },
    Blob,
    URL: { createObjectURL: () => "blob:test", revokeObjectURL() {} },
    CodeMirror: { fromTextArea: () => ({ getValue: () => "int main() {}", on() {} }) },
    localStorage: { getItem: () => null, setItem() {} },
    TextEncoder,
    Option: function Option(text, value) { return { text, value }; },
    qb: {
      api: async (path, ...args) => {
        if (path === "/api/env") return { docker_available: true, compilers: [] };
        if (path === "/api/build") return overrides.submit ? overrides.submit(...args) : { job_id: "test" };
        throw new Error(`Unexpected API request: ${path}`);
      },
      pollJob: async () => overrides.poll ? overrides.poll() : { compilers: [], share_token: "test" },
      renderBinaryBreakdown: (...args) => breakdowns.push(args),
      renderBars() {},
      setStatus() {},
      notice: (message, isError) => notices.push({ message, isError }),
    },
  });
  await Promise.resolve();
  return { getElementById, notices, breakdowns };
};

test("Build sends the optional timing flag and renders phase and trace downloads", async () => {
  let payload;
  const { getElementById } = await setupBuild({
    submit: ({ body }) => {
      payload = JSON.parse(body);
      return { job_id: "test" };
    },
    poll: async () => ({
      compilers: [{
        compiler: "clang-19",
        timing_phases: [{ phase: "Frontend", wall_seconds: 0.25, count: 4 }],
        time_trace: { traceEvents: [] },
      }],
      share_token: "test",
    }),
  });
  getElementById("compile-trace").checked = true;
  await getElementById("run-build").click();

  assert.equal(payload.options.compile_trace, true);
  assert.equal(getElementById("compile-timing").classList.contains("hidden"), false);
  assert.equal(getElementById("compile-timing-view").children.length, 1);
  assert.equal(getElementById("build-traces").children[0].download, "quickbench-clang-19-ftime-trace.json");
});

test("Build statistics use labeled compiler cards and separate sample/output details", async () => {
  const { getElementById } = await setupBuild({
    poll: async () => ({
      compilers: [{
        compiler: "gcc-14",
        seconds: 0.025,
        compile_min_seconds: 0.024,
        compile_max_seconds: 0.026,
        compile_stdev_seconds: 0.0008,
        compile_samples_seconds: [0.024, 0.025, 0.026],
        preprocess_seconds: 0.003,
        link_seconds: 0.008,
        link_samples_seconds: [0.007, 0.008, 0.009],
        peak_memory_kb: 20480,
        peak_memory_samples_kb: [20480, 21504],
        object_size_bytes: 52,
        executable_size_bytes: 68,
        stdout: "Build warnings go here.",
      }],
      share_token: "test",
    }),
  });
  await getElementById("run-build").click();

  const descendants = (node) => [node, ...node.children.flatMap(descendants)];
  const statistics = descendants(getElementById("build-metrics"));
  const labels = statistics.filter((node) => node.tagName === "dt").map((node) => node.textContent);
  const displayedValues = statistics.filter((node) => node.tagName === "dd").map((node) => node.textContent);
  assert.equal(statistics.find((node) => node.className === "build-statistics-card").children[0].textContent, "gcc-14");
  assert.deepEqual(labels, [
    "Compile median",
    "Compile samples",
    "Compile range",
    "Compile std. dev.",
    "Preprocessing",
    "Linking",
    "Peak memory",
    "Object file",
    "Executable",
  ]);
  assert.ok(displayedValues.includes("25.0 ms"));
  assert.ok(displayedValues.some((value) => value.replace(/\D/g, "") === "20480" && value.endsWith("KiB")));

  const output = descendants(getElementById("build-output"));
  const details = output.find((node) => node.tagName === "details");
  const pre = output.find((node) => node.tagName === "pre");
  assert.equal(details.open, true);
  assert.match(pre.textContent, /Compile samples: 24\.0 ms, 25\.0 ms, 26\.0 ms/);
  assert.match(pre.textContent, /Peak memory samples: .+ KiB, .+ KiB/);
  assert.match(pre.textContent, /Build warnings go here\./);
});

test("Build progress remains visible during submission and polling until completion", async () => {
  let submit;
  let finish;
  const submission = new Promise((resolve) => { submit = resolve; });
  const polling = new Promise((resolve) => { finish = resolve; });
  const { getElementById, breakdowns } = await setupBuild({ submit: () => submission, poll: () => polling });
  const progress = getElementById("build-progress");
  const button = getElementById("run-build");
  assert.equal(progress.classList.contains("hidden"), true);
  const run = button.click();
  assert.equal(progress.classList.contains("hidden"), false);
  assert.equal(button.disabled, true);
  submit({ job_id: "test" });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(progress.classList.contains("hidden"), false);
  finish({ compilers: [], share_token: "test" });
  await run;
  assert.equal(progress.classList.contains("hidden"), true);
  assert.equal(button.disabled, false);
  assert.equal(getElementById("build-binary-breakdown").classList.contains("hidden"), false);
  assert.equal(breakdowns.length, 1);
  assert.equal(breakdowns[0][0], getElementById("build-binary-view"));
});

test("Build progress stays hidden for invalid selection and clears after errors", async () => {
  const invalid = await setupBuild({}, []);
  await invalid.getElementById("run-build").click();
  assert.equal(invalid.getElementById("build-progress").classList.contains("hidden"), true);
  assert.equal(invalid.notices.at(-1).isError, true);

  for (const overrides of [
    { submit: async () => { throw new Error("Submission failed"); } },
    { poll: async () => { throw new Error("Job failed"); } },
  ]) {
    const { getElementById, notices } = await setupBuild(overrides);
    await getElementById("run-build").click();
    assert.equal(getElementById("build-progress").classList.contains("hidden"), true);
    assert.equal(getElementById("run-build").disabled, false);
    assert.equal(notices.at(-1).isError, true);
  }
});

test("Vertical benchmark bars use relative heights, distinct colors, and readable labels", () => {
  const window = {};
  runInNewContext(commonSource, {
    window,
    document: { getElementById: () => null, createElement: () => element() },
  });
  const chart = element();
  window.qb.renderVerticalBars(chart, [
    { name: "Fast benchmark", ratio: 1 },
    { name: "Slow benchmark", ratio: 4 },
  ], "name", "ratio", (value) => `${value.toFixed(2)}× fastest`);

  assert.equal(chart.classList.contains("vertical-chart"), true);
  const [fast, slow] = chart.children;
  const fastBar = fast.children[0].children[0];
  const slowBar = slow.children[0].children[0];
  assert.equal(fastBar.style.height, "25%");
  assert.equal(slowBar.style.height, "100%");
  assert.notEqual(fastBar.style.backgroundColor, slowBar.style.backgroundColor);
  assert.equal(fastBar.children[0].textContent, "1.00× fastest");
  assert.equal(slow.children[1].textContent, "Slow benchmark");

  window.qb.renderComparison(chart, [{ name: "Fast benchmark", previous: 1, current: 2 }]);
  assert.equal(chart.classList.contains("vertical-chart"), false);
  assert.equal(chart.children[0].className, "comparison-row");
});

test("Multi-run comparisons show absolute values and spread charts show individual samples", () => {
  const window = {};
  runInNewContext(commonSource, {
    window,
    document: { getElementById: () => null, createElement: () => element() },
  });
  const chart = element();
  window.qb.renderMultiComparison(chart, [{
    name: "BM_Test",
    series: [
      { label: "gcc-14", value: 12, change_percent: 20 },
      { label: "Latest", value: 10, change_percent: null },
    ],
  }]);
  assert.equal(chart.children[0].className, "comparison-row");
  assert.match(chart.children[0].children[1].children[0].children[2].textContent, /12\.00 ns \(\+20\.0% vs latest\)/);
  const spread = element();
  window.qb.renderSpread(spread, [{
    name: "BM_Test",
    cpu_time: 10,
    cpu_time_min: 8,
    cpu_time_max: 12,
    cpu_time_samples: [8, 10, 12],
  }]);
  assert.equal(spread.children[0].className, "spread-row");
  assert.equal(spread.children[0].children[1].children.filter((child) => child.className === "spread-point").length, 3);
});

test("Chart shows the empty state only before a benchmark result exists", async () => {
  const { getElementById, tabs, rendered } = await setup();
  const hidden = (id) => getElementById(id).classList.contains("hidden");
  const chartTab = tabs.find((tab) => tab.dataset.tab === "chart");
  const outputTab = tabs.find((tab) => tab.dataset.tab === "output");

  await outputTab.click();
  assert.equal(hidden("empty-state"), true);
  await chartTab.click();
  assert.equal(hidden("empty-state"), false);
  assert.equal(hidden("chart-view"), true);

  await getElementById("run-quick").click();
  assert.equal(hidden("empty-state"), true);
  assert.equal(hidden("chart-view"), false);
  assert.equal(rendered.length, 1);
  assert.deepEqual(Array.from(rendered[0][1], (entry) => entry.name), ["BM_VectorPushBack", "BM_VectorPushBack2"]);

  await outputTab.click();
  assert.equal(hidden("empty-state"), true);
  assert.equal(hidden("chart-view"), true);
  await chartTab.click();
  assert.equal(hidden("empty-state"), true);
  assert.equal(hidden("chart-view"), false);
});

test("Chart uses the fastest user CPU time, regardless of order or no-op ratios", async () => {
  const benchmarks = [
    { name: "QuickBenchNoop", cpu_time: 0.1 },
    { name: "BM_Slow", cpu_time: 200 },
    { name: "BM_Fast", cpu_time: 50 },
    { name: "BM_Tied", cpu_time: 50 },
  ];
  const { getElementById, rendered, result } = await setup(benchmarks);
  await getElementById("run-quick").click();
  const [, rows, , valueKey, format] = rendered[0];
  assert.deepEqual(Array.from(rows, (entry) => [entry.name, entry[valueKey]]), [
    ["BM_Fast", 1], ["BM_Tied", 1], ["BM_Slow", 4],
  ]);
  assert.equal(format(1), "1.00× fastest");
  assert.match(getElementById("result-context").textContent, /reference: BM_Fast \(50.00 ns\)/);
  assert.ok(!getElementById("sample-summary").textContent.includes("QuickBenchNoop"));
  assert.equal(result.benchmarks, benchmarks);
  assert.equal(benchmarks[1].relative_to_fastest, undefined);
});

test("Benchmark chart can filter and sort results", async () => {
  const { getElementById, rendered } = await setup([
    { name: "BM_Slow", cpu_time: 30, cpu_time_stdev: 2 },
    { name: "BM_Fast", cpu_time: 10, cpu_time_stdev: 1 },
  ]);
  await getElementById("run-quick").click();
  getElementById("benchmark-filter").value = "fast";
  getElementById("benchmark-filter").dispatch("input");
  assert.deepEqual(Array.from(rendered.at(-1)[1], (entry) => entry.name), ["BM_Fast"]);
  getElementById("benchmark-filter").value = "";
  getElementById("benchmark-sort").value = "median-desc";
  getElementById("benchmark-sort").dispatch("change");
  assert.deepEqual(Array.from(rendered.at(-1)[1], (entry) => entry.name), ["BM_Slow", "BM_Fast"]);
});

test("History comparison excludes the harness and reports absolute time change versus latest", async () => {
  const { getElementById, tabs, multiComparisons, notices } = await setup(undefined, [
    { name: "QuickBenchNoop", cpu_time: 0.01 },
    { name: "BM_VectorPushBack", cpu_time: 400 },
    { name: "BM_VectorPushBack2", cpu_time: 100 },
  ]);
  await getElementById("run-quick").click();
  await tabs.find((tab) => tab.dataset.tab === "history").click();
  const history = getElementById("history-view");
  history.children[1].children[0].checked = true;
  await history.children[0].click();
  assert.equal(multiComparisons.length, 1, JSON.stringify(notices));
  assert.deepEqual(Array.from(multiComparisons[0][1], (entry) => [
    entry.name,
    Array.from(entry.series, (series) => [series.value, series.change_percent]),
  ]), [
    ["BM_VectorPushBack", [[400, -60], [1000, null]]],
    ["BM_VectorPushBack2", [[100, -95], [2000, null]]],
  ]);
  assert.match(getElementById("result-context").textContent, /positive values mean the saved run was slower/);
});

test("History compares multiple saved runs and identifies each series", async () => {
  const { getElementById, tabs, multiComparisons, notices } = await setup([
    { name: "BM_Test", cpu_time: 10 },
  ], null, "", {
    historyRuns: [
      { id: "previous", options: { compiler: "gcc-14", standard: "c++20" }, created_at: "2026-11-27" },
      { id: "older", options: { compiler: "clang-20", standard: "c++23" }, created_at: "2026-11-26" },
    ],
    runDetails: {
      previous: { options: { compiler: "gcc-14" }, result: { benchmarks: [{ name: "BM_Test", cpu_time: 20 }] } },
      older: { options: { compiler: "clang-20" }, result: { benchmarks: [{ name: "BM_Test", cpu_time: 30 }] } },
    },
  });
  await getElementById("run-quick").click();
  await tabs.find((tab) => tab.dataset.tab === "history").click();
  const history = getElementById("history-view");
  history.children[1].children[0].checked = true;
  history.children[2].children[0].checked = true;
  await history.children[0].click();
  assert.equal(multiComparisons.length, 1, JSON.stringify(notices));
  assert.equal(multiComparisons[0][1][0].series.length, 3);
  assert.equal(multiComparisons[0][1][0].series[0].label.startsWith("gcc-14"), true);
  assert.equal(multiComparisons[0][1][0].series[1].label.startsWith("clang-20"), true);
  assert.equal(multiComparisons[0][1][0].series[2].label, "Latest");
});

test("Reproducibility details and sample spread are shown with a benchmark result", async () => {
  const { getElementById, spreads, result } = await setup([
    { name: "BM_Test", cpu_time: 10, cpu_time_min: 8, cpu_time_max: 12, cpu_time_samples: [8, 10, 12] },
  ]);
  await getElementById("run-quick").click();
  assert.equal(spreads.length, 1);
  assert.equal(spreads[0][1][0].cpu_time_samples.length, 3);
  assert.equal(getElementById("repro-details").classList.contains("hidden"), false);
  assert.match(getElementById("repro-data").textContent, /sha256:test-image/);
  assert.equal(result.reproducibility.image_id, "sha256:test-image");
});

test("Unusable timing results show an error instead of an invalid reference", async () => {
  for (const benchmarks of [
    [{ name: "QuickBenchNoop", cpu_time: 1 }],
    [{ name: "BM_Zero", cpu_time: 0 }],
    [{ name: "BM_Invalid", cpu_time: null }],
  ]) {
    const { getElementById, rendered, notices } = await setup(benchmarks);
    await getElementById("run-quick").click();
    assert.equal(rendered.length, 0);
    assert.equal(notices.at(-1).isError, true);
    assert.equal(getElementById("output-view").textContent, notices.at(-1).message);
  }
});

test("Assembly view diffs registered benchmark functions and highlights changed lines", async () => {
  const assembly = [
    ".type _ZL6BM_Foov, @function",
    "_ZL6BM_Foov:",
    "  movl $1, %eax",
    "  ret",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
    ".type _ZL6BM_Barv, @function",
    "_ZL6BM_Barv:",
    "  movl $2, %eax",
    "  ret",
    ".size _ZL6BM_Barv, .-_ZL6BM_Barv",
  ].join("\n");
  const { getElementById, tabs } = await setup([
    { name: "QuickBenchNoop", cpu_time: 1 },
    { name: "BM_Foo", cpu_time: 10 },
    { name: "BM_Bar", cpu_time: 20 },
  ], null, assembly);

  await getElementById("run-quick").click();
  await tabs.find((tab) => tab.dataset.tab === "assembly").click();

  const left = getElementById("assembly-left");
  const right = getElementById("assembly-right");
  const diff = getElementById("assembly-diff");
  assert.equal(left.value, "BM_Foo");
  assert.equal(right.value, "BM_Bar");
  const removedInstruction = diff.children[0].children.find((line) => line.textContent.includes("movl $1"));
  const addedInstruction = diff.children[1].children.find((line) => line.textContent.includes("movl $2"));
  assert.equal(removedInstruction.className, "diff-removed");
  assert.equal(addedInstruction.className, "diff-added");
  assert.equal(removedInstruction.textContent, "-   movl $1, %eax");
  assert.equal(addedInstruction.textContent, "+   movl $2, %eax");

  right.value = "BM_Foo";
  right.onchange();
  assert.ok(Array.from(diff.children[0].children).every((line) => line.className !== "diff-added"));
});

test("Hovering an assembly line highlights and clears its corresponding source line", async () => {
  const assembly = [
    '.file 1 "/tmp/main.cpp"',
    ".type _ZL6BM_Foov, @function",
    "_ZL6BM_Foov:",
    "  .loc 1 4 0",
    "  movl $1, %eax",
    "  .loc 1 5 0",
    "  ret",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
  ].join("\n");
  const { getElementById, codeHighlights } = await setup([
    { name: "BM_Foo", cpu_time: 10 },
  ], null, assembly);
  await getElementById("run-quick").click();

  const instruction = getElementById("assembly-diff").children[0].children.find((line) => line.textContent.includes("movl"));
  instruction.dispatch("mouseenter");
  assert.deepEqual(codeHighlights[0], ["add", 2, "background", "assembly-source-highlight"]);
  assert.equal(codeHighlights[1][0], "scroll");
  assert.equal(codeHighlights[1][1].line, 2);
  assert.equal(codeHighlights[1][1].ch, 0);
  assert.equal(codeHighlights[1][2], 100);
  instruction.dispatch("mouseleave");
  assert.deepEqual(codeHighlights[2], ["remove", 2, "background", "assembly-source-highlight"]);
});

test("Clang two-path file directives map assembly instructions to source lines", async () => {
  const assembly = [
    '.file 0 "/tmp" "main.cpp" md5 0x1234',
    ".type _ZL6BM_Foov,@function",
    '.file 1 "/tmp" "main.cpp" md5 0x1234',
    "  .loc 1 4 0",
    "  movl $1, %eax",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
  ].join("\n");
  const { getElementById, codeHighlights } = await setup([{ name: "BM_Foo", cpu_time: 10 }], null, assembly);
  await getElementById("run-quick").click();
  const instruction = getElementById("assembly-diff").children[0].children.find((line) => line.textContent.includes("movl"));
  instruction.dispatch("mouseenter");
  assert.deepEqual(codeHighlights[0], ["add", 2, "background", "assembly-source-highlight"]);
});

test("Hovering source highlights matching rows in both panes and clears stale highlights", async () => {
  const assembly = [
    '.file 1 "/tmp/main.cpp"',
    ".type _ZL6BM_Foov,@function",
    ".loc 1 4 0",
    "  movl $1, %eax",
    "  addl $1, %eax",
    ".loc 1 5 0",
    "  ret",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
    ".type _ZL6BM_Barv,@function",
    ".loc 1 4 0",
    "  movl $1, %eax",
    "  subl $1, %eax",
    ".loc 1 5 0",
    "  ret",
    ".size _ZL6BM_Barv, .-_ZL6BM_Barv",
  ].join("\n");
  const { getElementById, editorWrapper, editSource, codeHighlights } = await setup([
    { name: "BM_Foo", cpu_time: 10 }, { name: "BM_Bar", cpu_time: 20 },
  ], null, assembly);
  await getElementById("run-quick").click();
  const hover = (line) => editorWrapper.dispatch("mousemove", {
    clientX: 0, clientY: line, target: { closest: () => true },
  });
  let [left, right] = getElementById("assembly-diff").children;
  const find = (pane, text) => pane.children.find((row) => row.textContent.includes(text));
  hover(2);
  assert.deepEqual(codeHighlights[0], ["add", 2, "background", "assembly-source-highlight"]);
  for (const row of [find(left, "movl"), find(left, "addl"), find(right, "movl"), find(right, "subl")]) {
    assert.equal(row.classList.contains("assembly-related-highlight"), true);
  }
  assert.equal(find(left, "ret").classList.contains("assembly-related-highlight"), false);
  hover(3);
  assert.deepEqual(codeHighlights.slice(1, 3), [
    ["remove", 2, "background", "assembly-source-highlight"],
    ["add", 3, "background", "assembly-source-highlight"],
  ]);
  assert.equal(find(left, "movl").classList.contains("assembly-related-highlight"), false);
  assert.equal(find(left, "ret").classList.contains("assembly-related-highlight"), true);
  editorWrapper.dispatch("mouseleave");
  assert.deepEqual(codeHighlights[3], ["remove", 3, "background", "assembly-source-highlight"]);
  assert.equal(find(left, "ret").classList.contains("assembly-related-highlight"), false);

  hover(2);
  getElementById("assembly-right").value = "BM_Foo";
  getElementById("assembly-right").onchange();
  assert.equal(find(left, "movl").classList.contains("assembly-related-highlight"), false);
  [left, right] = getElementById("assembly-diff").children;
  hover(2);
  assert.equal(find(left, "addl").classList.contains("assembly-related-highlight"), true);
  assert.equal(find(right, "addl").classList.contains("assembly-related-highlight"), true);

  editSource("changed source");
  assert.equal(find(left, "addl").classList.contains("assembly-related-highlight"), false);
  assert.deepEqual(codeHighlights.at(-1), ["remove", 2, "background", "assembly-source-highlight"]);
  hover(2);
  assert.equal(find(left, "addl").classList.contains("assembly-related-highlight"), false);
  editSource("line one\nline two\nline three\nline four\nBENCHMARK(BM_VectorPushBack);");
  hover(2);
  assert.equal(find(left, "addl").classList.contains("assembly-related-highlight"), true);
});

test("Editing while a benchmark is running prevents stale source-to-assembly highlights", async () => {
  const assembly = [
    '.file 1 "/tmp/main.cpp"',
    ".type _ZL6BM_Foov,@function",
    ".loc 1 4 0",
    "  movl $1, %eax",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
  ].join("\n");
  let finish;
  const polling = new Promise((resolve) => { finish = resolve; });
  const { getElementById, editorWrapper, editSource, result } = await setup(
    [{ name: "BM_Foo", cpu_time: 10 }], null, assembly, { poll: () => polling },
  );
  const run = getElementById("run-quick").click();
  editSource("edited while running");
  finish(result);
  await run;
  editorWrapper.dispatch("mousemove", { clientX: 0, clientY: 2, target: { closest: () => true } });
  const instruction = getElementById("assembly-diff").children[0].children.find((row) => row.textContent.includes("movl"));
  assert.equal(instruction.classList.contains("assembly-related-highlight"), false);
});

test("Assembly comparison distinguishes benchmark names with common prefixes", async () => {
  const assembly = [
    "\t.type\t_ZL17BM_VectorPushBackRN9benchmark5StateE,@function",
    "_ZL17BM_VectorPushBackRN9benchmark5StateE:",
    "\tincl\t(%rdi)",
    "\t.size\t_ZL17BM_VectorPushBackRN9benchmark5StateE, .Lfunc_end0-_ZL17BM_VectorPushBackRN9benchmark5StateE",
    "\t.type\t_ZL18BM_VectorPushBack2RN9benchmark5StateE,@function",
    "_ZL18BM_VectorPushBack2RN9benchmark5StateE:",
    "\taddl\t$2, (%rdi)",
    "\t.size\t_ZL18BM_VectorPushBack2RN9benchmark5StateE, .Lfunc_end1-_ZL18BM_VectorPushBack2RN9benchmark5StateE",
  ].join("\n");
  const { getElementById } = await setup(undefined, null, assembly);
  await getElementById("run-quick").click();

  assert.equal(getElementById("assembly-controls").classList.contains("hidden"), false);
  assert.equal(getElementById("assembly-left").value, "BM_VectorPushBack");
  assert.equal(getElementById("assembly-right").value, "BM_VectorPushBack2");
  const panes = getElementById("assembly-diff").children;
  assert.ok(panes[0].children.some((line) => line.textContent.includes("incl")));
  assert.ok(panes[1].children.some((line) => line.textContent.includes("addl")));
  assert.equal(panes[0].children[1].className, "diff-removed");
  assert.equal(panes[1].children[1].className, "diff-added");
  assert.ok(panes[1].children[1].textContent.includes("BM_VectorPushBack2"));
});

test("Assembly warns when another benchmark is missing or truncated", async () => {
  const assembly = [
    ".type _ZL17BM_VectorPushBackRN9benchmark5StateE, @object",
    ".size _ZL17BM_VectorPushBackRN9benchmark5StateE, 8",
    ".type _ZL17BM_VectorPushBackRN9benchmark5StateE, @function",
    "  ret",
    ".size _ZL17BM_VectorPushBackRN9benchmark5StateE, .-_ZL17BM_VectorPushBackRN9benchmark5StateE",
    ".type _ZL18BM_VectorPushBack2RN9benchmark5StateE, @function",
    "  ret",
  ].join("\n");
  const { getElementById, tabs } = await setup(undefined, null, assembly);
  await getElementById("run-quick").click();
  await tabs.find((tab) => tab.dataset.tab === "assembly").click();

  assert.match(getElementById("assembly-message").textContent, /BM_VectorPushBack2/);
  assert.equal(getElementById("assembly-raw").textContent, assembly);
  assert.equal(getElementById("assembly-raw").classList.contains("hidden"), false);
  const pane = getElementById("assembly-diff").children[0];
  assert.ok(pane.children.some((line) => line.textContent.includes("@function")));
  assert.ok(!pane.children.some((line) => line.textContent.includes("@object")));
});

test("Assembly panes synchronize scrolling in both directions after selecting benchmarks", async () => {
  const assembly = [
    ".type _ZL6BM_Foov, @function",
    "  ret",
    ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
    ".type _ZL6BM_Barv, @function",
    "  ret",
    ".size _ZL6BM_Barv, .-_ZL6BM_Barv",
  ].join("\n");
  const { getElementById } = await setup([
    { name: "BM_Foo", cpu_time: 10 },
    { name: "BM_Bar", cpu_time: 20 },
  ], null, assembly);
  await getElementById("run-quick").click();

  const rightSelect = getElementById("assembly-right");
  rightSelect.value = "BM_Foo";
  rightSelect.onchange();
  const [left, right] = getElementById("assembly-diff").children;
  let rightScrollLeft = 0;
  Object.defineProperty(right, "scrollLeft", {
    get: () => rightScrollLeft,
    set: (value) => { rightScrollLeft = Math.min(value, 20); },
  });
  left.scrollTop = 100;
  left.scrollLeft = 80;
  left.dispatch("scroll");
  assert.equal(right.scrollTop, 100);
  assert.equal(right.scrollLeft, 20);
  right.dispatch("scroll");
  assert.equal(left.scrollLeft, 80);

  right.scrollTop = 30;
  right.scrollLeft = 10;
  right.dispatch("scroll");
  assert.equal(left.scrollTop, 30);
  assert.equal(left.scrollLeft, 10);
  left.dispatch("scroll");
  assert.equal(right.scrollTop, 30);
});

test("Perf samples annotate matching binary instructions without changing the diff", async () => {
  const assembly = [
    ".type _ZL6BM_Foov, @function", "  ret", ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
    ".type _ZL6BM_Barv, @function", "  ret", ".size _ZL6BM_Barv, .-_ZL6BM_Barv",
  ].join("\n");
  const { getElementById, result, codeHighlights, editorWrapper } = await setup([
    { name: "BM_Foo", cpu_time: 10 },
    { name: "BM_Bar", cpu_time: 20 },
  ], null, assembly);
  result.perf_disassembly = [
    "0000000000001000 <_ZL6BM_Foov>:",
    "/tmp/main.cpp:4",
    "  1000:\tpush   %rbp",
    "/tmp/main.cpp:5",
    "  1001:\tmov    $0x1,%eax",
    "  1006:\tret",
    "0000000000002000 <_ZL6BM_Barv>:",
    "/tmp/main.cpp:6",
    "  2000:\tpush   %rbp",
    "  2001:\tmov    $0x2,%eax",
    "  2004:\txor    %ecx,%ecx",
    "  2006:\tret",
  ].join("\n");
  result.perf_annotation = [
    " Percent | Source code & Disassembly of bench",
    "  1.25 :  00001000: push %rbp",
    " 98.75 :  1001: mov $0x1,%eax",
    " 75.00 :  2000: push %rbp",
    " 25.00 :  2001: mov $0x2,%eax",
    "  0.00 :  2004: xor %ecx,%ecx",
    "  0.00 :  2006: ret",
  ].join("\n");
  await getElementById("run-quick").click();

  const [left, right] = getElementById("assembly-diff").children;
  assert.equal(left.children[1].className, undefined);
  assert.equal(right.children[1].className, undefined);
  assert.equal(left.children[1].children[0].textContent, "1.25%");
  assert.equal(right.children[1].children[0].textContent, "75.00%");
  assert.equal(left.children[2].className, "diff-removed");
  assert.equal(right.children[2].className, "diff-added");
  assert.equal(left.children[2].children[0].textContent, "98.75%");
  assert.equal(right.children[2].children[0].textContent, "25.00%");
  assert.equal(left.children[3].className, "diff-gap");
  assert.equal(right.children[3].children[0].textContent, "0.00%");
  assert.equal(left.children[4].children[0].textContent, "—");
  assert.equal(right.children[4].children[0].textContent, "0.00%");

  editorWrapper.dispatch("mousemove", { clientX: 0, clientY: 2, target: { closest: () => true } });
  assert.equal(left.children[1].classList.contains("assembly-related-highlight"), true);
  assert.equal(right.children[1].classList.contains("assembly-related-highlight"), false);
  editorWrapper.dispatch("mouseleave");

  left.children[1].dispatch("mouseenter");
  assert.equal(codeHighlights[0][0], "add");
  assert.equal(codeHighlights[0][1], 2);

  getElementById("assembly-right").value = "BM_Foo";
  getElementById("assembly-right").onchange();
  const same = getElementById("assembly-diff").children;
  assert.equal(same[1].children[2].children[0].textContent, "98.75%");
  assert.equal(same[1].children[2].className, undefined);
});

test("Missing perf disassembly or samples retains compiler assembly and reports the reason", async () => {
  const assembly = [
    ".type _ZL6BM_Foov, @function", "  ret", ".size _ZL6BM_Foov, .-_ZL6BM_Foov",
    ".type _ZL6BM_Barv, @function", "  ret", ".size _ZL6BM_Barv, .-_ZL6BM_Barv",
  ].join("\n");
  for (const [disassembly, annotation, warning] of [
    ["1000 <_ZL6BM_Foov>:\n 1000: ret", " 10.00 : 1000: ret", /disassembly not found.*BM_Bar/],
    ["1000 <_ZL6BM_Foov>:\n 1000: ret\n2000 <_ZL6BM_Barv>:\n 2000: ret", "unrelated", /No perf instruction samples/],
  ]) {
    const { getElementById, result } = await setup([
      { name: "BM_Foo", cpu_time: 10 }, { name: "BM_Bar", cpu_time: 20 },
    ], null, assembly);
    result.perf_disassembly = disassembly;
    result.perf_annotation = annotation;
    await getElementById("run-quick").click();
    assert.match(getElementById("assembly-message").textContent, warning);
    assert.match(getElementById("assembly-diff").children[0].children[1].textContent, /\.type/);
  }
});

test("Perf errors do not display a disassembly dump above the assembly", async () => {
  const { getElementById, result } = await setup();
  result.profile_error = ` Percent | Source code & Disassembly of bench\n${"  0.00 : 408cb0: sub $0x68,%rsp\n".repeat(300)}`;
  await getElementById("run-quick").click();

  const message = getElementById("assembly-message").textContent;
  assert.match(message, /Perf profiling unavailable/);
  assert.ok(message.length < 400);
  assert.doesNotMatch(message, /408cb0/);
});
