# Padrões de Desenvolvimento — Empresa Fictícia Aurora Ltda.

*Documento fictício, criado apenas para demonstração.*

## Versionamento

- Toda mudança entra por pull request, com pelo menos uma revisão aprovada.
- Nomes de branch: `funcionalidade/descricao-curta` ou `correcao/descricao-curta`.
- Mensagens de commit no imperativo e em português, por exemplo: "Adiciona filtro por data".

## Qualidade

- Cobertura mínima de testes de 80% nas bibliotecas internas.
- O pipeline de integração contínua roda lint, testes e verificação de dependências vulneráveis.
- Pull requests com o pipeline falhando não podem ser mesclados.

## Implantação

- Implantações em produção acontecem de segunda a quinta, das 10h às 16h.
- Sexta-feira e vésperas de feriado: apenas correções urgentes, com aprovação do líder técnico.
- Toda implantação precisa ter um plano de reversão testado.

## Segredos

Senhas, tokens e chaves nunca ficam no código nem em arquivos versionados. Use o cofre de
segredos da empresa. Se um segredo for exposto por engano, revogue-o imediatamente e abra um
incidente SEV2.
