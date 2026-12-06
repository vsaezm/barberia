package com.example.notificaciones.controller;
import com.example.notificaciones.model.Notificacion;
import com.example.notificaciones.service.NotificacionService;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import java.util.List;
@RestController
@RequestMapping("/api/notificaciones")
public class NotificacionController {
    private final NotificacionService service;
    public NotificacionController(NotificacionService service) { this.service=service; }
    @GetMapping("/{citaId}")
    public List<Notificacion> buscar(@PathVariable long citaId) {
        if(citaId<=0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"ID inválido");
        return service.buscar(citaId);
    }
}
