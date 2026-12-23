# The driver and the orders service, built with Go's coverage and run for a few steps.
FROM golang:1-trixie AS run
WORKDIR /src
RUN go install github.com/antithesishq/antithesis-sdk-go/tools/antithesis-go-toolexec@latest
COPY . .
RUN go mod init shop && go get github.com/antithesishq/antithesis-sdk-go@latest && go mod tidy
RUN mkdir -p /symbols /out/cov && for p in driver orders; do \
      ANTITHESIS_SKIP_COVERAGE=true go build -toolexec=antithesis-go-toolexec -cover -covermode=atomic -coverpkg=./... -o /usr/local/bin/$p ./cmd/$p \
      && ITERATIONS=3 GOCOVERDIR=/out/cov ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk-$p.jsonl $p || exit 1; done \
 && go tool covdata textfmt -i=/out/cov -o /out/go-cover.txt && rm -r /out/cov

FROM scratch
COPY --from=run /out /
