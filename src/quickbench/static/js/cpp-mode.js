(() => {
  const words = (value) => new Set(value.split(/\s+/));
  const keywords = words(
    "alignas alignof char8_t char16_t char32_t co_await co_return co_yield concept consteval " +
      "constinit const_cast decltype explicit export friend inline mutable noexcept nullptr " +
      "requires static_assert thread_local typename using virtual",
  );
  const types = words(
    "std::array std::atomic std::deque std::exception_ptr std::filesystem::path " +
      "std::function std::initializer_list std::map std::optional std::pair std::set " +
      "std::shared_ptr std::span std::string std::string_view std::tuple std::unique_ptr " +
      "std::unordered_map std::unordered_set std::variant std::vector benchmark::State",
  );
  const functions = words(
    "std::accumulate std::all_of std::any_of std::copy std::count std::find std::for_each " +
      "std::make_shared std::make_unique std::max std::min std::move std::none_of " +
      "std::remove_if std::sort std::transform std::unique benchmark::DoNotOptimize " +
      "benchmark::ClobberMemory",
  );
  const namespaces = words("std benchmark");
  const benchmarkMacros = /^BENCHMARK(?:_[A-Z][A-Z0-9_]*)?$/;
  CodeMirror.defineMode("quickbench-cpp", (config) => {
    const cpp = CodeMirror.getMode(config, "text/x-c++src");
    return {
      ...cpp,
      token(stream, state) {
        const start = stream.pos;
        const style = cpp.token(stream, state);
        const token = stream.string.slice(start, stream.pos);
        if (!token || /(?:comment|string|meta)/.test(style || "")) return style;
        if (keywords.has(token)) return "keyword";
        if (types.has(token)) return "type";
        if (namespaces.has(token)) return "qualifier";
        if (benchmarkMacros.test(token)) return "meta";
        if (functions.has(token) && stream.match(/\s*\(/, false)) return "builtin";
        if (/^(?:std|benchmark)::/.test(token)) return "qualifier";
        return style;
      },
    };
  });
})();
