# The OCaml service, built with bisect_ppx and run for a few steps. ppx_antithesis needs
# ppxlib 0.36 or later, which no bisect_ppx release supports yet: take aantron/bisect_ppx#448.
FROM ocaml/opam:debian-13 AS run
ARG SDK_TAG
RUN test -n "$SDK_TAG" && for p in antithesis ppx_antithesis; do \
      opam pin add -yn $p https://github.com/antithesishq/antithesis-sdk-ocaml.git#$SDK_TAG; done \
 && opam pin add -yn bisect_ppx https://github.com/patricoferris/bisect_ppx.git#7061d643ff492b0045796357ee6917ded21fb1f0 \
 && opam install -y dune antithesis ppx_antithesis bisect_ppx
WORKDIR /src
COPY --chown=opam . .
RUN sudo install -d -o opam /out && mkdir -p /tmp/bisect && opam exec -- dune build --instrument-with bisect_ppx ./main.exe \
 && ITERATIONS=3 BISECT_FILE=/tmp/bisect/run ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl ./_build/default/main.exe \
 && opam exec -- bisect-ppx-report cobertura --coverage-path=/tmp/bisect /out/cobertura.xml

FROM scratch
COPY --from=run /out /
