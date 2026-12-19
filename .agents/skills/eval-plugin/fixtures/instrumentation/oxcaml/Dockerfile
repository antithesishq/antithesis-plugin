# OxCaml, with the Antithesis SDK, compiled with -gated-trace-pc-guard and linked with the C++
# SDK's instrumentation header. No OxCaml release has the flag yet, so build the compiler from main.
FROM ocaml/opam:debian-13 AS build
ARG SDK_TAG
ARG CPP_SDK_TAG
ARG OXCAML_REF=main
RUN sudo apt-get update -qq && sudo apt-get install -y -qq autoconf rsync >/dev/null
RUN opam update -q && opam switch create ox --empty --repos ox=git+https://github.com/oxcaml/opam-repository.git,default
ENV OPAMSWITCH=ox
RUN opam pin add -y oxcaml-compiler "git+https://github.com/oxcaml/oxcaml.git#$OXCAML_REF"
# No dune release builds on main, so take a dune built by the stock compiler.
RUN opam install -y --switch 5.5 dune && opam install -y --fake dune && cp ~/.opam/5.5/bin/dune "$(opam var bin)/dune" \
 && test -n "$SDK_TAG" && opam pin add -y antithesis https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG
WORKDIR /src
COPY --chown=opam . .
RUN test -n "$CPP_SDK_TAG" \
 && curl -sfLo antithesis_instrumentation.h https://raw.githubusercontent.com/antithesishq/antithesis-sdk-cpp/$CPP_SDK_TAG/antithesis_instrumentation.h \
 && opam exec -- dune build --release ./main.exe \
 && sudo mkdir -p /out /symbols && sudo cp _build/default/main.exe /out/oxcaml-service && sudo cp /out/oxcaml-service /symbols/

FROM debian:trixie-slim
COPY --from=build /out/ /usr/local/bin/
COPY --from=build /symbols /symbols
