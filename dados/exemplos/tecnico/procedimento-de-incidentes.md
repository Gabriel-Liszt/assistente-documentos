# Procedimento de Resposta a Incidentes — Empresa Fictícia Aurora Ltda.

*Documento fictício, criado apenas para demonstração.*

## 1. Classificação de severidade

- **SEV1**: sistema principal fora do ar para todos os clientes. Resposta em até 15 minutos.
- **SEV2**: funcionalidade importante indisponível ou lentidão severa. Resposta em até 1 hora.
- **SEV3**: problema parcial com contorno conhecido. Resposta em até 1 dia útil.

## 2. Primeiros passos

1. Abra um chamado no canal de incidentes informando sistema afetado, horário de início e severidade.
2. Nomeie um responsável pelo incidente; ele coordena a comunicação e as decisões.
3. Verifique o painel de monitoramento e os registros dos últimos 30 minutos.
4. Se houve implantação recente, avalie reverter para a versão anterior antes de investigar a fundo.

## 3. Reinício do servidor de aplicação

1. Acesse o painel de orquestração com seu usuário pessoal (nunca com conta compartilhada).
2. Coloque o serviço em modo de manutenção.
3. Reinicie as instâncias uma por vez, aguardando a verificação de saúde passar antes da próxima.
4. Retire o modo de manutenção e acompanhe a taxa de erros por 15 minutos.

## 4. Pós-incidente

Todo incidente SEV1 ou SEV2 exige um relatório pós-incidente em até 5 dias úteis, sem busca de
culpados, contendo: linha do tempo, causa raiz, impacto e ações de prevenção com responsáveis.
