package com.example.notificaciones;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.context.ApplicationContext;
import com.example.notificaciones.repository.NotificacionRepository;
import com.example.notificaciones.service.LecturaService;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties={
    "spring.config.name=phase08-test",
    "spring.datasource.url=jdbc:h2:mem:phase08-notificaciones;DB_CLOSE_DELAY=-1",
    "spring.datasource.username=sa", "spring.datasource.password=",
    "spring.jpa.hibernate.ddl-auto=create-drop", "spring.flyway.enabled=false"
})
@ActiveProfiles("docker-local")
class LocalProfileTest {
    @Autowired ApplicationContext context;
    @Autowired NotificacionRepository notificaciones;
    @Autowired LecturaService lecturas;

    @Test void fixtureExplicitaYLecturaJpaSinClienteAws() {
        assertTrue(context.getBeansOfType(DynamoDbClient.class).isEmpty());
        assertEquals("FIXTURE_LOCAL",notificaciones.buscarPorCita(1).get(0).estado());
        assertTrue(notificaciones.buscarPorCita(999).isEmpty());
        var primera = lecturas.marcar(1);
        assertEquals(primera.getLeidaEn(), lecturas.marcar(1).getLeidaEn());
        assertTrue(lecturas.consultar(1).isPresent());
        lecturas.eliminar(1);
        assertTrue(lecturas.consultar(1).isEmpty());
    }
}
