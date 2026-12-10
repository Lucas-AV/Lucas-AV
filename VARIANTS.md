# Variantes do perfil
A, B e C são três propostas de README para o perfil; `variants/a.md`, `variants/b.md` e `variants/c.md`.
Para trocar a ativa: `cp variants/<x>.md README.md`.
Os assets de cada variante ficam em `assets/<x>/`.
C (polir o atual) é markdown puro com badges do shields.io, sem assets próprios.
Para regenerar os SVGs: `python tools/build_assets.py`.
Os cards de projeto da A (`assets/a/project-*.svg`) vêm do [readme-card-studio](https://github.com/Lucas-AV/readme-card-studio-skill): edite `tools/project-cards.json` e rode `node <skill>/scripts/build.mjs tools/project-cards.json --out .`. Os textos desse arquivo também alimentam a B. Trajetória e stack (`timeline*.svg`, `stack*.svg`) funcionam igual, com `tools/section-cards.json`.
Regenerar reescreve todos os SVGs (os bytes do subset de fonte não são estáveis): ruído de diff esperado.
A gravação do hero está em `tools/hero/README.md`.
B (painel de atividade) atualiza diariamente via `.github/workflows/stats.yml`, que roda `python -m tools.build_stats --out assets/b`.
A mostra o buraco negro (`assets/a/blackhole*.svg`), atualizado diariamente por `stats.yml` via `tools/build_blackhole.py`.
B usa a cobra laranja; C a cobra verde do GitHub (ambas geradas por `snake.yml`, branch `output`).
