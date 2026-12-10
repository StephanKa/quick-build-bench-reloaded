(() => {
  const make = (tag, className = "", text = "") => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };
  const formatBytes = (value) => `${Number(value || 0).toLocaleString()} B`;
  const deltaText = (value, baseline) => {
    if (baseline == null) return "—";
    const delta = Number(value || 0) - Number(baseline || 0);
    return `${delta > 0 ? "+" : ""}${delta.toLocaleString()} B`;
  };
  const direction = (left, right, key) => {
    if (key === "address") return Number.parseInt(left[key], 16) - Number.parseInt(right[key], 16);
    if (key === "flags") return flagsText(left.flags).localeCompare(flagsText(right.flags));
    if (["name", "category", "kind"].includes(key)) return String(left[key]).localeCompare(String(right[key]));
    return Number(left[key] || 0) - Number(right[key] || 0);
  };
  const flagsText = (flags) => ["alloc", "exec", "write"].filter((key) => flags?.[key]).map((key) => ({ alloc: "A", exec: "X", write: "W" })[key]).join("") || "—";

  const renderBinaryBreakdown = (root, compilers) => {
    root.replaceChildren();
    const entries = Array.isArray(compilers) ? compilers : [];
    if (!entries.some((entry) => entry.binary_breakdown)) {
      root.append(make("p", "muted", "Binary breakdown is not available for this saved build."));
      return;
    }

    const controls = make("div", "binary-controls");
    const artifactLabel = make("label", "", "Binary");
    const artifactSelect = make("select");
    artifactSelect.add(new Option("Object file", "object"));
    artifactSelect.add(new Option("Executable", "executable"));
    artifactLabel.append(artifactSelect);
    const baselineLabel = make("label", "", "Compare against");
    const baselineSelect = make("select");
    for (const entry of entries) baselineSelect.add(new Option(entry.compiler, entry.compiler));
    baselineLabel.append(baselineSelect);
    const sectionLabel = make("label", "", "Filter sections");
    const sectionFilter = make("input");
    sectionFilter.type = "search";
    sectionFilter.placeholder = "e.g. .text";
    sectionLabel.append(sectionFilter);
    const symbolLabel = make("label", "", "Filter symbols");
    const symbolFilter = make("input");
    symbolFilter.type = "search";
    symbolFilter.placeholder = "Function or object name";
    symbolLabel.append(symbolFilter);
    controls.append(artifactLabel, baselineLabel, sectionLabel, symbolLabel);
    const content = make("div", "binary-compiler-list");
    root.append(controls, content);

    let sectionSort = { key: "size_bytes", sign: -1 };
    let symbolSort = { key: "size_bytes", sign: -1 };
    const headers = [
      ["name", "Section"],
      ["address", "Address"],
      ["size_bytes", "Size"],
      ["size_percent", "% of sections"],
      ["flags", "Flags"],
      ["category", "Category"],
      ["delta", "Δ vs baseline"],
    ];
    const symbolHeaders = [
      ["name", "Symbol"],
      ["kind", "Kind"],
      ["size_bytes", "Size"],
      ["address", "Address"],
      ["delta", "Δ vs baseline"],
    ];

    const render = () => {
      content.replaceChildren();
      const artifactName = artifactSelect.value;
      const baseline = entries.find((entry) => entry.compiler === baselineSelect.value);
      const baselineArtifact = baseline?.binary_breakdown?.[artifactName];
      const baselineSections = new Map((baselineArtifact?.sections || []).map((section) => [section.name, section.size_bytes]));
      const baselineSymbols = new Map();
      for (const section of baselineArtifact?.sections || []) {
        for (const symbol of section.symbols || []) {
          if (!baselineSymbols.has(symbol.name) || baselineSymbols.get(symbol.name) < symbol.size_bytes) {
            baselineSymbols.set(symbol.name, symbol.size_bytes);
          }
        }
      }
      for (const entry of entries) {
        const artifact = entry.binary_breakdown?.[artifactName];
        const card = make("article", "binary-compiler");
        card.append(make("h4", "", entry.compiler));
        if (!artifact || !Array.isArray(artifact.sections)) {
          card.append(make("p", "muted", "Binary breakdown is unavailable."));
          content.append(card);
          continue;
        }
        const fileSize = Number(artifact.file_size_bytes ?? artifact.total_size_bytes);
        card.append(make("p", "muted", `Section total: ${formatBytes(artifact.total_size_bytes)} · file ${formatBytes(fileSize)}`));
        const bar = make("div", "binary-size-bar");
        const colorByCategory = { code: "code", rodata: "rodata", data: "data", bss: "bss", debug: "debug", other: "other" };
        for (const section of artifact.sections) {
          if (!section.size_bytes) continue;
          const segment = make("span", `binary-size-segment ${colorByCategory[section.category] || "other"}`);
          segment.style.width = `${(section.size_bytes / Math.max(artifact.total_size_bytes, 1)) * 100}%`;
          segment.title = `${section.name}: ${formatBytes(section.size_bytes)}`;
          bar.append(segment);
        }
        bar.setAttribute("role", "img");
        bar.setAttribute("aria-label", `${entry.compiler} ${artifactName} section sizes`);
        card.append(bar);
        const tableWrap = make("div", "binary-table-wrap");
        const table = make("table", "binary-table");
        const thead = make("thead");
        const headerRow = make("tr");
        for (const [key, title] of headers) {
          const cell = make("th");
          const button = make("button", "binary-sort", title);
          button.type = "button";
          button.addEventListener("click", () => {
            const nextKey = key === "delta" ? "size_bytes" : key;
            sectionSort = { key: nextKey, sign: sectionSort.key === nextKey ? -sectionSort.sign : (nextKey === "size_bytes" ? -1 : 1) };
            render();
          });
          cell.append(button);
          headerRow.append(cell);
        }
        thead.append(headerRow);
        const tbody = make("tbody");
        const sectionQuery = sectionFilter.value.trim().toLocaleLowerCase();
        const symbolQuery = symbolFilter.value.trim().toLocaleLowerCase();
        const sections = artifact.sections
          .filter((section) => !sectionQuery || section.name.toLocaleLowerCase().includes(sectionQuery))
          .sort((left, right) => sectionSort.sign * direction(left, right, sectionSort.key));
        for (const section of sections) {
          const row = make("tr");
          const nameCell = make("td");
          const details = make("details", "binary-section-details");
          const summary = make("summary", "", section.name);
          details.append(summary);
          const symbolWrap = make("div", "binary-symbol-wrap");
          const symbols = (section.symbols || [])
            .filter((symbol) => !symbolQuery || symbol.name.toLocaleLowerCase().includes(symbolQuery))
            .slice()
            .sort((left, right) => symbolSort.sign * direction(left, right, symbolSort.key));
          if (symbols.length) {
            const symbolTable = make("table", "binary-table binary-symbol-table");
            const symbolHead = make("thead");
            const symbolHeadRow = make("tr");
            for (const [key, title] of symbolHeaders) {
              const cell = make("th");
              const button = make("button", "binary-sort", title);
              button.type = "button";
              button.addEventListener("click", () => {
                const nextKey = key === "delta" ? "size_bytes" : key;
                symbolSort = { key: nextKey, sign: symbolSort.key === nextKey ? -symbolSort.sign : (nextKey === "size_bytes" ? -1 : 1) };
                render();
              });
              cell.append(button);
              symbolHeadRow.append(cell);
            }
            symbolHead.append(symbolHeadRow);
            const symbolBody = make("tbody");
            for (const symbol of symbols) {
              const symbolRow = make("tr");
              const cells = [
                symbol.name,
                symbol.kind,
                formatBytes(symbol.size_bytes),
                symbol.address,
                deltaText(symbol.size_bytes, baselineSymbols.get(symbol.name)),
              ];
              for (const value of cells) symbolRow.append(make("td", "", value));
              symbolBody.append(symbolRow);
            }
            symbolTable.append(symbolHead, symbolBody);
            symbolWrap.append(symbolTable);
          } else {
            symbolWrap.append(make("p", "muted", section.symbols_omitted ? "No symbols match the filter." : "No function or data symbols in this section."));
          }
          if (section.symbols_omitted) {
            symbolWrap.append(make("p", "muted binary-omitted", `${section.symbols_omitted} symbols omitted · ${formatBytes(section.omitted_bytes)} omitted`));
          }
          details.append(symbolWrap);
          nameCell.append(details);
          row.append(nameCell);
          row.append(make("td", "binary-address", section.address));
          row.append(make("td", "binary-number", formatBytes(section.size_bytes)));
          row.append(make("td", "binary-number", `${Number(section.size_percent || 0).toFixed(1)}%`));
          row.append(make("td", "binary-flags", flagsText(section.flags)));
          row.append(make("td", "", section.category));
          row.append(make("td", "binary-number", deltaText(section.size_bytes, baselineSections.get(section.name))));
          tbody.append(row);
        }
        table.append(thead, tbody);
        tableWrap.append(table);
        card.append(tableWrap);
        if (artifact.symbol_count === 0) card.append(make("p", "muted", "No symbols found; this binary may be stripped."));
        content.append(card);
      }
    };

    for (const control of [artifactSelect, baselineSelect]) control.addEventListener("change", render);
    sectionFilter.addEventListener("input", render);
    symbolFilter.addEventListener("input", render);
    render();
  };

  window.qb.renderBinaryBreakdown = renderBinaryBreakdown;
})();
