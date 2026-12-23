# OCaml, with the Antithesis SDK. The stock compiler has no coverage instrumentation, so it reports none.
FROM ocaml/opam:debian-13 AS build
ARG SDK_TAG
RUN test -n "$SDK_TAG" && for p in antithesis ppx_antithesis; do \
      opam pin add -yn $p https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG; done \
 && opam install -y dune antithesis ppx_antithesis
WORKDIR /src
COPY --chown=opam . .
RUN opam exec -- dune build --release ./main.exe && sudo mkdir -p /out && sudo cp _build/default/main.exe /out/ocaml-service

FROM debian:trixie-slim
COPY --from=build /out/ /usr/local/bin/
