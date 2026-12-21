# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Um membro de um ZIP remoto sem baixar o ZIP inteiro, por requisições HTTP com `Range` (RFC 9110 §14).

O índice do ZIP (diretório central) fica no fim do arquivo e traz, por membro, o nome, o tamanho, o CRC-32 e a posição. Uma
requisição pela cauda basta para listar o conteúdo e decidir se algo mudou; outra traz só os bytes do membro escolhido. O
`zipfile` confere o CRC-32 ao extrair. Servidor que ignora o `Range` (responde 200 em vez de 206) entrega o arquivo inteiro na
primeira requisição, e a leitura segue sobre ele em memória.
"""
from __future__ import annotations

import io
import re
import zipfile
from typing import Callable, Optional

import httpx

CAUDA = 64 * 1024                  # o diretório central costuma caber aqui; se não couber, o zipfile pede o resto
FOLGA_CABECALHO = 64 * 1024        # cabeçalho local do membro (nome e extra podem diferir dos do índice)
TENTATIVAS = 3
_CONTENT_RANGE = re.compile(r"bytes (\d+)-(\d+)/(\d+)")


class ZipRemoto:
    """ZIP em `url` lido por trechos. `bytes_lidos` e `requisicoes` contam o que de fato foi transferido."""

    def __init__(self, client: httpx.Client, url: str, dormir: Callable[[float], None], pausa: float):
        self.client, self.url, self.dormir, self.pausa = client, url, dormir, pausa
        self.bytes_lidos = self.requisicoes = 0
        self.inteiro = False
        self._blocos: list[tuple[int, bytes]] = []
        inicio, dados, total = self._buscar(f"bytes=-{CAUDA}")
        self.total = total
        self._blocos.append((inicio, dados))
        self.zip = zipfile.ZipFile(_Leitor(self))

    def _buscar(self, faixa: str) -> tuple[int, bytes, int]:
        """(início, bytes, tamanho total). 200 no lugar de 206 = servidor sem Range: veio o arquivo inteiro."""
        ultimo: Optional[Exception] = None
        for t in range(TENTATIVAS):
            if self.requisicoes or t:
                self.dormir(self.pausa * (1 + 5 * t))
            try:
                r = self.client.get(self.url, headers={"Range": faixa})
                self.requisicoes += 1
                r.raise_for_status()
            except httpx.HTTPError as e:
                ultimo = e
                continue
            self.bytes_lidos += len(r.content)
            if r.status_code == 200:
                self.inteiro = True
                return 0, r.content, len(r.content)
            m = _CONTENT_RANGE.fullmatch(r.headers.get("content-range", "").strip())
            if r.status_code != 206 or not m:
                raise RuntimeError(f"zip remoto {self.url}: resposta {r.status_code} sem Content-Range válido a '{faixa}'")
            return int(m.group(1)), r.content, int(m.group(3))
        raise RuntimeError(f"zip remoto {self.url}: {ultimo}")

    def _ler(self, pos: int, n: int) -> bytes:
        for inicio, dados in self._blocos:
            if inicio <= pos and pos + n <= inicio + len(dados):
                return dados[pos - inicio:pos + n - inicio]
        if self.inteiro:
            raise RuntimeError(f"zip remoto {self.url}: leitura fora do arquivo ({pos}+{n})")
        inicio, dados, _ = self._buscar(f"bytes={pos}-{min(self.total, pos + max(n, CAUDA)) - 1}")
        self._blocos.append((inicio, dados))
        return dados[pos - inicio:pos - inicio + n]

    def membros(self) -> list[zipfile.ZipInfo]:
        return [i for i in self.zip.infolist() if not i.is_dir()]

    def ler(self, info: zipfile.ZipInfo) -> bytes:
        """Conteúdo do membro, numa requisição só (cabeçalho local + dados comprimidos); CRC-32 conferido pelo zipfile."""
        if not self.inteiro:
            fim = min(self.total, info.header_offset + 30 + len(info.filename.encode()) + FOLGA_CABECALHO + info.compress_size)
            inicio, dados, _ = self._buscar(f"bytes={info.header_offset}-{fim - 1}")
            self._blocos.append((inicio, dados))
        return self.zip.read(info)


class _Leitor(io.RawIOBase):
    def __init__(self, z: ZipRemoto):
        self.z, self.pos = z, 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, desloc: int, de: int = 0) -> int:
        self.pos = desloc if de == 0 else self.pos + desloc if de == 1 else self.z.total + desloc
        return self.pos

    def readinto(self, b) -> int:
        n = min(len(b), self.z.total - self.pos)
        if n <= 0:
            return 0
        b[:n] = self.z._ler(self.pos, n)
        self.pos += n
        return n
