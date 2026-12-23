# The .NET service, run for a few steps under coverlet.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS run
RUN dotnet tool install -g coverlet.console
WORKDIR /src
COPY . .
RUN dotnet build -c Release -o /app
RUN mkdir -p /out && ITERATIONS=3 ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl \
      /root/.dotnet/tools/coverlet /app --target dotnet --targetargs /app/DotnetService.dll --format lcov --output /out/lcov.info

FROM scratch
COPY --from=run /out /
