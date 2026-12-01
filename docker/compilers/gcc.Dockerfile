ARG GCC_VERSION=14
FROM gcc:${GCC_VERSION}
ARG GCC_VERSION
LABEL org.quickbench.family="gcc" org.quickbench.version="${GCC_VERSION}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates cmake git linux-perf time \
    && rm -rf /var/lib/apt/lists/*

ARG BENCHMARK_VERSION=1.9.4
RUN git clone --depth 1 --branch v${BENCHMARK_VERSION} https://github.com/google/benchmark.git /tmp/benchmark \
    && cmake -S /tmp/benchmark -B /tmp/benchmark/build \
      -DCMAKE_BUILD_TYPE=Release -DBENCHMARK_ENABLE_TESTING=OFF \
      -DCMAKE_CXX_COMPILER=g++ \
    && cmake --build /tmp/benchmark/build --parallel \
    && cmake --install /tmp/benchmark/build \
    && rm -rf /tmp/benchmark

RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin builder
COPY docker/commands/about-me /usr/local/bin/about-me
RUN chmod 0555 /usr/local/bin/about-me
USER builder
WORKDIR /tmp
