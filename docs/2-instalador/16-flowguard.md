# 2.16 FlowGuard com o sensor do buffer parado no extremo (patch H, opcional)

> **Estado (1.10.0, 15/12/2026):** testado fora da impressora. O patch aplica sobre o `mmu_sync_controller.py` da impressora, é idempotente e o `--revert` devolve o arquivo byte a byte. O `tests/test_flowguard_arming.py` passa nos 4 casos sintéticos e reproduziu os `mmu.log` de 12 a 15/12/2026 (ver [Reprodução dos logs](#reprodução-dos-logs)). **Ainda não rodou numa impressão real.**

## O problema

O FlowGuard do Happy Hare detecta entupimento (*clog*) e embolamento (*tangle*) pelo sensor do buffer, entre a box e o cabeçote. Ele começa **desarmado** a cada ativação e só arma quando o sensor **muda de estado** com o extrusor em movimento. A ideia é evitar disparos falsos no começo, enquanto o buffer se acomoda.

O buffer da Q2 tem um sensor de um lado só (tipo `TO`, só tensão). Se o sensor já está em tensão quando o FlowGuard é ativado e continua assim, porque o extrusor puxa um filamento que nenhuma engrenagem alimenta, ele nunca muda de estado. O FlowGuard nunca arma e nunca dispara.

Foi o que aconteceu em 14/12/2026 (ver [2.9, incidente](09-fim-de-spool.md#incidente-de-14122026)): a impressão rodou 1,8 m de extrusão com o sensor travado em tensão, e nada foi detectado. Na impressão normal anterior, o sensor mudou de estado 40 vezes, com no máximo ~107 mm entre duas mudanças.

## O que muda

Com sensores de um lado só (`CO` ou `TO`), o FlowGuard também arma depois de `flowguard_max_relief` mm de extrusão (40 mm na Q2) sem mudança de estado. Depois de armado, a detecção é a mesma do Happy Hare: dispara quando o esforço de correção da engrenagem acumula `flowguard_max_relief`.

No caso de 14/12, isso dispara um *tangle* depois de ~440 mm de extrusão, em vez de nunca. Sensores de dois lados ou proporcionais não mudam. Não há parâmetro novo.

## Instalação

```bash
cd ~/Ultima-Q2
./ultima.sh install flowguard
```

Ou direto: `./scripts/install_flowguard.sh` e depois `sudo systemctl restart klipper`. O patch guarda um backup `mmu_sync_controller.py.pre_flowguardarming.bak`. Confira com `./scripts/check.sh`: a linha `H` deve sair `[ok]`.

## Reprodução dos logs

```bash
python3 tests/test_flowguard_arming.py ~/Happy-Hare/extras/mmu/mmu_sync_controller.py ~/printer_data/logs/mmu.log*
```

O teste reproduz cada sessão do FlowGuard registrada no log: movimentos do extrusor, mudanças de estado do buffer e velocidade da engrenagem. Ele lista as sessões que disparariam. É uma aproximação: o log registra o movimento a cada ~5 mm.

Resultado com os logs de 12 a 15/12/2026:

| Sessão | Sem o patch | Com o patch |
| --- | --- | --- |
| 14/12, 21:58 UTC (impressão do incidente) | não detecta | *tangle* após 443 mm |
| 13/12, 19:13 UTC (T2, cancelada pelo usuário às 19:18) | não detecta | *tangle* às 19:18:01, após 344 mm |
| demais sessões | nenhum disparo | nenhum disparo |

Na sessão de 13/12, o sensor também ficou em tensão do começo ao fim, sem nenhuma mudança de estado, e a impressão foi cancelada um minuto depois do ponto em que o patch dispararia. Tudo indica um problema real de alimentação, mas isso não foi confirmado.

## Quando dispara

O Happy Hare pausa a impressão com a mensagem do FlowGuard (`Tension stuck after ...` ou `Compression stuck after ...`). Verifique o caminho entre a box e o cabeçote: spool vazio ou preso, filamento remanescente de outro gate, tubo solto ou extrusor patinando. Corrija e retome.

## Desfazer

```bash
./ultima.sh revert flowguard
```

Ou `python3 flowguard/hh_flowguard_arming.py --revert` e `sudo systemctl restart klipper`.
