# The Rust service, built with LLVM source coverage and run for a few steps.
FROM rust:1-trixie AS run
RUN rustup component add llvm-tools-preview
WORKDIR /src
COPY . .
RUN RUSTFLAGS="-Cinstrument-coverage -Cllvm-args=-runtime-counter-relocation" cargo build --release \
      --config 'build.target = "x86_64-unknown-linux-gnu"' --config 'profile.release.debug = true' --config 'profile.release.opt-level = 0'
RUN set -e; B=target/x86_64-unknown-linux-gnu/release/rust-service; T=$(rustc --print sysroot)/lib/rustlib/x86_64-unknown-linux-gnu/bin; \
    mkdir -p /out; ITERATIONS=3 LLVM_PROFILE_FILE=/tmp/prof/%c%m.profraw ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl $B; \
    $T/llvm-profdata merge -o /tmp/all.profdata /tmp/prof/*.profraw; \
    $T/llvm-cov export -format=lcov -instr-profile=/tmp/all.profdata $B > /out/lcov.info

FROM scratch
COPY --from=run /out /
