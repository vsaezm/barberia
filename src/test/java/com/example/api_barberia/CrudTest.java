package com.example.api_barberia;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@SpringBootTest
@AutoConfigureMockMvc
class CrudTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Test void rechazaTextoQueExcedeLaColumna() throws Exception {
        var body=mapper.createObjectNode().put("nombre","x".repeat(256)).put("telefono","12345678");
        mvc.perform(post("/api/barberos").contentType(MediaType.APPLICATION_JSON).content(body.toString()))
            .andExpect(status().isBadRequest());
        mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON)
            .content(mapper.createObjectNode().put("nombreCliente","x".repeat(256)).toString()))
            .andExpect(status().isBadRequest());
    }

    @Test void eliminaCitasEnCascadaEIgnoraIdDelCliente() throws Exception {
        var barber=mvc.perform(post("/api/barberos").contentType(MediaType.APPLICATION_JSON)
            .content("{\"id\":99999,\"nombre\":\"Cascada\",\"telefono\":\"12345678\"}"))
            .andExpect(status().isCreated()).andReturn();
        long id=mapper.readTree(barber.getResponse().getContentAsString()).get("id").asLong();
        org.junit.jupiter.api.Assertions.assertNotEquals(99999,id);
        var cita=mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON).content("""
            {"nombreCliente":"Cascada","servicio":"Corte","fechaHora":"2026-12-20T15:30:00","precio":12000,"barbero":{"id":%d}}
            """.formatted(id))).andExpect(status().isCreated()).andReturn();
        long cid=mapper.readTree(cita.getResponse().getContentAsString()).get("id").asLong();
        mvc.perform(delete("/api/barberos/"+id)).andExpect(status().isNoContent());
        mvc.perform(get("/api/citas/"+cid)).andExpect(status().isNotFound());
    }

    @Test void rechazaRelacionInexistenteYJsonInvalido() throws Exception {
        mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON).content("""
            {"nombreCliente":"Demo","servicio":"Corte","fechaHora":"2026-12-20T15:30:00","precio":12000,"barbero":{"id":999999}}
            """)).andExpect(status().isBadRequest());
        mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON).content("{invalid"))
            .andExpect(status().isBadRequest());
    }
    @Test void crudYValidacion() throws Exception {
        var barber=mvc.perform(post("/api/barberos").contentType(MediaType.APPLICATION_JSON)
            .content("{\"nombre\":\"Demo\",\"telefono\":\"12345678\"}"))
            .andExpect(status().isCreated()).andReturn();
        long id=mapper.readTree(barber.getResponse().getContentAsString()).get("id").asLong();
        String cita="""
            {"nombreCliente":"Demo","servicio":"Corte","fechaHora":"2026-12-20T15:30:00","precio":12000,"barbero":{"id":%d}}
            """.formatted(id);
        var created=mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON).content(cita))
            .andExpect(status().isCreated()).andReturn();
        long cid=mapper.readTree(created.getResponse().getContentAsString()).get("id").asLong();
        mvc.perform(get("/api/citas/"+cid)).andExpect(status().isOk()).andExpect(jsonPath("$.barbero.id").value(id));
        mvc.perform(put("/api/citas/"+cid).contentType(MediaType.APPLICATION_JSON).content(cita.replace("12000","13000")))
            .andExpect(status().isOk()).andExpect(jsonPath("$.precio").value(13000));
        mvc.perform(post("/api/citas").contentType(MediaType.APPLICATION_JSON).content(cita.replace("12000","0")))
            .andExpect(status().isBadRequest());
        mvc.perform(delete("/api/citas/"+cid)).andExpect(status().isNoContent());
        mvc.perform(get("/api/citas/"+cid)).andExpect(status().isNotFound());
        mvc.perform(delete("/api/barberos/"+id)).andExpect(status().isNoContent());
    }
}
