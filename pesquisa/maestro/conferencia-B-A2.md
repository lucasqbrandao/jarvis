# Conferência da afirmação B:A2

Afirmação: existe edição headless oficial (Maestri Box), só Linux (Ubuntu 22/24, Debian 12), como serviço systemd, lançada em 18/11/2026.

Veredito: **confirmada**, com duas ressalvas pequenas.

## O que procurei
- Fui direto às fontes primárias (site oficial), em 21/11/2026, com WebFetch:
  - https://themaestri.app/en/box
  - https://themaestri.app/en/docs/maestri-box
  - https://themaestri.app/en/changelog
- Não usei o relatório do investigador como fonte.

## O que achei
1. (observado) A página /en/box descreve o Box como Maestri "running with no screen on a Linux server". Diz que "the Box is for Linux" e manda quem tem Mac ou Windows instalar o Maestri comum.
2. (observado) Sistemas aceitos: Ubuntu 24.04 ou 22.04, ou Debian 12; CPU x86_64 ou arm64. Alpine e NixOS não são aceitos. Fonte: /en/box e seção Requirements de /en/docs/maestri-box.
3. (observado) Serviço: /en/box diz que o script instala o pacote maestri-box e "runs it as a systemd service". A página de docs não usa a palavra systemd, mas manda ler logs com `journalctl -u maestri-box` (isso é systemd).
4. (observado) Changelog, versão 0.60.0, data "November 18, 2026": "connect to Maestri Box, the headless edition of Maestri for Linux that you can self-host".
5. (observado) O Box não roda como root; há opção `--system-user`. Atualiza por apt. Containers Ubuntu/Debian com usuário não-root são aceitos.
6. (observado) O Box é controlado de longe pelo Maestri no Mac, Windows ou Linux, ou pelo Maestri Remote. Preço: grátis com 1 workspace; Pro US$ 18 pagamento único.

## Ressalvas
- (inferido) "Lançada em 18/11/2026": o changelog de 0.60.0 anuncia que o app passou a *conectar* ao Box nessa data. A página do Box não traz data de lançamento. É muito provável que seja o lançamento, mas a fonte diz "esta versão conecta ao Box", não "o Box nasceu hoje".
- O changelog fala em gerenciar o Box "right from your Mac"; a página /en/box diz que dá para conectar de Mac, Windows ou Linux. Para o dono (Windows), vale a página /en/box.

## O que não achei
- Nenhuma menção a Box rodando em Windows ou macOS, nem plano futuro disso. Busca: leitura das duas páginas inteiras do Box (resumidas por WebFetch). O changelog só foi lido até o caractere 100000 de 128081.

## Não sei
- Se o Box expõe alguma API ou CLI própria além do pareamento (fora do escopo desta conferência).
