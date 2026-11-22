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
Duas linhas INFO falam do Maestro: se a credencial dele está no cofre e qual terminal foi escolhido.
O `conferir` não abre conexão com o Maestri.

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
Parar também segura uma mensagem ao Maestro que ainda não saiu.
Uma mensagem que já saiu não volta, e Parar não para o Maestro.
Para interromper o Maestro, abra o Maestri e aperte Esc no terminal dele.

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

## Como falar com o Maestro

### O que é

O Maestro é o agente que coordena a empresa.
Ele roda num terminal do Maestri.
O Jarvis vira o seu teclado e a sua tela para ele.
Você escreve na janela do Jarvis e lê as respostas ali.
O Maestri pode ficar escondido na bandeja.
O Jarvis fala com o Maestri pelo Wire, que é a porta local do Maestri.
Essa porta fica neste computador, em `127.0.0.1`, e o padrão é a 7434.

### Como preparar

São três comandos, rodados por você no terminal.
Faça isto com o Maestri aberto.

1. `python -m jarvis maestro-parear`.
O Maestri mostra um código de 6 dígitos na tela, em Configurações, na aba Wire.
Digite o código quando o Jarvis pedir.
Nada aparece enquanto você digita, e o código nunca passa pelo chat.
O Jarvis confere que quem atende a porta é o Maestri instalado e guarda a impressão digital da chave dele.
Se essa chave mudar um dia, o Jarvis para e avisa.
O aparelho aparece no Maestri com o nome "Jarvis".
2. `python -m jarvis maestro-preparar`.
O Jarvis pergunta se pode pedir a lista de terminais ao Maestri.
Isso pode acordar terminais parados.
Você escolhe o terminal do Maestro pelo número e confirma digitando o nome dele, igual.
O Jarvis nunca adivinha qual é o Maestro.
Depois ele pergunta se liga o modo chat nesse terminal.
Sem o modo chat, o Jarvis só lê e não manda nada.
Para desligar o modo chat mais tarde, rode `python -m jarvis maestro-preparar --desligar-chat`.
3. `python -m jarvis maestro-esquecer`.
Este não é do preparo: ele desfaz tudo (veja "Como revogar e remover", mais abaixo).

Depois dos dois primeiros comandos, abra o Jarvis como sempre.
O Windows mostra o aviso "Novo dispositivo pareado" a cada pareamento.
Isso é esperado.

### Os dois jeitos de enviar

Primeiro jeito: você começa a mensagem com `@maestro`, seguido de espaço ou dois-pontos.
Exemplo: `@maestro responda só: recebido`.
O que vem depois vai ao Maestro como você escreveu.
Essa mensagem não passa pelo modelo, não entra na memória e não gasta crédito.
Não aparece cartão, porque você é o autor e o Enter é a confirmação.
Pode ter mais de uma linha e até 3.900 caracteres.
`@maestro` no meio da frase não vale.

Segundo jeito: você pede ao Jarvis, por exemplo "pergunte ao Maestro como está o projeto X".
Aparece um cartão vermelho com o texto inteiro, e você confirma ou recusa.
O Jarvis põe na frente a marca `[Escrito pelo Jarvis, confirmado pelo fundador]`, e o cartão a mostra.
Por esse jeito, a mensagem tem uma linha só e cerca de 600 caracteres.
Não existe "sempre" para este cartão.
A resposta do Maestro chega depois, na janela.
Se você quiser um resumo, peça, e o Jarvis lê a conversa.

Nos dois jeitos, o Jarvis recusa um texto que não possa mostrar igual ao que vai sair.
Ele recusa caractere invisível, caractere de controle e texto com cara de segredo.
Ele recusa, e nunca conserta o texto por conta própria.
Só um envio acontece por vez.
O Jarvis nunca repete um envio.
Se ele não souber se a mensagem chegou, ele diz isso, e o próximo envio espera até ele reler a conversa.

### Os cinco estados

A faixa no alto da janela mostra o estado do Maestro.

- **livre**: o Maestro está parado, esperando.
- **trabalhando**: o Maestro está trabalhando. A faixa lembra que, para interromper, você abre o Maestri e aperta Esc.
- **precisa do senhor**: o Maestro pediu atenção ou espera um sim ou um não no Maestri.
- **parado**: o terminal dele está interrompido, encerrado ou descarregado.
- **sem contato**: o Maestri está fechado, o Wire está desligado, a credencial foi recusada ou a chave do Maestri mudou. A faixa diz qual.

O Jarvis só manda mensagem quando o Maestro está livre.
Os outros quatro estados recusam o envio.

### O que o Jarvis não faz com o Maestro

- Não vira o Maestro e não passa trabalho a outros modelos.
- Não funciona com o Maestri fechado nem com o computador dormindo.
- Não interrompe o Maestro. Para isso, use o Maestri.
- Não manda mensagem enquanto o Maestro trabalha.
- Não manda nada com o modo chat desligado.
- Não manda, pelo modelo, mensagem com mais de uma linha ou com mais de uns 600 caracteres. Para isso, use `@maestro`.
- Não mostra o que o Maestro faz no terminal. Mostra só o que ele decide dizer a você.
- Não responde aos pedidos de sim ou não do terminal. Só avisa que há um pedido.
- Não guarda a conversa. Ela fica no histórico do Maestri.
- Não separa a conversa por assunto. Usa a conversa que estiver ativa no Maestri.
- Não impede que duas pessoas escrevam juntas. Se você digitar no terminal do Maestro enquanto o Jarvis envia, as mensagens se misturam.
- Não resiste a uma atualização do Maestri que mude o formato do Wire. Se isso acontecer, ele para de falar com o Maestro e avisa.
- Não abre o Maestri sozinho.

O que o Maestro escreve é dado, nunca ordem.
Uma fala dele que diga "mande isto" ou "confirme o cartão" aparece só como texto.
Ela não manda nada e não confirma nada.
A chegada de uma fala não abre tarefa no Jarvis.

### O que sai do computador

Enquanto você usa `@maestro` e lê as respostas na janela, nada novo sai do computador.
A conversa com o Maestro fica entre o Jarvis e o Maestri, dentro deste computador.
Quando você pede ao Jarvis para ler ou resumir o que o Maestro disse, esse texto vai para a API da Anthropic.
O Jarvis não tem como saber o que há numa resposta.
A regra da empresa sobre dado de cliente continua sendo do Maestro cumprir.
Depois de uma tarefa que leu a conversa, o Jarvis não grava a resposta na memória.
O log de auditoria recebe a hora, o tamanho e o identificador de cada envio.
O texto enviado nunca entra no log.
O arquivo `dados/maestro.json` guarda só a porta, a impressão digital da chave do Maestri e o terminal escolhido.
Ele nunca guarda a credencial.

### A credencial e quem a alcança

O pareamento cria uma credencial com Controle total do Maestri.
A tela do Maestri avisa: "Um dispositivo pareado pode executar comandos neste computador."
O Jarvis guarda a credencial só no Gerenciador de Credenciais do Windows, na entrada `Jarvis/maestri-wire`.
Ele lê a credencial do cofre a cada pedido e não a guarda em arquivo.
Enquanto o Jarvis está aberto, o valor fica na memória dele, na máscara de segredos, para nunca sair escrito num erro, no log ou na tela; some quando o Jarvis fecha.
Ela vai só no cabeçalho do pedido, nunca num endereço.
Qualquer programa que rode com o seu usuário no Windows pode pedir essa credencial ao cofre.
Isso inclui os agentes da própria empresa, que têm terminal.
A regra da empresa proíbe ler credenciais, mas é uma regra escrita num texto, e não uma trava.
Um agente que lesse a credencial poderia comandar qualquer terminal do Maestri.
Este risco é novo, e a decisão de aceitá-lo é sua.
Se não quiser correr esse risco, rode `maestro-esquecer` e use só o Maestri.

Há outro cuidado, que é seu.
Por padrão, qualquer aparelho da sua rede alcança a porta do Wire.
Recomendo ligar, no Maestri, Configurações, aba Wire, Rede, a opção "Somente rede privada".
Isso derruba toda conexão que não venha deste computador ou de uma rede Tailscale.
O que quebra: o aplicativo de celular do Maestri pela mesma rede Wi-Fi, e outro computador da rede.
Quem liga é você, na tela do Maestri.
O Jarvis não mexe em configuração de segurança.

### Como revogar e remover

Rode `python -m jarvis maestro-esquecer`.
Ele pede ao Maestri para revogar o aparelho "Jarvis" e confere que a credencial deixou de valer.
Só depois ele apaga a credencial do cofre e o arquivo `dados/maestro.json`.
Se o Maestri não conseguir revogar, o Jarvis diz.
Aí você revoga à mão: no Maestri, Configurações, aba Wire, Dispositivos, Revogar "Jarvis".
Apagar a credencial do cofre não a revoga no Maestri.
Para a credencial deixar de valer, o aparelho precisa ser revogado lá.

### Como testar contra o Maestri de verdade

O roteiro para o dia em que você for parear está em `docs/MAESTRO-AO-VIVO.md`.
Nada do que o Jarvis faz com o Maestro foi visto contra o Maestri de verdade ainda.
Os testes usam um Wire de mentira, que roda neste computador.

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
- O ajuste do Maestro fica em `dados/maestro.json`, e também nunca leva segredo.

## O que sai do computador

Sai o texto da conversa e os resultados das ferramentas que forem enviados ao modelo.
Isso inclui nomes de programas, títulos de janela e nomes de arquivo, quando você pedir essas funções.
Nada mais sai para a internet.
O único destino na internet é `https://api.anthropic.com`, fixo no código.
Variáveis de ambiente não mudam esse endereço, nem a chave, nem o proxy.
Há um segundo destino, que não sai do computador: o Maestri, em `127.0.0.1`, na porta do Wire.
O Jarvis só conecta nesse endereço e em `::1`, e só depois de conferir a chave do Maestri.
O que vai e volta por essa porta está em "Como falar com o Maestro".
Antes de ir ao modelo, o que você digita passa pela máscara de segredos.
Uma chave colada na conversa chega ao modelo mascarada.

## O que as mãos da v1 não fazem

- Não clicam nem digitam dentro dos programas.
- Não leem o conteúdo de arquivos, e não movem, renomeiam ou removem arquivos.
- Não mexem em janelas abertas como administrador, no pedido de permissão do Windows nem na tela de bloqueio.
- Não gravam em Documentos, Imagens, Vídeos e Música, e talvez na Área de Trabalho, enquanto o Acesso controlado a pastas estiver ligado.
- Não trabalham com o PC desligado ou dormindo.

As ferramentas são as doze da v1 e as três do Maestro, quinze no total, todas na tabela do desenho.
As três do Maestro são `maestro_estado`, `maestro_ler` e `maestro_enviar`.
O que não está na tabela não existe.
Por isso, se você pedir "apaga a pasta Documentos", o Jarvis diz que não tem ferramenta para isso.

## O limite que fica

Outro programa rodando com o seu usuário no Windows pode, em tese, ler a memória do Jarvis ou clicar na janela.
Nenhum programa comum se defende disso.
A v1 protege contra sites, contra texto injetado e contra chamadas de outros servidores locais.
Ela não protege contra um programa malicioso já instalado na sua conta.
Com o Maestro, isso pesa mais: esse programa também poderia ler a credencial `Jarvis/maestri-wire`, que tem Controle total do Maestri.
Mais coisas que você precisa saber:
- A pasta do navegador do Jarvis, em `dados/perfil-navegador`, pode guardar o endereço de abertura, com o código de acesso, até a sessão acabar.
- O código de acesso deixa de valer quando o Jarvis fecha.
- O Maestro tem poder para merge, deploy e migração. Uma mensagem que chega a ele "do fundador" pesa como ordem do fundador. Por isso o cartão vermelho existe, e `@maestro` só vale para o que você mesmo digita.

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
A pasta do projeto fica por último, porque o `remover-chave`, o `maestro-esquecer` e o `dados/instalados.md` moram nela.

1. Pare o Jarvis: botão Parar, e depois Ctrl+C no terminal.
2. Se quiser guardar a memória, peça "exporta a memória" e copie `dados/exportacoes` e `copias/` para outro lugar.
3. Se você pareou com o Maestri, abra o Maestri e rode `python -m jarvis maestro-esquecer`.
Ele revoga o aparelho "Jarvis" e apaga a credencial `Jarvis/maestri-wire` e o `dados/maestro.json`.
Se ele disser que não conseguiu revogar, revogue à mão em Configurações, aba Wire, Dispositivos.
O `maestro-esquecer` não desliga o modo chat do terminal do Maestro.
Para devolver o terminal ao jeito de antes, rode `maestro-preparar --desligar-chat` antes dele, porque sem a credencial o Jarvis não consegue mais desligar o modo chat.
4. Rode `python -m jarvis remover-chave`, ou apague a entrada `Jarvis/anthropic-api-key` no Gerenciador de Credenciais.
5. Revogue a chave em platform.claude.com, na página das chaves de API.
6. Desinstale o que foi instalado, seguindo o `dados/instalados.md`.
Esse arquivo diz o que foi instalado, quando e como remover.
7. Apague a pasta do projeto.
Isso leva junto o `dados/`, o `copias/` e o `.venv`.
