package com.example.api_barberia;

import com.example.api_barberia.events.CitaCreada;
import com.example.api_barberia.events.OutboxPublisher;
import com.example.api_barberia.events.OutboxRecorder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import software.amazon.awssdk.services.sqs.SqsClient;
import software.amazon.awssdk.services.sqs.model.SendMessageRequest;
import java.util.function.Consumer;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

class OutboxTest {
    JdbcTemplate jdbc;
    SqsClient sqs;
    OutboxPublisher publisher;
    OutboxRecorder recorder;
    TransactionTemplate transaction;

    @BeforeEach void setup() {
        var ds = new DriverManagerDataSource("jdbc:h2:mem:outbox;DB_CLOSE_DELAY=-1", "sa", "");
        jdbc = new JdbcTemplate(ds);
        jdbc.execute("DROP TABLE IF EXISTS outbox");
        jdbc.execute("CREATE TABLE outbox(event_id UUID PRIMARY KEY,cita_id BIGINT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)");
        sqs = mock(SqsClient.class);
        publisher = new OutboxPublisher(jdbc,sqs,"https://example.invalid/queue");
        recorder = new OutboxRecorder(jdbc);
        transaction = new TransactionTemplate(new DataSourceTransactionManager(ds));
    }

    @Test void registraYPublicaElEventoAntesDeBorrarlo() {
        recorder.registrar(new CitaCreada(12L));
        doAnswer(invocation -> {
            Consumer<SendMessageRequest.Builder> configure = invocation.getArgument(0);
            var request = SendMessageRequest.builder();
            configure.accept(request);
            assertTrue(request.build().messageBody().contains("\"citaId\":12"));
            assertEquals(1, cantidad());
            return null;
        }).when(sqs).sendMessage(any(Consumer.class));
        transaction.executeWithoutResult(s -> publisher.enviar());
        assertEquals(0,cantidad());
        verify(sqs).sendMessage(any(Consumer.class));
    }

    @Test void falloDeSqsConservaEventoParaReintento() {
        recorder.registrar(new CitaCreada(13L));
        doThrow(new IllegalStateException("SQS no disponible")).when(sqs).sendMessage(any(Consumer.class));
        assertThrows(IllegalStateException.class, () -> transaction.executeWithoutResult(s -> publisher.enviar()));
        assertEquals(1,cantidad());
        reset(sqs);
        transaction.executeWithoutResult(s -> publisher.enviar());
        assertEquals(0,cantidad());
    }

    @Test void rollbackNoDejaEventoHuerfano() {
        transaction.executeWithoutResult(s -> {
            recorder.registrar(new CitaCreada(14L));
            s.setRollbackOnly();
        });
        assertEquals(0,cantidad());
    }

    int cantidad() { return jdbc.queryForObject("SELECT count(*) FROM outbox",Integer.class); }
}
