# The OCaml service, built with bisect_ppx_ng and run for a few steps. ppx_antithesis needs
# ppxlib 0.36 or later, which bisect_ppx_ng supports and bisect_ppx doesn't.
FROM ocaml/opam:debian-13 AS run
ARG SDK_TAG
RUN test -n "$SDK_TAG" && for p in antithesis ppx_antithesis; do \
      opam pin add -yn $p https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG; done \
 && opam install -y dune antithesis ppx_antithesis bisect_ppx_ng
WORKDIR /src
COPY --chown=opam . .
RUN sudo install -d -o opam /out && mkdir -p /tmp/bisect && opam exec -- dune build --instrument-with bisect_ppx_ng ./main.exe \
 && ITERATIONS=3 BISECT_FILE=/tmp/bisect/run ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl ./_build/default/main.exe \
 && opam exec -- bisect-ppx-report cobertura --coverage-path=/tmp/bisect /out/cobertura.xml

FROM scratch
COPY --from=run /out /
