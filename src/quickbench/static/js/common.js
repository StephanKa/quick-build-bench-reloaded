(() => {
  const toggle = document.getElementById("theme-toggle");
  toggle?.addEventListener("click", () => {
    const root = document.documentElement;
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = next;
    localStorage.setItem("qb-theme", next);
    window.dispatchEvent(new Event("qb-theme-change"));
  });

  const notice = (message, isError = false) => {
    const node = document.getElementById("message");
    if (!node) return;
    node.textContent = message;
    node.classList.toggle("error", isError);
    node.classList.add("show");
    window.setTimeout(() => node.classList.remove("show"), 4200);
  };
  const api = async (path, options = {}) => {
    const response = await fetch(path, {
      ...options,
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
    return data;
  };
  const pollJob = async (jobId, onProgress = () => {}) => {
    for (;;) {
      const data = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
      if (data.status === "done") return data.result;
      if (data.status === "error") throw new Error(data.error || "Job failed");
      if (data.progress) onProgress(data.progress);
      await new Promise((resolve) => window.setTimeout(resolve, 600));
    }
  };
  const setStatus = (text, state = "") => {
    const el = document.getElementById("docker-status");
    if (el) {
      el.textContent = text;
      el.className = `status-chip ${state}`;
    }
  };
  const renderBars = (node, values, labelKey, valueKey, formatter = (v) => `${v.toFixed(3)} ms`) => {
    node.replaceChildren();
    node.classList.remove("vertical-chart");
    const max = Math.max(...values.map((entry) => Number(entry[valueKey]) || 0), 0.000001);
    for (const entry of values) {
      const row = document.createElement("div");
      row.className = "bar-row";
      const label = document.createElement("span");
      label.className = "bar-label";
      label.textContent = entry[labelKey];
      const track = document.createElement("span");
      track.className = "bar-track";
      const fill = document.createElement("span");
      fill.className = "bar-fill";
      fill.style.display = "block";
      fill.style.width = `${Math.max(1, (Number(entry[valueKey]) / max) * 100)}%`;
      track.append(fill);
      const value = document.createElement("span");
      value.className = "bar-value";
      value.textContent = formatter(Number(entry[valueKey]) || 0);
      row.append(label, track, value);
      node.append(row);
    }
  };
  const renderVerticalBars = (node, values, labelKey, valueKey, formatter) => {
    node.replaceChildren();
    node.classList.add("vertical-chart");
    const max = Math.max(...values.map((entry) => Number(entry[valueKey])), 0.000001);
    values.forEach((entry, index) => {
      const column = document.createElement("div");
      column.className = "vertical-bar-column";
      const plot = document.createElement("div");
      plot.className = "vertical-bar-plot";
      const fill = document.createElement("div");
      fill.className = "vertical-bar-fill";
      fill.style.height = `${(Number(entry[valueKey]) / max) * 100}%`;
      fill.style.backgroundColor = `hsl(${(index * 137.508) % 360} 65% 48%)`;
      const value = document.createElement("span");
      value.className = "vertical-bar-value";
      value.textContent = formatter(Number(entry[valueKey]));
      fill.append(value);
      plot.append(fill);
      const label = document.createElement("span");
      label.className = "vertical-bar-label";
      label.textContent = entry[labelKey];
      column.append(plot, label);
      node.append(column);
    });
  };
  const renderComparison = (node, values) => {
    node.replaceChildren();
    node.classList.remove("vertical-chart");
    const max = Math.max(...values.flatMap((entry) => [entry.previous, entry.current]), 0.000001);
    for (const entry of values) {
      const row = document.createElement("div");
      row.className = "comparison-row";
      const name = document.createElement("span");
      name.className = "bar-label";
      name.textContent = entry.name;
      const series = document.createElement("div");
      series.className = "comparison-series";
      for (const [label, value] of [["previous", entry.previous], ["current", entry.current]]) {
        const line = document.createElement("div");
        const seriesLabel = document.createElement("span");
        seriesLabel.className = "muted";
        seriesLabel.textContent = label;
        const track = document.createElement("span");
        track.className = "bar-track";
        const fill = document.createElement("span");
        fill.className = "bar-fill";
        fill.style.display = "block";
        fill.style.width = `${Math.max(1, (value / max) * 100)}%`;
        if (label === "previous") fill.style.opacity = "0.45";
        track.append(fill);
        const valueLabel = document.createElement("span");
        valueLabel.className = "bar-value";
        valueLabel.textContent = `${value.toFixed(2)}×`;
        line.append(seriesLabel, track, valueLabel);
        series.append(line);
      }
      row.append(name, series);
      node.append(row);
    }
  };
  const renderMultiComparison = (node, values) => {
    node.replaceChildren();
    node.classList.remove("vertical-chart");
    const max = Math.max(...values.flatMap((entry) => entry.series.map((series) => series.value)), 0.000001);
    for (const entry of values) {
      const row = document.createElement("div");
      row.className = "comparison-row";
      const name = document.createElement("span");
      name.className = "bar-label";
      name.textContent = entry.name;
      const series = document.createElement("div");
      series.className = "comparison-series";
      entry.series.forEach((item, index) => {
        const line = document.createElement("div");
        const seriesLabel = document.createElement("span");
        seriesLabel.className = "muted";
        seriesLabel.textContent = item.label;
        const track = document.createElement("span");
        track.className = "bar-track";
        const fill = document.createElement("span");
        fill.className = "bar-fill";
        fill.style.display = "block";
        fill.style.width = `${Math.max(1, (item.value / max) * 100)}%`;
        if (index < entry.series.length - 1) fill.style.opacity = "0.45";
        track.append(fill);
        const valueLabel = document.createElement("span");
        valueLabel.className = "bar-value";
        const delta = item.change_percent === null ? "" : ` (${item.change_percent > 0 ? "+" : ""}${item.change_percent.toFixed(1)}% vs latest)`;
        valueLabel.textContent = `${item.value.toFixed(2)} ns${delta}`;
        line.append(seriesLabel, track, valueLabel);
        series.append(line);
      });
      row.append(name, series);
      node.append(row);
    }
  };
  const renderSpread = (node, values) => {
    node.replaceChildren();
    const max = Math.max(...values.flatMap((entry) => entry.cpu_time_samples || [entry.cpu_time_max || entry.cpu_time]), 0.000001);
    for (const entry of values) {
      const row = document.createElement("div");
      row.className = "spread-row";
      const name = document.createElement("span");
      name.className = "bar-label";
      name.textContent = entry.name;
      const track = document.createElement("span");
      track.className = "spread-track";
      const min = Number(entry.cpu_time_min ?? entry.cpu_time);
      const maxValue = Number(entry.cpu_time_max ?? entry.cpu_time);
      const range = document.createElement("span");
      range.className = "spread-range";
      range.style.left = `${(min / max) * 100}%`;
      range.style.width = `${Math.max(1, ((maxValue - min) / max) * 100)}%`;
      track.append(range);
      for (const sample of entry.cpu_time_samples || [entry.cpu_time]) {
        const point = document.createElement("span");
        point.className = "spread-point";
        point.style.left = `${(Number(sample) / max) * 100}%`;
        point.title = `${Number(sample).toFixed(2)} ns`;
        track.append(point);
      }
      const median = document.createElement("span");
      median.className = "spread-median";
      median.style.left = `${(Number(entry.cpu_time) / max) * 100}%`;
      median.title = `Median ${Number(entry.cpu_time).toFixed(2)} ns`;
      track.append(median);
      const value = document.createElement("span");
      value.className = "bar-value";
      value.textContent = `${Number(entry.cpu_time).toFixed(2)} ns`;
      row.append(name, track, value);
      node.append(row);
    }
  };
  window.qb = { api, pollJob, notice, setStatus, renderBars, renderVerticalBars, renderComparison, renderMultiComparison, renderSpread };
})();
