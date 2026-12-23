# The Java service, run for a few steps with the JaCoCo agent.
FROM maven:3-eclipse-temurin-21 AS run
WORKDIR /src
COPY pom.xml JavaService.java ./
RUN mvn -q package dependency:copy-dependencies -DoutputDirectory=target/lib \
 && mvn -q dependency:copy -Dartifact=org.jacoco:org.jacoco.agent:RELEASE:jar:runtime -Dmdep.stripVersion=true -DoutputDirectory=/jacoco \
 && mvn -q dependency:copy -Dartifact=org.jacoco:org.jacoco.cli:RELEASE:jar:nodeps -Dmdep.stripVersion=true -DoutputDirectory=/jacoco
RUN mkdir -p /out && ITERATIONS=3 ANTITHESIS_SDK_LOCAL_OUTPUT=/out/sdk.jsonl \
      java -javaagent:/jacoco/org.jacoco.agent-runtime.jar=destfile=/tmp/jacoco.exec -cp "target/java-service.jar:target/lib/*" JavaService \
 && java -jar /jacoco/org.jacoco.cli-nodeps.jar report /tmp/jacoco.exec --classfiles target/classes --sourcefiles . --xml /out/jacoco.xml

FROM scratch
COPY --from=run /out /
