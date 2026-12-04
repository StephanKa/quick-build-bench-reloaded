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
