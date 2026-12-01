(() => {
  const tokenInput = document.getElementById("admin-token");
  tokenInput.value = sessionStorage.getItem("qb-admin-token") || "";
  const output = document.getElementById("admin-output");
  const imageList = document.getElementById("image-list");
  const headers = () => ({ "X-Admin-Token": tokenInput.value });
  const render = (compilers) => {
    imageList.replaceChildren();
    for (const compiler of compilers) {
      const row = document.createElement("div");
      row.className = "image-item";
      const name = document.createElement("span");
      name.textContent = `${compiler.name} · ${compiler.available ? "installed" : "missing"}`;
      const actions = document.createElement("span");
      const button = document.createElement("button");
      button.className = "secondary";
      button.textContent = compiler.available ? "Remove" : "Build";
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          const response = await fetch(
            `/api/admin/images/${encodeURIComponent(compiler.name)}`,
            {
              method: compiler.available ? "DELETE" : "POST",
              headers: headers(),
            },
          );
          const data = await response.json();
          if (!response.ok) throw new Error(data.error || "Image operation failed");
          const result = data.job_id
            ? await qb.pollJob(data.job_id, (progress) => { output.textContent = progress; })
            : data;
          output.textContent = result.log || `${compiler.name} ${compiler.available ? "removed" : "built"}.`;
          await load();
        } catch (error) {
          qb.notice(error.message, true);
        } finally {
          button.disabled = false;
        }
      });
      actions.append(button);
      row.append(name, actions);
      imageList.append(row);
    }
  };
  const load = async () => {
    sessionStorage.setItem("qb-admin-token", tokenInput.value);
    try {
      const data = await qb.api("/api/admin/images", { headers: headers() });
      render(data.compilers);
    } catch (error) {
      qb.notice(error.message, true);
    }
  };
  document.getElementById("load-images").addEventListener("click", load);
})();
