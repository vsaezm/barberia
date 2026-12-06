package com.example.api_barberia.events;

import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Se ejecuta en la misma transacción que crea la cita. */
@Component
@Profile({"cloud", "docker-local"})
public class OutboxRecorder {
    private final JdbcTemplate jdbc;
    public OutboxRecorder(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @EventListener
    public void registrar(CitaCreada event) {
        jdbc.update("INSERT INTO outbox(event_id,cita_id) VALUES (?,?)", UUID.randomUUID(), event.citaId());
    }
}
