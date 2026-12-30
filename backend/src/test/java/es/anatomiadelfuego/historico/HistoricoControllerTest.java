package es.anatomiadelfuego.historico;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(HistoricoController.class)
class HistoricoControllerTest {
    @Autowired MockMvc api;
    @MockitoBean JdbcClient jdbc;

    @Test
    void rechazaIntervalosInvertidos() throws Exception {
        api.perform(get("/historico?desde=2022-10-25&hasta=2022-10-24"))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(jdbc);
    }

    @Test
    void exigeEstadosEIdentificadoresValidos() throws Exception {
        api.perform(get("/historico?estado=otro")).andExpect(status().isBadRequest());
        api.perform(get("/historico?estado=descartado")).andExpect(status().isBadRequest());
        api.perform(get("/historico/invalido")).andExpect(status().isBadRequest());
        verifyNoInteractions(jdbc);
    }

    @Test
    void rechazaCodigosFueraDelAmbito() throws Exception {
        for (String codigo : new String[]{"49a", "1", "99", "35", "00"}) {
            api.perform(get("/historico?provincia=" + codigo)).andExpect(status().isBadRequest());
        }
        verifyNoInteractions(jdbc);
    }
}
