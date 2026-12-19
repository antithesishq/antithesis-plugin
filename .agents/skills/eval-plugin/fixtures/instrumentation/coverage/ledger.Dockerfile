# The ledger, built with Go's coverage and run for a few steps.
FROM golang:1-trixie AS run
WORKDIR /src
COPY . .
RUN go mod init ledger && go get github.com/antithesishq/antithesis-sdk-go@v0.9.0-default-no-op && go mod tidy
RUN mkdir -p /out/cov && go build -tags enable_antithesis_sdk -cover -covermode=atomic -o /usr/local/bin/ledger . \
 && ITERATIONS=3 GOCOVERDIR=/out/cov ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl ledger \
 && go tool covdata textfmt -i=/out/cov -o /out/go-cover.txt && rm -r /out/cov

FROM scratch
COPY --from=run /out /
