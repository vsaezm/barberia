package com.example.api_barberia;

import com.example.api_barberia.model.Barbero;
import com.example.api_barberia.model.Cita;
import com.example.api_barberia.service.CitaService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.context.ApplicationContext;
import software.amazon.awssdk.services.sqs.SqsClient;
import java.time.LocalDateTime;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties={
    "spring.config.name=phase08-test",
    "spring.datasource.url=jdbc:h2:mem:phase08-api;DB_CLOSE_DELAY=-1",
    "spring.datasource.username=sa", "spring.datasource.password=",
    "spring.jpa.hibernate.ddl-auto=create-drop", "spring.flyway.enabled=false",
    "spring.jpa.defer-datasource-initialization=true"
})
@ActiveProfiles("docker-local")
class LocalOutboxIntegrationTest {
    @Autowired JdbcTemplate jdbc;
    @Autowired CitaService citas;
    @Autowired TransactionTemplate transaction;
    @Autowired ApplicationContext context;

    @BeforeEach void schema() {
        jdbc.execute("CREATE TABLE IF NOT EXISTS outbox(event_id UUID PRIMARY KEY,cita_id BIGINT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)");
        jdbc.update("DELETE FROM outbox");
    }

    Cita cita() {
        var barbero = new Barbero(); barbero.setId(1L);
        var cita = new Cita(); cita.setBarbero(barbero); cita.setNombreCliente("Fase08");
        cita.setServicio("Corte"); cita.setPrecio(12000); cita.setFechaHora(LocalDateTime.of(2026,12,20,10,0));
        return cita;
    }

    @Test void eventoRegistradoSinClienteAws() {
        assertTrue(context.getBeansOfType(SqsClient.class).isEmpty());
        var guardada = citas.crear(cita());
        assertEquals(1, jdbc.queryForObject("SELECT count(*) FROM outbox WHERE cita_id=?",Integer.class,guardada.getId()));
    }

    @Test void citaYEventoSeReviertenJuntos() {
        long antes = jdbc.queryForObject("SELECT count(*) FROM citas",Long.class);
        transaction.executeWithoutResult(status -> {
            citas.crear(cita());
            assertEquals(1,jdbc.queryForObject("SELECT count(*) FROM outbox",Integer.class));
            status.setRollbackOnly();
        });
        assertEquals(antes,jdbc.queryForObject("SELECT count(*) FROM citas",Long.class));
        assertEquals(0,jdbc.queryForObject("SELECT count(*) FROM outbox",Integer.class));
    }
}
