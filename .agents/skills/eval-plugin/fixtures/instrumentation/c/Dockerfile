# C, unoptimized, with the instrumentation header from the C++ SDK and the coverage flags.
FROM debian:trixie AS build
ARG SDK_TAG
RUN apt-get update -qq && apt-get install -y -qq clang binutils curl ca-certificates >/dev/null
WORKDIR /src
RUN test -n "$SDK_TAG" \
 && curl -sfLo antithesis_instrumentation.h https://raw.githubusercontent.com/antithesishq/antithesis-sdk-cpp/$SDK_TAG/antithesis_instrumentation.h
COPY main.c .
RUN mkdir -p /out /symbols \
 && clang -O0 -g -fsanitize-coverage=trace-pc-guard,pc-table -Wl,--build-id main.c -o /out/c-service -ldl \
 && cp /out/c-service /symbols/

FROM debian:trixie-slim
COPY --from=build /out/ /usr/local/bin/
COPY --from=build /symbols /symbols
