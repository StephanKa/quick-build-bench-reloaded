(() => {
  const root = document.getElementById("shared-run");
  const status = document.getElementById("shared-status");
  fetch(root.dataset.apiUrl)
    .then(async (response) => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Could not load this shared run.");
      return data;
    })
    .then((run) => {
      status.textContent = `${run.kind === "quick" ? "Quick Bench" : "Build Bench"} · ${new Date(run.created_at).toLocaleString()}`;
      document.getElementById("shared-details").textContent = JSON.stringify(run.options, null, 2);
      document.getElementById("shared-source").textContent = run.code;
      document.getElementById("shared-result").textContent = JSON.stringify(run.result, null, 2);
    })
    .catch((error) => { status.textContent = error.message; });
})();
