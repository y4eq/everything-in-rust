# Everything in Rust (EIR): skill para agentes de IA

Protocolo para portar e reescrever aplicações (Electron, JS/TS, Python, C++) em Rust nativo com paridade funcional e visual verificada.

## Instalação

Extraia a pasta `everything-in-rust/` no diretório de skills do agente:

- **Global:** `~/.agents/skills/` ou `~/.claude/skills/`
- **Por projeto:** `.agents/skills/` ou `.claude/skills/`

Requisitos dos scripts: Python 3.11+ (`visual_diff.py` também precisa de Pillow).

## Estrutura

- `SKILL.md`: fluxo mestre, travas e comandos.
- `references/parity-oracle.md`: gravação do comportamento original.
- `references/electron-to-tauri.md`: asar, IPC, frontend intacto, janelas.
- `references/cpp-python-to-rust.md`: memória, concorrência e semântica.
- `references/windows-native.md`: DWM, hotkeys, tray e processos.
- `references/ui-parity-check.md`: assets, capturas e comparação.
- `references/stack-map.md`: escolha de crates.
- `references/rust-anti-patterns.md`: erros clássicos de IA.
- `templates/PORT_PLAN.md`: plano incremental que o gate confere.
- `scripts/leaf_order.py`: ordem Leaf -> Root a partir dos imports.
- `scripts/visual_diff.py`: diferença entre capturas.
- `scripts/verify_gate.py`: portão final.

## Portão final

```bash
python3 scripts/verify_gate.py --lock-oracle --root <projeto>   # após gravar fixtures
python3 scripts/verify_gate.py --root <projeto>                 # validação final
```

Saída 0 = passou, 1 = falhou, 2 = só a checagem estática rodou (`--skip-cargo`).

## Validação da versão 2.1

Copie `templates/eir.toml` para a raiz do projeto portado e declare testes e capturas reais. Consulte `references/validation.md`. O gate exige testes de paridade nomeados e, se houver UI, compara os PNGs declarados. A revisão humana das asserções e da origem das fixtures continua necessária.

Execute `python scripts/verify_gate.py --root <projeto>` a partir da pasta da skill. Para projetos com UI, instale Pillow no ambiente Python usado pelo gate. `--skip-cargo` produz apenas validação parcial.

## Testes da própria skill

Na pasta da skill execute `python -m unittest discover -s tests -v`. Os testes de integração exigem Rust, Cargo, Clippy e um linker funcional. O teste de imagens requer Pillow. Para testar um alvo cruzado, defina `EIR_TEST_TARGET` e configure o linker e o executor do alvo no Cargo.

## Créditos

- **y4eq** — criação e manutenção do projeto.
- **Claude (Sonnet 5.6)** — reformulação da versão 2.0.
- **ChatGPT (Codex)** — refinamento e validação automatizada da versão 2.1.
