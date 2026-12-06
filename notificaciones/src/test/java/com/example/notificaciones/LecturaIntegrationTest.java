package com.example.notificaciones;

import com.example.notificaciones.model.Notificacion;
import com.example.notificaciones.repository.NotificacionRepository;
import com.example.notificaciones.repository.LecturaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import java.util.List;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class LecturaIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired LecturaRepository lecturas;
    @MockitoBean NotificacionRepository notificaciones;

    @Test void lecturaPersistidaIdempotenteYEliminable() throws Exception {
        when(notificaciones.buscarPorCita(41)).thenReturn(List.of(
            new Notificacion("evento-41",41,"PROCESADA","2026-12-06")));
        mvc.perform(put("/api/notificaciones/41/lectura")).andExpect(status().isOk());
        var fecha = lecturas.findById(41L).orElseThrow().getLeidaEn();
        mvc.perform(put("/api/notificaciones/41/lectura")).andExpect(status().isOk());
        assertEquals(fecha,lecturas.findById(41L).orElseThrow().getLeidaEn());
        mvc.perform(get("/api/notificaciones/41/lectura"))
            .andExpect(status().isOk()).andExpect(jsonPath("$.citaId").value(41));
        mvc.perform(delete("/api/notificaciones/41/lectura")).andExpect(status().isNoContent());
        assertFalse(lecturas.existsById(41L));
        mvc.perform(get("/api/notificaciones/41/lectura")).andExpect(status().isNotFound());
    }

    @Test void noMarcaNotificacionesInexistentes() throws Exception {
        when(notificaciones.buscarPorCita(42)).thenReturn(List.of());
        mvc.perform(put("/api/notificaciones/42/lectura")).andExpect(status().isNotFound());
        assertFalse(lecturas.existsById(42L));
    }
}
