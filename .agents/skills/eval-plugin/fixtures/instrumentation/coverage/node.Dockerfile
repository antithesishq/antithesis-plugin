# The Node service, run for a few steps under c8.
FROM node:22-slim AS run
WORKDIR /app
COPY package.json worker.js ./
RUN npm install --no-audit --no-fund && npm install -g --no-audit --no-fund c8
RUN mkdir -p /out && ITERATIONS=3 ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl c8 --reporter=lcov --reports-dir=/out node worker.js

FROM scratch
COPY --from=run /out /
