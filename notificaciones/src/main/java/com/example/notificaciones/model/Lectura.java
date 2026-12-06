package com.example.notificaciones.model;
import jakarta.persistence.*;
import java.time.Instant;
@Entity
@Table(name="lecturas")
public class Lectura {
    @Id @Column(name="cita_id") private Long citaId;
    @Column(name="leida_en", nullable=false) private Instant leidaEn;
    protected Lectura() {}
    public Lectura(Long citaId, Instant leidaEn) { this.citaId=citaId; this.leidaEn=leidaEn; }
    public Long getCitaId() { return citaId; }
    public Instant getLeidaEn() { return leidaEn; }
}
