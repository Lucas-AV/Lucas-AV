# Variantes do perfil
A, B e C são três propostas de README para o perfil; `variants/a.md`, `variants/b.md` e `variants/c.md`.
Para trocar a ativa: `cp variants/<x>.md README.md`.
Os assets de cada variante ficam em `assets/<x>/`.
C (polir o atual) é markdown puro com badges do shields.io, sem assets próprios.
Para regenerar os SVGs: `python tools/build_assets.py`.
Regenerar reescreve todos os SVGs (os bytes do subset de fonte não são estáveis): ruído de diff esperado.
A gravação do hero está em `tools/hero/README.md`.
B (painel de atividade) atualiza diariamente via `.github/workflows/stats.yml`, que roda `python -m tools.build_stats --out assets/b`.
A mostra o buraco negro (`assets/a/blackhole*.svg`), atualizado diariamente por `stats.yml` via `tools/build_blackhole.py`.
B usa a cobra laranja; C a cobra verde do GitHub (ambas geradas por `snake.yml`, branch `output`).
