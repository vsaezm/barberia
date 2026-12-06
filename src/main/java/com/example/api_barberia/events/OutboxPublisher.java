package com.example.api_barberia.events;

import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.event.EventListener;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.sqs.SqsClient;
import software.amazon.awssdk.core.client.config.ClientOverrideConfiguration;
import java.time.Duration;

@Configuration
@Profile("cloud")
@EnableScheduling
class AwsConfig {
    @Bean(destroyMethod="close")
    SqsClient sqs(@Value("${barberia.aws-region}") String region) {
        return SqsClient.builder().region(Region.of(region))
            .overrideConfiguration(ClientOverrideConfiguration.builder()
                .apiCallTimeout(Duration.ofSeconds(10)).build()).build();
    }
}

@Component
@Profile("cloud")
public class OutboxPublisher {
    private final JdbcTemplate jdbc;
    private final SqsClient sqs;
    private final String queue;
    public OutboxPublisher(JdbcTemplate jdbc, SqsClient sqs,
                           @Value("${barberia.queue-url}") String queue) {
        this.jdbc = jdbc; this.sqs = sqs; this.queue = queue;
    }

    @EventListener
    public void registrar(CitaCreada event) {
        jdbc.update("INSERT INTO outbox(event_id,cita_id) VALUES (?,?)",
                    UUID.randomUUID(), event.citaId());
    }

    record Pendiente(UUID id, long citaId) {}

    @Scheduled(fixedDelay=2000)
    @Transactional
    public void enviar() {
        var rows = jdbc.query("""
            SELECT event_id,cita_id FROM outbox
            ORDER BY created_at LIMIT 10 FOR UPDATE SKIP LOCKED
            """, (rs,n) -> new Pendiente(rs.getObject(1,UUID.class),rs.getLong(2)));
        for (var row : rows) {
            String body = """
                {"eventId":"%s","citaId":%d,"tipo":"CITA_CREADA"}
                """.formatted(row.id(),row.citaId());
            sqs.sendMessage(r -> r.queueUrl(queue).messageBody(body));
            jdbc.update("DELETE FROM outbox WHERE event_id=?",row.id());
        }
    }
}
