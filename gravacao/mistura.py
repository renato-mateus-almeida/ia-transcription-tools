"""Mistura do microfone com o áudio do sistema, em blocos, no ritmo do microfone.

Usada pela captura do Windows. O loopback do WASAPI não entrega nada enquanto a saída de áudio está
em silêncio, então o microfone, que entrega sempre, dita o ritmo: cada bloco dele leva junto o que
chegou do sistema, completado com silêncio. Só depende de numpy (testável em qualquer sistema).
"""

from __future__ import annotations

import threading

import numpy as np

ATRASO_MAXIMO_DO_SISTEMA = 0.5  # segundos de áudio do sistema guardados antes de descartar os mais antigos
MENOR_AMOSTRA = -32768          # limites do áudio de 16 bits
MAIOR_AMOSTRA = 32767
VOLUME_ALVO = MAIOR_AMOSTRA / 2  # pico do som do sistema depois de nivelado (cerca de -6 dB)
GANHO_MAXIMO = 10 ** (30 / 20)   # +30 dB: compensa o volume baixo do Windows sem inventar som do nada
QUEDA_DO_PICO_POR_BLOCO = 0.5 ** (1 / 50)  # o pico lembrado cai pela metade em 50 blocos (5 s)


class AudioDoSistema:
    """Guarda o que o loopback entrega e devolve blocos no tamanho e no ritmo do microfone."""

    def __init__(self, taxa_do_sistema: int, taxa_do_microfone: int) -> None:
        self._proporcao_entre_taxas = taxa_do_sistema / taxa_do_microfone
        self._limite_guardado = int(taxa_do_sistema * ATRASO_MAXIMO_DO_SISTEMA)
        self._guardadas = np.zeros(0)
        self._trava = threading.Lock()  # o loopback guarda numa thread; o microfone retira em outra

    def guardar(self, amostras: np.ndarray) -> None:
        """Acrescenta as amostras, mantendo só as mais recentes se o atraso passar do máximo."""
        with self._trava:
            self._guardadas = np.concatenate((self._guardadas, amostras))[-self._limite_guardado:]

    def retirar(self, quadros_do_microfone: int) -> np.ndarray:
        """Bloco do mesmo tamanho que o do microfone, completado com silêncio se faltar áudio."""
        quantidade = round(quadros_do_microfone * self._proporcao_entre_taxas)
        retiradas = self._retirar_guardadas(quantidade)
        return reamostrar(completar_com_silencio(retiradas, quantidade), quadros_do_microfone)

    def _retirar_guardadas(self, quantidade: int) -> np.ndarray:
        with self._trava:
            retiradas = self._guardadas[:quantidade]
            self._guardadas = self._guardadas[quantidade:]
        return retiradas


class NivelamentoDoSistema:
    """Leva o som do sistema a um volume constante, independente do volume do Windows.

    No loopback, o Windows entrega o som já com o volume da saída aplicado: com o volume em 18%, as
    vozes da reunião chegam cerca de 30 dB abaixo do microfone. O ganho segue o pico recente: diminui
    na hora quando o som cresce (nunca estoura) e volta a subir aos poucos quando ele baixa.
    """

    def __init__(self) -> None:
        self._pico_recente = 0.0

    def nivelar(self, bloco: np.ndarray) -> np.ndarray:
        self._pico_recente = max(maior_volume(bloco), self._pico_recente * QUEDA_DO_PICO_POR_BLOCO)
        return bloco * self._ganho()

    def _ganho(self) -> float:
        return min(GANHO_MAXIMO, VOLUME_ALVO / max(self._pico_recente, 1.0))


def maior_volume(bloco: np.ndarray) -> float:
    return float(np.abs(bloco).max(initial=0.0))


def para_mono(bruto: bytes, canais: int) -> np.ndarray:
    """Amostras de 16 bits intercaladas por canal viram um canal só (a média dos canais)."""
    amostras = np.frombuffer(bruto, dtype=np.int16).astype(np.float32)
    return amostras.reshape(-1, canais).mean(axis=1)


def completar_com_silencio(amostras: np.ndarray, tamanho: int) -> np.ndarray:
    return np.pad(amostras, (0, tamanho - len(amostras)))


def reamostrar(amostras: np.ndarray, tamanho: int) -> np.ndarray:
    """Estica ou encolhe o bloco para `tamanho` amostras, ligando os pontos por retas."""
    posicoes_novas = np.linspace(0, len(amostras) - 1, tamanho)
    return np.interp(posicoes_novas, np.arange(len(amostras)), amostras)


def misturar(microfone: np.ndarray, sistema: np.ndarray) -> bytes:
    """Soma as duas fontes, corta o que passar do volume máximo e devolve áudio de 16 bits."""
    soma = np.clip(microfone + sistema, MENOR_AMOSTRA, MAIOR_AMOSTRA)
    return soma.astype(np.int16).tobytes()
