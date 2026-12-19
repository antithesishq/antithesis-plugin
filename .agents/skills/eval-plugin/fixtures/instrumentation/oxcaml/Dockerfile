# OxCaml, with the Antithesis SDK, compiled with -gated-trace-pc-guard and linked with the C++
# SDK's instrumentation header. No OxCaml release has the flag yet, so build the compiler from a commit of main.
FROM ocaml/opam:debian-13 AS build
ARG SDK_TAG
ARG CPP_SDK_TAG
# The main commit the fixture last passed with: main can break the build at any commit.
ARG OXCAML_REF=be591dd6c99b9788abc543309f41f1a9de833d40
RUN sudo apt-get update -qq && sudo apt-get install -y -qq autoconf rsync >/dev/null
# The image's own switch, named after its OCaml version, which builds the dune.
RUN opam switch show > ~/stock-switch && opam update -q && opam switch create ox --empty --repos ox=git+https://github.com/oxcaml/opam-repository.git,default
ENV OPAMSWITCH=ox
RUN opam pin add -y oxcaml-compiler "git+https://github.com/oxcaml/oxcaml.git#$OXCAML_REF"
# No dune release builds on main, so take a dune built by the stock compiler.
RUN stock=$(cat ~/stock-switch) && opam install -y --switch "$stock" dune && opam install -y --fake dune \
 && cp "$(opam var --switch "$stock" bin)/dune" "$(opam var bin)/dune" \
 && test -n "$SDK_TAG" && opam pin add -y antithesis https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG
WORKDIR /src
COPY --chown=opam . .
RUN test -n "$CPP_SDK_TAG" \
 && curl -sfLo antithesis_instrumentation.h https://raw.githubusercontent.com/antithesishq/antithesis-sdk-cpp/$CPP_SDK_TAG/antithesis_instrumentation.h \
 && opam exec -- dune build --release ./notify.exe \
 && sudo mkdir -p /out /symbols && sudo cp _build/default/notify.exe /out/oxcaml-service && sudo cp /out/oxcaml-service /symbols/

FROM debian:trixie-slim
COPY --from=build /out/ /usr/local/bin/
COPY --from=build /symbols /symbols
