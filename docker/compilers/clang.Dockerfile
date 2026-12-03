FROM ubuntu:24.04
ARG LLVM_VERSION=19
ARG BENCHMARK_VERSION=1.9.4
LABEL org.quickbench.family="clang" org.quickbench.version="${LLVM_VERSION}"
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential ca-certificates cmake curl git gnupg     lsb-release linux-tools-generic time \
        && ln -s "$(ls /usr/lib/linux-tools/*/perf | head -n 1)" /usr/local/bin/perf \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://apt.llvm.org/llvm-snapshot.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/llvm.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/llvm.gpg] https://apt.llvm.org/noble/ llvm-toolchain-noble-${LLVM_VERSION} main" \
       > /etc/apt/sources.list.d/llvm.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
       clang-${LLVM_VERSION} lld-${LLVM_VERSION} libc++-${LLVM_VERSION}-dev \
       libc++abi-${LLVM_VERSION}-dev \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 --branch v${BENCHMARK_VERSION} https://github.com/google/benchmark.git /tmp/benchmark \
    && cmake -S /tmp/benchmark -B /tmp/benchmark/build \
      -DCMAKE_BUILD_TYPE=Release -DBENCHMARK_ENABLE_TESTING=OFF \
      -DCMAKE_CXX_COMPILER=clang++-${LLVM_VERSION} \
      -DCMAKE_CXX_FLAGS="-Wno-c2y-extensions" \
    && cmake --build /tmp/benchmark/build --parallel \
    && cmake --install /tmp/benchmark/build \
    && cmake -S /tmp/benchmark -B /tmp/benchmark/build-libcxx \
      -DCMAKE_BUILD_TYPE=Release -DBENCHMARK_ENABLE_TESTING=OFF \
      -DCMAKE_CXX_COMPILER=clang++-${LLVM_VERSION} \
      -DCMAKE_CXX_FLAGS="-stdlib=libc++ -Wno-c2y-extensions" -DCMAKE_INSTALL_PREFIX=/opt/libcxx \
    && cmake --build /tmp/benchmark/build-libcxx --parallel \
    && cmake --install /tmp/benchmark/build-libcxx \
    && rm -rf /tmp/benchmark

RUN userdel --remove ubuntu \
    && useradd --create-home --uid 1000 --shell /usr/sbin/nologin builder
COPY docker/commands/about-me /usr/local/bin/about-me
RUN chmod 0555 /usr/local/bin/about-me
USER builder
WORKDIR /tmp
