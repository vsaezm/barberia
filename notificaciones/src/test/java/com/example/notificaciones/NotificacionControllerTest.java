package com.example.notificaciones;
import com.example.notificaciones.controller.NotificacionController;
import com.example.notificaciones.service.NotificacionService;
import com.example.notificaciones.model.Notificacion;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import java.util.List;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
class NotificacionControllerTest {
    @Test void consulta() throws Exception {
        var service=mock(NotificacionService.class);
        when(service.buscar(1)).thenReturn(List.of(new Notificacion("demo",1,"PROCESADA","2026-12-05")));
        var mvc=MockMvcBuilders.standaloneSetup(new NotificacionController(service)).build();
        mvc.perform(get("/api/notificaciones/1")).andExpect(status().isOk()).andExpect(jsonPath("$[0].estado").value("PROCESADA"));
        mvc.perform(get("/api/notificaciones/0")).andExpect(status().isBadRequest());
    }
}
