const assert = require("node:assert/strict");
const { mkdirSync } = require("node:fs");
const { join, resolve } = require("node:path");
const { test } = require("node:test");
const { chromium } = require("playwright");

const baseURL = process.env.QB_BASE_URL || "http://127.0.0.1:4000";

const capturePresentationScreenshot = async (page, filename) => {
  const outputDirectory = process.env.QB_PRESENTATION_SCREENSHOTS;
  if (!outputDirectory) return;
  const resolvedDirectory = resolve(outputDirectory);
  mkdirSync(resolvedDirectory, { recursive: true });
  await page.setViewportSize({ width: 1600, height: 1200 });
  await page.waitForFunction(() => !document.getElementById("message").classList.contains("show"));
  await page.waitForFunction(() => getComputedStyle(document.getElementById("message")).opacity === "0");
  await page.screenshot({ path: join(resolvedDirectory, filename), fullPage: true });
};

test("browser can submit a benchmark and render its result", async (t) => {
  const browser = await chromium.launch({ headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const requests = [];

  await page.route("**/api/env", (route) =>
    route.fulfill({
      json: {
        docker_available: true,
        compilers: [{ name: "gcc-14", family: "gcc", version: "14", available: true, standards: ["c++17"], libraries: ["gnu"] }],
        cxx_standards: ["c++17"],
        optimizations: ["0", "1", "2", "3"],
      },
    }),
  );
  await page.route("**/api/runs?kind=quick", (route) => route.fulfill({ json: { runs: [] } }));
  await page.route("**/api/quick", async (route) => {
    requests.push({ url: route.request().url(), body: route.request().postDataJSON() });
    await route.fulfill({ status: 202, json: { job_id: "browser-smoke-job" } });
  });
  await page.route("**/api/jobs/browser-smoke-job", (route) =>
    route.fulfill({
      json: {
        status: "done",
        result: {
          compiler: "gcc-14",
          context: { host_name: "ci" },
          benchmarks: [
            { name: "BM_BrowserSmoke", cpu_time: 12, cpu_time_min: 11, cpu_time_max: 13, cpu_time_samples: [11, 12, 13], real_time: 12 },
            { name: "BM_BrowserSmokeAlt", cpu_time: 24, cpu_time_min: 22, cpu_time_max: 26, cpu_time_samples: [22, 24, 26], real_time: 24 },
            { name: "QuickBenchNoop", cpu_time: 2, cpu_time_samples: [2, 2, 2], real_time: 2 },
          ],
          sample_count: 3,
          share_token: "browser-smoke-token",
          run_id: "browser-smoke-run",
          stdout: "benchmark complete",
          reproducibility: { compiler: "gcc-14" },
        },
      },
    }),
  );

  await page.goto(baseURL);
  await page.getByRole("heading", { name: "Compare C++ performance" }).waitFor();
  await page.getByRole("button", { name: "Run benchmark" }).click();
  await page.locator("#chart").getByText("BM_BrowserSmoke", { exact: true }).waitFor();

  assert.equal(requests.length, 1);
  assert.equal(requests[0].body.compiler, "gcc-14");
  assert.match(requests[0].body.code, /BM_VectorPushBack/);
  assert.equal(await page.locator("#run-progress").evaluate((node) => node.classList.contains("hidden")), true);
  assert.equal(await page.locator("#share-run").getAttribute("href"), "/share/browser-smoke-token");
  await capturePresentationScreenshot(page, "presentation-quick-bench.png");
});

test("Build Bench renders binary sections, symbols, and compiler size deltas", async (t) => {
  const browser = await chromium.launch({ headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const breakdown = (textSize) => ({
    object: {
      total_size_bytes: textSize + 8,
      file_size_bytes: textSize + 32,
      symbol_count: 2,
      sections: [
        {
          name: ".text",
          address: "0x0000",
          size_bytes: textSize,
          size_percent: 25,
          flags: { alloc: true, exec: true, write: false },
          category: "code",
          symbols: [{ name: "calculate()", kind: "function", size_bytes: textSize, address: "0x0000" }],
          symbols_omitted: 0,
          omitted_bytes: 0,
        },
        {
          name: ".rodata",
          address: "0x1000",
          size_bytes: 8,
          size_percent: 10,
          flags: { alloc: true, exec: false, write: false },
          category: "rodata",
          symbols: [{ name: "constant_value", kind: "object", size_bytes: 8, address: "0x1000" }],
          symbols_omitted: 0,
          omitted_bytes: 0,
        },
      ],
    },
    executable: {
      total_size_bytes: textSize + 12,
      file_size_bytes: textSize + 48,
      symbol_count: 2,
      sections: [
        {
          name: ".text",
          address: "0x2000",
          size_bytes: textSize,
          size_percent: 20,
          flags: { alloc: true, exec: true, write: false },
          category: "code",
          symbols: [{ name: "calculate()", kind: "function", size_bytes: textSize, address: "0x2000" }],
          symbols_omitted: 0,
          omitted_bytes: 0,
        },
        {
          name: ".init_array",
          address: "0x3000",
          size_bytes: 12,
          size_percent: 5,
          flags: { alloc: true, exec: false, write: true },
          category: "data",
          symbols: [{ name: "init_entry", kind: "object", size_bytes: 8, address: "0x3000" }],
          symbols_omitted: 0,
          omitted_bytes: 0,
        },
      ],
    },
  });
  const buildRun = {
    sample_count: 3,
    share_token: "binary-smoke-token",
    compilers: [
      { compiler: "gcc-14", seconds: 0.025, preprocess_seconds: 0.003, object_size_bytes: 52, peak_memory_kb: 20480, link_seconds: 0.008, executable_size_bytes: 68, compile_samples_seconds: [0.026, 0.025, 0.024], compile_min_seconds: 0.024, compile_max_seconds: 0.026, compile_stdev_seconds: 0.0008, link_samples_seconds: [0.009, 0.008, 0.007], peak_memory_samples_kb: [20480, 20480, 20480], binary_breakdown: breakdown(20) },
      { compiler: "clang-19", seconds: 0.022, preprocess_seconds: 0.002, object_size_bytes: 56, peak_memory_kb: 21504, link_seconds: 0.007, executable_size_bytes: 72, compile_samples_seconds: [0.023, 0.022, 0.021], compile_min_seconds: 0.021, compile_max_seconds: 0.023, compile_stdev_seconds: 0.0008, link_samples_seconds: [0.008, 0.007, 0.006], peak_memory_samples_kb: [21504, 21504, 21504], binary_breakdown: breakdown(24) },
    ],
  };
  await page.route("**/api/env", (route) =>
    route.fulfill({
      json: {
        docker_available: true,
        compilers: [
          { name: "gcc-14", available: true, standards: ["c++20"] },
          { name: "clang-19", available: true, standards: ["c++20"] },
        ],
        cxx_standards: ["c++20"],
      },
    }),
  );
  await page.route("**/api/build", (route) => route.fulfill({ status: 202, json: { job_id: "binary-smoke-job" } }));
  await page.route("**/api/jobs/binary-smoke-job", (route) => route.fulfill({ json: { status: "done", result: buildRun } }));

  await page.goto(`${baseURL}/build`);
  await page.getByRole("button", { name: "Compare build times" }).click();
  await page.locator("#build-binary-breakdown").waitFor({ state: "visible" });
  await capturePresentationScreenshot(page, "presentation-build-bench.png");

  const firstCompiler = page.locator(".binary-compiler").first();
  const sectionRow = firstCompiler.locator(".binary-table-wrap > .binary-table tbody tr").filter({ hasText: ".text" });
  assert.equal(await sectionRow.locator(":scope > td").nth(6).textContent(), "0 B");
  await page.locator(".binary-controls select").nth(1).selectOption("clang-19");
  assert.equal(await sectionRow.locator(":scope > td").nth(6).textContent(), "-4 B");
  await firstCompiler.locator(".binary-section-details summary").filter({ hasText: ".text" }).click();
  await firstCompiler.getByText("calculate()", { exact: true }).waitFor();
  await page.locator(".binary-controls input").nth(0).fill(".rodata");
  assert.equal(await firstCompiler.locator(".binary-section-details summary").count(), 1);
  await page.locator(".binary-controls input").nth(0).fill("");
  await page.locator(".binary-controls select").nth(0).selectOption("executable");
  await firstCompiler.getByText(".init_array", { exact: true }).waitFor();
});

test("assembly source highlighting and perf instruction statistics are rendered", async (t) => {
  const browser = await chromium.launch({ headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 }, colorScheme: "light" });
  const source = [
    "static void BM_Add(benchmark::State& state) {",
    "  for (auto _ : state) {",
    "    benchmark::DoNotOptimize(40 + state.range(0));",
    "  }",
    "}",
    "BENCHMARK(BM_Add)->Arg(2);",
    "",
    "static void BM_Multiply(benchmark::State& state) {",
    "  for (auto _ : state) {",
    "    benchmark::DoNotOptimize(20 * state.range(0));",
    "  }",
    "}",
    "BENCHMARK(BM_Multiply)->Arg(2);",
  ].join("\n");
  const assembly = [
    '.file 1 "/tmp/main.cpp"',
    ".type BM_Add, @function",
    "BM_Add:",
    "  .loc 1 4 0",
    "  movq 8(%rbx), %rax",
    "  addq $40, %rax",
    "  ret",
    ".size BM_Add, .-BM_Add",
    ".type BM_Multiply, @function",
    "BM_Multiply:",
    "  .loc 1 11 0",
    "  movq 8(%rbx), %rax",
    "  imulq $20, %rax",
    "  ret",
    ".size BM_Multiply, .-BM_Multiply",
  ].join("\n");
  const result = {
    compiler: "gcc-14",
    context: { host_name: "simulated-test-host" },
    sample_count: 3,
    benchmarks: [
      { name: "BM_Add/2", cpu_time: 12, cpu_time_min: 11, cpu_time_max: 13, cpu_time_samples: [11, 12, 13] },
      { name: "BM_Multiply/2", cpu_time: 24, cpu_time_min: 22, cpu_time_max: 26, cpu_time_samples: [22, 24, 26] },
    ],
    assembly,
    share_token: "assembly-smoke-token",
    reproducibility: { compiler: "gcc-14", options: { standard: "c++17", optimization: "3", samples: 3 } },
  };
  const perf = {
    perf_disassembly: [
      "0000000000001000 <BM_Add>:",
      "/tmp/main.cpp:4",
      "  1000: movq 8(%rbx), %rax",
      "  1004: addq $40, %rax",
      "  1008: ret",
      "0000000000002000 <BM_Multiply>:",
      "/tmp/main.cpp:11",
      "  2000: movq 8(%rbx), %rax",
      "  2004: imulq $20, %rax",
      "  2008: ret",
    ].join("\n"),
    perf_annotation: [
      " Percent | Source code & Disassembly of bench",
      " 25.00 : 1000: movq 8(%rbx), %rax",
      " 75.00 : 1004: addq $40, %rax",
      "  0.00 : 1008: ret",
      " 10.00 : 2000: movq 8(%rbx), %rax",
      " 90.00 : 2004: imulq $20, %rax",
      "  0.00 : 2008: ret",
    ].join("\n"),
  };
  let profile = false;
  await page.route("**/api/env", (route) => route.fulfill({
    json: {
      docker_available: true,
      compilers: [{ name: "gcc-14", available: true, standards: ["c++17"], libraries: ["gnu"] }],
      cxx_standards: ["c++17"],
    },
  }));
  await page.route("**/api/runs?kind=quick", (route) => route.fulfill({ json: { runs: [] } }));
  await page.route("**/api/quick", (route) => {
    const submission = route.request().postDataJSON();
    assert.equal(submission.code, source);
    assert.equal(submission.options.assembly, true);
    profile = submission.options.profile;
    return route.fulfill({ status: 202, json: { job_id: "assembly-smoke-job" } });
  });
  await page.route("**/api/jobs/assembly-smoke-job", (route) => route.fulfill({
    json: { status: "done", result: profile ? { ...result, ...perf } : result },
  }));

  await page.goto(baseURL);
  await page.locator("#compiler option").waitFor({ state: "attached" });
  await page.locator("#code").evaluate((node, value) => node.nextElementSibling.CodeMirror.setValue(value), source);
  await page.locator("#include-assembly").check();
  await page.getByRole("button", { name: "Run benchmark" }).click();
  await page.locator("#chart").getByText("BM_Add/2", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Assembly", exact: true }).click();
  const addInstruction = page.locator(".assembly-pane").first().locator("code").filter({ hasText: "addq $40" });
  await addInstruction.hover();
  await page.locator(".CodeMirror-linebackground.assembly-source-highlight").waitFor();
  assert.match(await page.locator(".CodeMirror-code > div:has(.assembly-source-highlight)").textContent(), /40 \+ state\.range\(0\)/);
  assert.equal(await addInstruction.getAttribute("class"), "diff-removed");
  assert.equal(await page.locator(".assembly-pane .diff-added").filter({ hasText: "imulq $20" }).count(), 1);
  await capturePresentationScreenshot(page, "presentation-assembly.png");

  await page.locator("#include-profile").check();
  await page.getByRole("button", { name: "Run benchmark" }).click();
  await page.locator("#chart-view").waitFor({ state: "visible" });
  assert.equal(profile, true);
  await page.getByRole("button", { name: "Assembly", exact: true }).click();
  await page.locator(".assembly-metric").getByText("75.00%", { exact: true }).waitFor();
  assert.equal(await page.locator(".assembly-pane").last().getByText("90.00%", { exact: true }).count(), 1);
  assert.equal(await page.locator("#assembly-message").isVisible(), false);
  await page.locator(".assembly-pane").last().locator("code").filter({ hasText: "imulq $20" }).hover();
  await page.locator(".CodeMirror-linebackground.assembly-source-highlight").waitFor();
  assert.match(await page.locator(".CodeMirror-code > div:has(.assembly-source-highlight)").textContent(), /20 \* state\.range\(0\)/);
  await capturePresentationScreenshot(page, "presentation-perf-statistics.png");
});

test("shared Build Bench runs expose the interactive binary breakdown", async (t) => {
  const browser = await chromium.launch({ headless: true });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.route("**/api/shared/shared-binary-token", (route) =>
    route.fulfill({
      json: {
        kind: "build",
        created_at: "2026-12-10T00:00:00Z",
        options: { compilers: ["gcc-14"] },
        code: "int calculate() { return 42; }",
        result: {
          compilers: [
            {
              compiler: "gcc-14",
              binary_breakdown: {
                object: {
                  total_size_bytes: 4,
                  file_size_bytes: 8,
                  symbol_count: 1,
                  sections: [{
                    name: ".text",
                    address: "0x0",
                    size_bytes: 4,
                    size_percent: 50,
                    flags: { alloc: true, exec: true, write: false },
                    category: "code",
                    symbols: [{ name: "calculate()", kind: "function", size_bytes: 4, address: "0x0" }],
                    symbols_omitted: 0,
                    omitted_bytes: 0,
                  }],
                },
                executable: { total_size_bytes: 0, file_size_bytes: 0, symbol_count: 0, sections: [] },
              },
            },
          ],
        },
      },
    }),
  );

  await page.goto(`${baseURL}/share/shared-binary-token`);
  await page.locator("#shared-binary-breakdown").waitFor({ state: "visible" });
  await page.getByText(".text", { exact: true }).waitFor();
  await page.locator(".binary-section-details summary").click();
  await page.getByText("calculate()", { exact: true }).waitFor();
});
