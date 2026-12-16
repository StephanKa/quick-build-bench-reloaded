const { spawn, spawnSync } = require("node:child_process");
const { once } = require("node:events");
const { mkdtempSync, rmSync, statSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const { createInterface } = require("node:readline");

const root = resolve(__dirname, "..");
const outputDirectory = resolve(root, process.argv[2] || join("doc", "images"));
const filenames = [
  "presentation-quick-bench.png",
  "presentation-build-bench.png",
  "presentation-assembly.png",
  "presentation-perf-statistics.png",
];

const main = async () => {
  require.resolve("playwright");
  const python = spawnSync("uv", ["run", "--no-sync", "python", "-c", "import sys; print(sys.executable)"], {
    cwd: root,
    encoding: "utf8",
  });
  if (python.error) throw python.error;
  if (python.status !== 0) throw new Error(`Cannot resolve the project Python. Run uv sync --dev first.\n${python.stderr}`);

  const dataDirectory = mkdtempSync(join(tmpdir(), "quickbench-screenshots-"));
  const server = spawn(python.stdout.trim(), ["-u", "-c", [
    "from quickbench import create_app",
    "from werkzeug.serving import make_server",
    "server = make_server('127.0.0.1', 0, create_app(), threaded=True)",
    "print(f'QB_SCREENSHOT_URL=http://127.0.0.1:{server.server_port}', flush=True)",
    "server.serve_forever()",
  ].join("\n")], {
    cwd: root,
    env: { ...process.env, QB_DATA_DIR: dataDirectory, QB_ADMIN_TOKEN: "" },
    stdio: ["ignore", "pipe", "inherit"],
  });
  const serverClosed = new Promise((accept) => server.once("close", accept));
  let tests;
  const stopChildren = () => {
    tests?.kill();
    server.kill();
  };
  process.on("exit", stopChildren);
  const interrupted = () => {
    process.exitCode = 130;
    stopChildren();
  };
  process.on("SIGINT", interrupted);
  process.on("SIGTERM", interrupted);
  const lines = createInterface({ input: server.stdout });
  try {
    const baseURL = await new Promise((accept, reject) => {
      const timeout = setTimeout(() => {
        cleanup();
        reject(new Error("Flask did not start within 30 seconds."));
      }, 30000);
      const cleanup = () => {
        clearTimeout(timeout);
        server.off("exit", onExit);
        server.off("error", onError);
        lines.off("line", onLine);
      };
      const onExit = (code) => {
        cleanup();
        reject(new Error(`Flask exited before becoming ready (code ${code}).`));
      };
      const onError = (error) => { cleanup(); reject(error); };
      const onLine = (line) => {
        if (!line.startsWith("QB_SCREENSHOT_URL=")) return;
        cleanup();
        accept(line.slice("QB_SCREENSHOT_URL=".length));
      };
      server.once("exit", onExit);
      server.once("error", onError);
      lines.on("line", onLine);
    });
    const response = await fetch(`${baseURL}/health`, { signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw new Error(`Flask health check failed: HTTP ${response.status}`);
    tests = spawn(process.execPath, ["--test", join(root, "tests", "test_browser_smoke.js")], {
      cwd: root,
      env: { ...process.env, QB_BASE_URL: baseURL, QB_PRESENTATION_SCREENSHOTS: outputDirectory },
      stdio: "inherit",
    });
    const [code] = await once(tests, "exit");
    if (code !== 0) throw new Error(`Screenshot browser tests failed (code ${code}).`);
    for (const filename of filenames) {
      const path = join(outputDirectory, filename);
      if (!statSync(path).size) throw new Error(`Screenshot is empty: ${path}`);
      console.log(`Generated ${path}`);
    }
  } finally {
    lines.close();
    server.kill();
    await serverClosed;
    process.off("exit", stopChildren);
    process.off("SIGINT", interrupted);
    process.off("SIGTERM", interrupted);
    rmSync(dataDirectory, { recursive: true, force: true });
  }
};

if (process.argv.includes("--help")) {
  console.log("Usage: node scripts/generate_screenshots.js [output-directory]");
  console.log("Requires uv sync --dev, the optional playwright npm package, and Playwright Chromium.");
  console.log("Starts a temporary local Flask server, runs mocked browser tests, and saves four PNGs.");
} else {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
