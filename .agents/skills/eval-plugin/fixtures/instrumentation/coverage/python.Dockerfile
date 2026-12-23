# The Python service, run for a few steps under coverage.py.
FROM python:3-slim-trixie AS run
RUN pip install --no-cache-dir antithesis coverage
COPY worker.py /app/
RUN mkdir -p /out && ITERATIONS=3 ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl coverage run --data-file=/tmp/cov /app/worker.py \
 && coverage lcov --data-file=/tmp/cov -o /out/lcov.info

FROM scratch
COPY --from=run /out /
