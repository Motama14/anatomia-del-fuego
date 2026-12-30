package es.anatomiadelfuego.historico;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class RecurrenciaController {
    private final JdbcClient jdbc;

    public RecurrenciaController(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public record Anio(int anio, long total, long confirmados, boolean completo) {}
    public record Recurrencia(String codigoIne, String modelo, String serie, List<Anio> anios,
                              long aniosCompletos, long aniosConActividad, String aviso) {}

    @GetMapping("/municipios/{id}/recurrencia")
    public Recurrencia consultar(@PathVariable String id, @RequestParam(defaultValue = "original") String modelo) {
        if (!id.matches("[0-9]{5}") || !List.of("original", "ajustado").contains(modelo)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Código o modelo incorrecto");
        }
        if (!jdbc.sql("SELECT EXISTS(SELECT FROM municipio WHERE codigo_ine=:id)")
                .param("id", id).query(Boolean.class).single()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Municipio inexistente");
        }
        long ejecucion = jdbc.sql("""
                SELECT e.id FROM ejecucion_validacion e JOIN lote_historico l ON e.lote_id=l.id
                WHERE l.activo AND e.activa AND e.serie='snpp' AND e.modelo=:modelo
                  AND e.parametros->'municipios' IS NOT NULL
                """).param("modelo", modelo).query(Long.class).optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Sin asignación S-NPP"));
        // La clave de incendio_municipio garantiza una sola fila por grupo y municipio.
        var filas = jdbc.sql("""
                WITH grupos AS (
                    SELECT extract(year from (v.ficha->>'inicio')::timestamptz AT TIME ZONE 'Europe/Madrid') AS anio,
                           v.estado
                    FROM incendio_municipio im JOIN incendio_validado v USING (ejecucion_id,incendio_id)
                    WHERE im.ejecucion_id=:ejecucion AND im.codigo_ine=:id AND v.estado <> 'descartado'
                )
                SELECT anio, count(estado) AS total, count(*) FILTER (WHERE estado='confirmado') AS confirmados,
                       anio NOT IN (2012,2026) AS completo
                FROM generate_series(2012,2026) AS calendario(anio) LEFT JOIN grupos USING (anio)
                GROUP BY anio ORDER BY anio
                """).param("ejecucion", ejecucion).param("id", id).query(Anio.class).list();
        return new Recurrencia(id, modelo, "snpp", filas, filas.stream().filter(Anio::completo).count(),
                filas.stream().filter(a -> a.completo() && a.total() > 0).count(),
                "Grupos detectados. Faltan 15 días de S-NPP del 27 de julio al 10 de agosto de 2022.");
    }
}
