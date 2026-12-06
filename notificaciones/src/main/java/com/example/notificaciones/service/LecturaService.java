package com.example.notificaciones.service;
import com.example.notificaciones.model.Lectura;
import com.example.notificaciones.repository.LecturaRepository;
import java.time.Instant;
import java.util.Optional;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
@Service
public class LecturaService {
    private final LecturaRepository repository;
    private final NotificacionService notificaciones;
    public LecturaService(LecturaRepository repository,NotificacionService notificaciones) {
        this.repository=repository; this.notificaciones=notificaciones;
    }
    public Lectura marcar(long id) {
        if(id<=0 || notificaciones.buscar(id).isEmpty())
            throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Notificación inexistente");
        return repository.findById(id).orElseGet(() -> repository.save(
            new Lectura(id,Instant.now().truncatedTo(java.time.temporal.ChronoUnit.MICROS))));
    }
    public Optional<Lectura> consultar(long id) { return repository.findById(id); }
    public void eliminar(long id) { repository.deleteById(id); }
}
