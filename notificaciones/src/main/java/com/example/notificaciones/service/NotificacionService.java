package com.example.notificaciones.service;
import com.example.notificaciones.model.Notificacion;
import com.example.notificaciones.repository.NotificacionRepository;
import org.springframework.stereotype.Service;
import java.util.List;
@Service
public class NotificacionService {
    private final NotificacionRepository repository;
    public NotificacionService(NotificacionRepository repository) { this.repository=repository; }
    public List<Notificacion> buscar(long id) { return repository.buscarPorCita(id); }
}
