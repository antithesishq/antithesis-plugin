# The C++ service, built with clang's source coverage and run for a few steps.
FROM debian:trixie AS run
ARG SDK_TAG
RUN apt-get update -qq && apt-get install -y -qq clang llvm curl ca-certificates >/dev/null
WORKDIR /src
RUN test -n "$SDK_TAG" && for f in antithesis_instrumentation.h antithesis_sdk.h; do \
      curl -sfLo $f https://raw.githubusercontent.com/antithesishq/antithesis-sdk-cpp/$SDK_TAG/$f; done
COPY main.cpp .
RUN set -e; clang++ -std=c++20 -O2 -g -fprofile-instr-generate -fcoverage-mapping -mllvm -runtime-counter-relocation main.cpp -o /usr/local/bin/service; \
    mkdir -p /out; ITERATIONS=3 LLVM_PROFILE_FILE=/tmp/prof/%c%m.profraw ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl service; \
    llvm-profdata merge -o /tmp/all.profdata /tmp/prof/*.profraw; \
    llvm-cov export -format=lcov -instr-profile=/tmp/all.profdata /usr/local/bin/service > /out/lcov.info

FROM scratch
COPY --from=run /out /
