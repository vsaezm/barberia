package com.example.notificaciones.repository;

import com.example.notificaciones.model.Notificacion;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Repository;

/** Fixture de integración local. No representa un evento recibido desde AWS. */
@Repository
@Profile("docker-local")
public class LocalNotificacionRepository implements NotificacionRepository {
    @Override
    public List<Notificacion> buscarPorCita(long citaId) {
        return citaId == 1 ? List.of(new Notificacion(
            "fixture-phase08", 1, "FIXTURE_LOCAL", "2026-12-06T00:00:00Z")) : List.of();
    }
}
