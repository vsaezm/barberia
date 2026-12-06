package com.example.notificaciones.controller;
import com.example.notificaciones.model.Lectura;
import com.example.notificaciones.service.LecturaService;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.ResponseEntity;
@RestController
@RequestMapping("/api/notificaciones/{citaId}/lectura")
public class LecturaController {
    private final LecturaService service;
    public LecturaController(LecturaService service) { this.service=service; }
    @PutMapping public Lectura marcar(@PathVariable long citaId) { return service.marcar(citaId); }
    @GetMapping public ResponseEntity<Lectura> consultar(@PathVariable long citaId) {
        return ResponseEntity.of(service.consultar(citaId));
    }
    @DeleteMapping public ResponseEntity<Void> eliminar(@PathVariable long citaId) {
        service.eliminar(citaId); return ResponseEntity.noContent().build();
    }
}
