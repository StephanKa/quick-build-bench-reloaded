const assert = require("node:assert/strict");
const { mkdtempSync, rmSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const { spawnSync } = require("node:child_process");
const { test } = require("node:test");

test("commit-msg hook enforces the subject format", (t) => {
  const repo = mkdtempSync(join(tmpdir(), "quickbench-hook-"));
  t.after(() => rmSync(repo, { recursive: true, force: true }));

  const git = (...args) => spawnSync("git", args, { cwd: repo, encoding: "utf8" });
  const init = git("init", "-q");
  assert.equal(init.status, 0, init.stderr);
  const hooks = join(__dirname, "..", ".githooks");

  const cases = [
    ["(feat) abc", true],
    ["(doc) a", true],
    ["(bugfix) b", true],
    ["(CI) a", true],
    ["(feat) subject\n\nBody and trailers are allowed.", true],
    ["feat: abc", false],
    ["(fix) abc", false],
    ["(ci) abc", false],
    ["(feat)abc", false],
    ["(feat) ", false],
    ["(feat) \n\nA body is not a subject.", false],
    ["Merge branch 'main'", false],
  ];

  for (const [message, valid] of cases) {
    const result = git(
      "-c", `core.hooksPath=${hooks}`,
      "-c", "user.name=Hook Test",
      "-c", "user.email=hook-test@example.invalid",
      "-c", "commit.gpgsign=false",
      "commit", "--allow-empty", "--cleanup=verbatim", "-m", message,
    );
    assert.equal(result.status === 0, valid, `${JSON.stringify(message)}: ${result.stderr}`);
    if (!valid) assert.match(result.stderr, /Invalid commit message/);
  }
});
