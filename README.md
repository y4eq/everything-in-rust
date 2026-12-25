# Everything in Rust (EIR) — AI Agent Skill

Skill oficial do protocolo **Everything in Rust (EIR)** para portar e reescrever aplicações (Electron, JS/TS, Python, C++) em Rust nativo sem perder paridade funcional ou visual.

## Instalação Rápida

Extraia a pasta `everything-in-rust/` para o diretório de skills do seu agente:

- **Global (OpenCode / Claude Code / Codex):** `~/.agents/skills/everything-in-rust/` ou `~/.claude/skills/everything-in-rust/`
- **Por projeto:** `.agents/skills/everything-in-rust/` ou `.claude/skills/everything-in-rust/`

## Estrutura Inclusa
- `SKILL.md`: Protocolo principal em 5 fases (Leaf -> Root, Oráculo de Paridade, Anti-Stubs).
- `references/stack-map.md`: Mapeamento oficial de bibliotecas para Rust moderno.
- `references/rust-anti-patterns.md`: Regras para evitar erros de *borrow checker*, `unwrap()` e versões antigas.
- `templates/PORT_PLAN.md`: Template de planejamento incremental.
- `scripts/verify_gate.py`: Validador automático do portão final (`TODO` check + `clippy` + `cargo test`).
