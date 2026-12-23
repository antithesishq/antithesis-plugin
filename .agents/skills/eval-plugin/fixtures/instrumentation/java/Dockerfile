# Java. SDK=1 puts the SDK, and its dependency com.antithesis:ffi, on the classpath; audit
# leaves both off, so the program runs without the SDK until it's instrumented, and then the
# instrumented bytecode crashes at startup with NoClassDefFoundError.
FROM maven:3-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml JavaService.java ./
RUN mvn -q package dependency:copy-dependencies -DoutputDirectory=target/lib

FROM eclipse-temurin:21-jre
ARG SDK=1
COPY --from=build /src/target/java-service.jar /app/java-service.jar
COPY --from=build /src/target/lib/ /opt/lib/
RUN mkdir -p /opt/antithesis && ln -s /app /opt/antithesis/catalog \
 && if [ "$SDK" != 1 ]; then rm /opt/lib/sdk-*.jar /opt/lib/ffi-*.jar; fi \
 && printf '#!/bin/sh\nexec java -cp "/app/java-service.jar:/opt/lib/*" JavaService\n' > /usr/local/bin/java-service \
 && chmod 755 /usr/local/bin/java-service
CMD ["/usr/local/bin/java-service"]
