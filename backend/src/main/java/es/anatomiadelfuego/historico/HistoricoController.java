package es.anatomiadelfuego.historico;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class HistoricoController {
    private static final ZoneId MADRID = ZoneId.of("Europe/Madrid");
    // El estado validado prevalece. Sin validación activa, o fuera de su ámbito, queda el del catálogo base.
    private static final String CONSULTA = """
        SELECT i.id, inicio, fin, ST_X(geometria) AS longitud, ST_Y(geometria) AS latitud,
               fuente_principal, num_focos, snpp, noaa20, noaa21, coincidencias, nrt, frp_max_mw,
               COALESCE(v.estado, i.estado) AS estado,
               v.ficha->>'codigoMunicipioPrincipal' AS codigo_ine,
               v.ficha->>'municipioPrincipal' AS municipio, v.ficha->>'provinciaPrincipal' AS provincia,
               ARRAY(SELECT jsonb_array_elements_text(v.ficha->'provincias')) AS provincias
          FROM incendio_historico i JOIN lote_historico l ON i.lote_id = l.id
          LEFT JOIN ejecucion_validacion e ON e.lote_id=l.id AND e.activa AND e.modelo='original' AND e.serie='todos'
          LEFT JOIN incendio_validado v ON v.ejecucion_id=e.id AND v.incendio_id=i.id
         WHERE l.activo AND v.estado IS DISTINCT FROM 'descartado'
        """;

    public record Incendio(UUID id, Instant inicio, Instant fin, double longitud, double latitud,
                           String fuentePrincipal, int numFocos, int snpp, int noaa20, int noaa21,
                           int coincidencias, int nrt, double frpMaxMw, String estado,
                           String codigoMunicipioPrincipal, String municipioPrincipal, String provinciaPrincipal,
                           String[] provincias) {}

    private final JdbcClient jdbc;

    public HistoricoController(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/historico")
    public List<Incendio> listar(@RequestParam(required = false) LocalDate desde,
                                 @RequestParam(required = false) LocalDate hasta,
                                 @RequestParam(required = false) String provincia,
                                 @RequestParam(required = false) String estado) {
        if (provincia != null && (!provincia.matches("0[1-9]|[1-4][0-9]|50") ||
                provincia.equals("35") || provincia.equals("38"))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Provincia fuera del ámbito");
        }
        if (desde != null && hasta != null && desde.isAfter(hasta)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Intervalo invertido");
        }
        if (estado != null && !List.of("probable", "confirmado", "posible_quema").contains(estado)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Estado desconocido");
        }

        // Los límites son días civiles de Madrid, incluidos ambos extremos.
        var sql = new StringBuilder(CONSULTA);
        var valores = new java.util.HashMap<String, Object>();
        if (provincia != null) {
            boolean publicada = jdbc.sql("""
                    SELECT EXISTS(SELECT FROM ejecucion_validacion e JOIN lote_historico l ON e.lote_id=l.id
                    WHERE l.activo AND e.activa AND e.modelo='original' AND e.serie='todos'
                    AND e.parametros->'municipios' IS NOT NULL)
                    """).query(Boolean.class).single();
            if (!publicada) {
                throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "Asignación municipal no publicada");
            }
            sql.append("""
                     AND EXISTS (SELECT FROM incendio_municipio im JOIN municipio m USING (codigo_ine)
                         WHERE im.ejecucion_id=e.id AND im.incendio_id=i.id AND m.codigo_provincia=:provincia)
                    """);
            valores.put("provincia", provincia);
        }
        if (desde != null) {
            sql.append(" AND fin >= :desde");
            valores.put("desde", desde.atStartOfDay(MADRID).toOffsetDateTime());
        }
        if (hasta != null) {
            sql.append(" AND inicio < :fin");
            valores.put("fin", hasta.plusDays(1).atStartOfDay(MADRID).toOffsetDateTime());
        }
        if (estado != null) {
            sql.append(" AND COALESCE(v.estado, i.estado) = :estado");
            valores.put("estado", estado);
        }
        sql.append(" ORDER BY inicio, i.id");
        return jdbc.sql(sql.toString()).params(valores).query(HistoricoController::mapear).list();
    }

    @GetMapping(value = "/historico/validacion", produces = "application/json")
    public String validacion(@RequestParam(defaultValue = "original") String modelo,
                             @RequestParam(defaultValue = "todos") String serie) {
        if (!List.of("original", "ajustado").contains(modelo) || !List.of("todos", "snpp").contains(serie)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Modelo o serie desconocidos");
        }
        return jdbc.sql("""
                SELECT json_agg(v.ficha ORDER BY v.ficha->>'inicio', v.incendio_id)::text
                FROM ejecucion_validacion e
                JOIN lote_historico l ON l.id = e.lote_id AND l.activo
                JOIN incendio_validado v ON v.ejecucion_id = e.id
                WHERE e.activa AND e.modelo = :modelo AND e.serie = :serie
                  AND v.estado <> 'descartado'
                GROUP BY e.id
                """).param("modelo", modelo).param("serie", serie).query(String.class).optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Sin validación del lote"));
    }

    @GetMapping("/historico/{id}")
    public Incendio obtener(@PathVariable UUID id) {
        return jdbc.sql(CONSULTA + " AND i.id = :id").param("id", id)
                .query(HistoricoController::mapear).optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    private static Incendio mapear(java.sql.ResultSet fila, int indice) throws java.sql.SQLException {
        return new Incendio(fila.getObject("id", UUID.class), fila.getTimestamp("inicio").toInstant(),
                fila.getTimestamp("fin").toInstant(), fila.getDouble("longitud"), fila.getDouble("latitud"),
                fila.getString("fuente_principal"), fila.getInt("num_focos"), fila.getInt("snpp"),
                fila.getInt("noaa20"), fila.getInt("noaa21"), fila.getInt("coincidencias"),
                fila.getInt("nrt"), fila.getDouble("frp_max_mw"), fila.getString("estado"),
                fila.getString("codigo_ine"), fila.getString("municipio"), fila.getString("provincia"),
                (String[]) fila.getArray("provincias").getArray());
    }
}
