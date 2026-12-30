package es.anatomiadelfuego.historico;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:postgresql://localhost:${POSTGRES_PORT:5432}/fuego_pruebas",
        "spring.flyway.enabled=true"
})
@AutoConfigureMockMvc
@EnabledIfEnvironmentVariable(named = "POSTGRES_DB", matches = "fuego_pruebas")
@Transactional
class MunicipioPostgisTest {
    private static final String GRUPO = "00000000-0000-0000-0000-000000000001";

    @Autowired MockMvc api;
    @Autowired JdbcTemplate db;

    @BeforeEach
    void datos() {
        db.update("INSERT INTO lote_historico (huella,resumen,activo) VALUES ('prueba','{}',true)");
        db.update("""
            INSERT INTO municipio(codigo_ine,nombre,codigo_provincia,provincia,geometria,superficie_ha)
            SELECT c,c,left(c,2),left(c,2),ST_Multi(ST_MakeEnvelope(-6,40,-5,41,4326)),10
              FROM unnest(ARRAY['49001','37001','49002']) c
            """);
    }

    @Test
    void sinAsignacionPublicada() throws Exception {
        api.perform(get("/historico?provincia=49")).andExpect(status().isServiceUnavailable());
        api.perform(get("/municipios/49001/recurrencia")).andExpect(status().isServiceUnavailable());
        api.perform(get("/municipios/99999/recurrencia")).andExpect(status().isNotFound());
        api.perform(get("/municipios/49001/recurrencia?modelo=invalido")).andExpect(status().isBadRequest());
    }

    @Test
    void provinciaSecundariaYRecurrenciaEnMadrid() throws Exception {
        insertarGrupo();
        validar("confirmado");
        api.perform(get("/historico?provincia=49&estado=confirmado")).andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1)).andExpect(jsonPath("$[0].provincias[1]").value("49"));
        comprobarEstado("confirmado");
        api.perform(get("/historico?provincia=49&estado=probable")).andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
        api.perform(get("/historico?provincia=99")).andExpect(status().isBadRequest());
        api.perform(get("/municipios/49001/recurrencia")).andExpect(status().isOk())
                .andExpect(jsonPath("$.anios[12].anio").value(2024))
                .andExpect(jsonPath("$.anios[12].confirmados").value(1))
                .andExpect(jsonPath("$.aniosCompletos").value(13))
                .andExpect(jsonPath("$.aniosConActividad").value(1))
                .andExpect(jsonPath("$.anios[0].completo").value(false))
                .andExpect(jsonPath("$.anios[14].completo").value(false));
        api.perform(get("/municipios/49002/recurrencia")).andExpect(status().isOk())
                .andExpect(jsonPath("$.aniosConActividad").value(0));
    }

    @Test
    void sinValidacionActivaUsaElEstadoBase() throws Exception {
        insertarGrupo();
        validar("confirmado");
        db.update("UPDATE ejecucion_validacion SET activa=false WHERE modelo='original' AND serie='todos'");
        comprobarEstado("probable");
        api.perform(get("/historico?estado=confirmado")).andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void filtraPosiblesQuemas() throws Exception {
        insertarGrupo();
        validar("posible_quema");
        comprobarEstado("posible_quema");
        api.perform(get("/historico?estado=probable")).andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void excluyeDescartados() throws Exception {
        insertarGrupo();
        validar("descartado");
        for (String filtro : new String[]{"", "?provincia=49", "?estado=probable", "?estado=confirmado",
                "?estado=posible_quema"}) {
            api.perform(get("/historico" + filtro)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.length()").value(0));
        }
        api.perform(get("/historico/" + GRUPO)).andExpect(status().isNotFound());
    }

    private void comprobarEstado(String estado) throws Exception {
        for (String filtro : new String[]{"", "?estado=" + estado}) {
            api.perform(get("/historico" + filtro)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.length()").value(1))
                    .andExpect(jsonPath("$[0].estado").value(estado));
        }
        api.perform(get("/historico/" + GRUPO)).andExpect(status().isOk())
                .andExpect(jsonPath("$.estado").value(estado));
    }

    private void insertarGrupo() {
        db.update("""
            INSERT INTO incendio_historico
            SELECT id,'00000000-0000-0000-0000-000000000001'::uuid,'2023-12-31 23:30+00','2024-01-01 01:00+00',
                   ST_SetSRID(ST_Point(-5.4,40.5),4326),'S-NPP',3,3,0,0,0,0,8,'probable'
              FROM lote_historico WHERE activo
            """);
    }

    private void validar(String estado) {
        db.update("""
            INSERT INTO ejecucion_validacion(lote_id,modelo,serie,parametros,version_codigo,huella,activa)
            SELECT id,'original',s,'{"municipios":true}','prueba',s,true
              FROM lote_historico CROSS JOIN unnest(ARRAY['todos','snpp']) s WHERE activo
            """);
        db.update("""
            INSERT INTO incendio_validado
            SELECT e.id,i.id,?,'{}',NULL,
                   '{"inicio":"2023-12-31T23:30:00Z","provincias":["37","49"]}'
              FROM ejecucion_validacion e JOIN incendio_historico i USING(lote_id)
            """, estado);
        db.update("""
            INSERT INTO incendio_municipio(ejecucion_id,incendio_id,codigo_ine,num_focos,principal)
            SELECT ejecucion_id,incendio_id,c,CASE WHEN c='37001' THEN 2 ELSE 1 END,c='37001'
              FROM incendio_validado CROSS JOIN unnest(ARRAY['49001','37001']) c
            """);
    }
}
