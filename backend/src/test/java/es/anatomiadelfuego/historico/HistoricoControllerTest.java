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
        api.perform(get("/historico/invalido")).andExpect(status().isBadRequest());
        verifyNoInteractions(jdbc);
    }

    @Test
    void sinLimitesNoInventaUnaProvincia() throws Exception {
        api.perform(get("/historico?provincia=49")).andExpect(status().isServiceUnavailable());
        verifyNoInteractions(jdbc);
    }
}
