# The OxCaml service, built with -gated-trace-pc-guard and linked with compiler-rt's coverage
# runtime, as OxCaml's own sancov test does, and run for a few steps. bisect_ppx_ng needs ppxlib,
# which doesn't build on OxCaml's main branch.
FROM ocaml/opam:debian-13 AS run
ARG SDK_TAG
ARG OXCAML_REF=main
RUN sudo apt-get update -qq && sudo apt-get install -y -qq autoconf rsync clang llvm libclang-rt-dev >/dev/null
RUN opam update -q && opam switch create ox --empty --repos ox=git+https://github.com/oxcaml/opam-repository.git,default
ENV OPAMSWITCH=ox
RUN opam pin add -y oxcaml-compiler "git+https://github.com/oxcaml/oxcaml.git#$OXCAML_REF"
# No dune release builds on main, so take a dune built by the stock compiler.
RUN opam install -y --switch 5.5 dune && opam install -y --fake dune && cp ~/.opam/5.5/bin/dune "$(opam var bin)/dune" \
 && test -n "$SDK_TAG" && opam pin add -y antithesis https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG
WORKDIR /src
COPY --chown=opam . .
RUN sudo install -d -o opam /out && mkdir -p /tmp/cov && opam exec -- dune build --profile coverage ./main.exe \
 && ITERATIONS=3 UBSAN_OPTIONS=coverage=1:coverage_dir=/tmp/cov ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl ./_build/default/main.exe \
 && "$(llvm-config --bindir)/sancov" -symbolize ./_build/default/main.exe /tmp/cov/*.sancov > /out/sancov.json

FROM scratch
COPY --from=run /out /
