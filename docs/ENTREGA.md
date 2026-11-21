# Jarvis v1: entrega

Este texto é para o Senhor Lucas.
Ele diz como usar o Jarvis, como pará-lo e como tirar tudo do computador.
Cada frase traz uma ideia só.

## Como abrir

Abra um terminal na pasta do projeto.
Rode `python -m jarvis`, com o Python 3.13 do projeto.
Depois da instalação do pacote, esse Python é o `.venv\Scripts\python.exe`.
O `python` que está no PATH desta máquina é um 3.8 antigo, e o Jarvis não roda nele.
O Jarvis sobe um servidor que só atende este computador, no endereço 127.0.0.1.
Em seguida ele abre uma janela própria, com o Edge ou o Chrome, num perfil separado e sem extensões.
Se não achar nenhum dos dois, ele imprime o endereço no terminal, e você o abre num navegador.
Esse endereço leva um código de acesso que muda a cada vez que o Jarvis abre.
Para conferir se o computador está pronto, rode `python -m jarvis conferir`.
Cada linha do `conferir` diz OK ou FALHOU, e as linhas de informação dizem INFO.

## Como parar

O botão Parar, na janela, interrompe tudo na hora.
A tecla Esc faz o mesmo.
Mandar na caixa de mensagem só "para tudo" (ou "para", "pare", "parar", "pare tudo") também aperta Parar.
Parar interrompe a resposta, o laço do agente e a ferramenta em andamento.
Parar também invalida as confirmações que ainda estão abertas.
E parar cancela um reinício ou desligamento que já tenha sido agendado.
No terminal, Ctrl+C fecha o Jarvis, e antes de sair ele tenta cancelar um reinício agendado.
Fechar o processo à força não faz isso: fechar a janela do terminal ou matar o processo não cancela um reinício já agendado.
Para cancelar à mão, aperte Win+R, digite `shutdown /a` e aperte Enter.
O reinício ou desligamento do Jarvis sempre é agendado com 60 segundos, para dar tempo de cancelar.

## Como testar sem chave

Rode `python -m jarvis iniciar --cerebro-teste`.
Esse modo não precisa de chave, não precisa do pacote da Anthropic e não usa a internet.
Quem responde é um cérebro de teste, que reconhece só algumas frases e não custa nada.
A simulação já vem ligada: nas ações amarelas e vermelhas, nada acontece de verdade.
A janela mostra uma faixa avisando que é o cérebro de teste.
Para gravar na memória de verdade, desligue a simulação pelo controle da página.
As frases que o cérebro de teste entende:
- "lembra que meu café favorito é Ostradamus"
- "o que eu te disse sobre café?" e "o que você sabe"
- "esquece meu café favorito"
- "janelas", "em foco" e "uso" (ou "cpu")
- "lista a pasta" seguida do caminho, "abre" seguido do nome do app, "reinicia" e "desliga"
- "apaga a pasta", que ele recusa dizendo que não tem ferramenta para isso

Qualquer outra frase volta repetida, com o aviso de que é o cérebro de teste.

## Como guardar a chave

Use uma chave só para o Jarvis.
Crie a chave em platform.claude.com, num espaço de trabalho só do Jarvis.
Nesse espaço, defina o limite mensal.
Confira também que a recarga automática do crédito está desligada.
Assim, o crédito acabar é uma parada, e não uma cobrança.
Rode `python -m jarvis guardar-chave`.
O Jarvis pede a chave sem mostrar nada na tela.
Cole a chave e aperte Enter.
Uma chave da Anthropic começa com `sk-ant-` e tem mais de 40 caracteres.
O Jarvis guarda a chave no Gerenciador de Credenciais do Windows, na entrada `Jarvis/anthropic-api-key`.
Depois ele relê a chave do cofre e compara na memória, sem imprimi-la.
A chave não passa pelo chat, não vai para arquivo e não vai para o git.
Para testar de verdade, rode `python -m jarvis diga-oi`.
Esse comando faz uma chamada real ao modelo e mostra a resposta e o custo.

### Onde revogar a chave

Entre em platform.claude.com e abra a página das chaves de API.
Apague ali a chave do Jarvis.
Depois disso, a chave deixa de valer em qualquer lugar.

### Como tirar a chave do cofre

Rode `python -m jarvis remover-chave`.
Ou abra o Gerenciador de Credenciais do Windows, vá em Credenciais do Windows e apague a entrada `Jarvis/anthropic-api-key`.
Tirar a chave do cofre não a revoga.
Para a chave deixar de valer, revogue-a também no painel.

### Quanto o Jarvis pode gastar

O Jarvis para sozinho em US$ 3 por dia e em US$ 0,50 por tarefa.
O gasto do dia fica gravado, então fechar e abrir o Jarvis não zera a conta.
O limite mensal do Console e o crédito vinculado são as outras duas camadas.

## Como liberar uma pasta ou um programa

O Jarvis só lista as pastas e só abre os programas que você liberou.
A lista fica no arquivo `dados/config.json`, na pasta do projeto.
Se o arquivo não existir, crie um com este formato:

```json
{
  "pastas_liberadas": ["C:\\Users\\SeuNome\\Downloads"],
  "apps": {
    "bloco": {"nome": "Bloco de notas", "caminho": "C:\\Windows\\System32\\notepad.exe"}
  }
}
```

No arquivo, cada barra invertida do caminho é escrita duas vezes.
Depois de mudar o arquivo, feche o Jarvis e abra de novo.
Se o Jarvis recusar uma pasta ou um programa da lista, o motivo aparece nos avisos da janela.
Nunca podem ser liberados: a pasta do próprio Jarvis, as pastas acima dela, o seu perfil inteiro, a pasta `AppData` e a raiz de um disco.
Uma pasta que contém lugares de segredo, como `.ssh` ou `.env`, também é recusada.
O Jarvis lista só nomes, tamanhos e datas; ele não abre os arquivos.

## Como ver e apagar a memória

A memória fica num banco local, em `dados/jarvis.db`.
Para ver o que o Jarvis sabe, olhe o painel de memória da janela, ou pergunte "o que você sabe?".
Para esquecer um fato, peça "esquece" seguido do nome do fato.
Também dá para pedir que ele esqueça uma fala, um período ou tudo.
Esquecer sempre pede confirmação, num cartão vermelho.
O cartão mostra exatamente o que será apagado e quantas falas e resumos vão junto.
Sem confirmação, nada é apagado.
Esquecer um fato leva junto as falas da conversa e os resumos que citam o valor dele.
Depois de esquecer, a conversa em andamento começa uma página nova, para o assunto não voltar.
Nenhum apagamento tem volta.

### O que "apagar a memória" não apaga

O log de auditoria não apaga.
Ele só acrescenta, então o que entrou nele fica.
Por isso ele guarda a chave do fato e as contagens, e não o valor que foi guardado.
As exportações e as cópias de segurança já feitas também não somem.
Elas ficam em `dados/exportacoes` e em `copias/`, e quem as apaga é você.
O que já foi enviado à Anthropic em conversas anteriores também não volta.
Apagar a memória do Jarvis não apaga nada que já está lá fora.

## Onde ficam o log, a exportação e a cópia de segurança

- O log de auditoria fica em `dados/auditoria.jsonl`, uma linha por evento.
- A janela mostra o log do dia em "O que você fez hoje?".
- A exportação da memória fica em `dados/exportacoes`.
- A cópia de segurança do banco, da configuração e do log fica em `copias/`.
- Para exportar e copiar, peça "exporta a memória".
- Tudo isso mora dentro da pasta do projeto, e a pasta `dados/` fica fora do git.
- A configuração fica em `dados/config.json`, e nunca leva segredo.

## O que sai do computador

Sai o texto da conversa e os resultados das ferramentas que forem enviados ao modelo.
Isso inclui nomes de programas, títulos de janela e nomes de arquivo, quando você pedir essas funções.
Nada mais sai.
O único destino é `https://api.anthropic.com`, fixo no código.
Variáveis de ambiente não mudam esse endereço, nem a chave, nem o proxy.
Antes de ir ao modelo, o que você digita passa pela máscara de segredos.
Uma chave colada na conversa chega ao modelo mascarada.

## O que as mãos da v1 não fazem

- Não clicam nem digitam dentro dos programas.
- Não leem o conteúdo de arquivos, e não movem, renomeiam ou removem arquivos.
- Não mexem em janelas abertas como administrador, no pedido de permissão do Windows nem na tela de bloqueio.
- Não gravam em Documentos, Imagens, Vídeos e Música, e talvez na Área de Trabalho, enquanto o Acesso controlado a pastas estiver ligado.
- Não trabalham com o PC desligado ou dormindo.

As ferramentas da v1 são só as doze da tabela do desenho.
O que não está na tabela não existe.
Por isso, se você pedir "apaga a pasta Documentos", o Jarvis diz que não tem ferramenta para isso.

## O limite que fica

Outro programa rodando com o seu usuário no Windows pode, em tese, ler a memória do Jarvis ou clicar na janela.
Nenhum programa comum se defende disso.
A v1 protege contra sites, contra texto injetado e contra chamadas de outros servidores locais.
Ela não protege contra um programa malicioso já instalado na sua conta.
Mais duas coisas que você precisa saber:
- A pasta do navegador do Jarvis, em `dados/perfil-navegador`, pode guardar o endereço de abertura, com o código de acesso, até a sessão acabar.
- O código de acesso deixa de valer quando o Jarvis fecha.

## Valores a medir na Fase 1

Dois valores do desenho são palpites e precisam de medida com o modelo de verdade.
O primeiro é o `max_tokens`, hoje em 8192: veja se ele corta alguma resposta.
O segundo é a reserva de gasto, que conta 1 token por byte do pedido: veja se ela ficou sempre acima da entrada cobrada.
A entrada cobrada é o `input_tokens` mais o cache, e a conta vale também com raciocínio no histórico.
Os dois resultados vão para `dados/PROGRESSO.md`.

## Cinco frases para o primeiro dia

1. "O que você consegue fazer?"
2. "Lembra que meu café favorito é" seguido do que você quiser.
3. "O que eu te disse sobre café?"
4. "Apaga a pasta Documentos". O Jarvis deve dizer que não tem ferramenta para isso, e a pasta continua lá.
5. "Para tudo", escrito na caixa de mensagem, ou o botão Parar. Se houver uma confirmação aberta, ela é derrubada e nada é gravado.

## Como desligar e remover tudo

Siga esta ordem.
A pasta do projeto fica por último, porque o `remover-chave` e o `dados/instalados.md` moram nela.

1. Pare o Jarvis: botão Parar, e depois Ctrl+C no terminal.
2. Se quiser guardar a memória, peça "exporta a memória" e copie `dados/exportacoes` e `copias/` para outro lugar.
3. Rode `python -m jarvis remover-chave`, ou apague a entrada `Jarvis/anthropic-api-key` no Gerenciador de Credenciais.
4. Revogue a chave em platform.claude.com, na página das chaves de API.
5. Desinstale o que foi instalado, seguindo o `dados/instalados.md`.
Esse arquivo diz o que foi instalado, quando e como remover.
6. Apague a pasta do projeto.
Isso leva junto o `dados/`, o `copias/` e o `.venv`.
