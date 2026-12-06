package com.example.notificaciones.repository;
import com.example.notificaciones.model.Notificacion;
import java.util.List;
public interface NotificacionRepository {
    List<Notificacion> buscarPorCita(long citaId);
}
