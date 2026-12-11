const assert = require("node:assert/strict");
const { test } = require("node:test");
const { chromium } = require("playwright");

const baseURL = process.env.QB_BASE_URL || "http://127.0.0.1:4000";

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
            { name: "BM_BrowserSmoke", cpu_time: 12, cpu_time_samples: [11, 12, 13], real_time: 12 },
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
    sample_count: 1,
    share_token: "binary-smoke-token",
    compilers: [
      { compiler: "gcc-14", seconds: 1, preprocess_seconds: 0.1, object_size_bytes: 100, peak_memory_kb: 10, link_seconds: 0.1, executable_size_bytes: 100, compile_samples_seconds: [1], compile_min_seconds: 1, compile_max_seconds: 1, compile_stdev_seconds: 0, link_samples_seconds: [0.1], peak_memory_samples_kb: [10], binary_breakdown: breakdown(20) },
      { compiler: "clang-19", seconds: 1, preprocess_seconds: 0.1, object_size_bytes: 104, peak_memory_kb: 10, link_seconds: 0.1, executable_size_bytes: 104, compile_samples_seconds: [1], compile_min_seconds: 1, compile_max_seconds: 1, compile_stdev_seconds: 0, link_samples_seconds: [0.1], peak_memory_samples_kb: [10], binary_breakdown: breakdown(24) },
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
