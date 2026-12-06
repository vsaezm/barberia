FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /src
COPY .mvn .mvn
COPY mvnw ./
COPY notificaciones/pom.xml pom.xml
RUN chmod +x mvnw && ./mvnw -B -DskipTests dependency:go-offline
COPY notificaciones/src src
RUN ./mvnw -B -DskipTests package
FROM eclipse-temurin:17-jre-jammy
RUN groupadd -r -g 10001 app && useradd -r -u 10001 -g app app && apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/notificaciones-0.0.1-SNAPSHOT.jar app.jar
USER 10001:10001
EXPOSE 8081
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=65"
HEALTHCHECK --interval=20s --timeout=5s --start-period=90s --retries=3 CMD curl -fsS http://localhost:8081/actuator/health || exit 1
ENTRYPOINT ["java","-jar","/app/app.jar"]
