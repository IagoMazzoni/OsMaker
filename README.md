# OsMaker 2.4 — Ordens de Serviço para oficina mecânica

Sistema de mesa (desktop) que funciona **offline**. A única conexão é opcional: ao abrir, ele procura uma versão nova no GitHub
(pode ser desligada em Configurações; sem internet, nada acontece).
Todos os dados ficam em um único arquivo SQLite em `dados/osmaker.db`, na pasta do programa.

## O que ele faz

- **Ordens de serviço**: criar, editar, excluir, buscar (nº, cliente, placa, modelo, defeito), filtrar por status e período.
  Cada OS tem cliente, veículo, KM, defeito relatado, serviços e peças (do catálogo ou avulsos), desconto, observações e status
  (Orçamento, Aberta, Em andamento, Aguardando peças, Concluída, Entregue, Cancelada). Numeração automática sequencial.
- **PDF da OS**: gerado na pasta configurada (padrão `Documentos\OsMaker\PDFs`) e aberto no leitor de PDF do computador.
  Pode ser gerado de novo a qualquer momento para OS antigas.
- **Clientes e veículos**: cadastro completo; um cliente pode ter vários veículos. Ao selecionar um cliente aparecem os veículos dele
  e o **histórico de OS**; ao selecionar um veículo, só as OS daquele veículo.
- **Produtos e serviços**: catálogo com código, descrição, unidade e preço. Itens podem ser desativados sem apagar.
- **Configurações**: dados da oficina que saem no cabeçalho do PDF, textos das assinaturas e rodapé, pasta dos PDFs e **backup** do banco.

A OS guarda uma cópia dos dados do cliente/veículo e dos preços no momento em que foi salva, então mudar o cadastro ou o preço
do catálogo depois não altera OS antigas.

## Atalhos e facilidades de uso

| Atalho | O que faz |
|---|---|
| Ctrl+N | Nova OS (em qualquer tela) |
| Ctrl+F | Vai para a busca da aba atual |
| ↑ ↓ na busca | Anda pela lista sem tirar a mão do teclado |
| Enter | Abre / edita o item selecionado |
| Ctrl+P | Gera o PDF da OS selecionada (ou salva e gera, dentro da OS) |
| Delete | Exclui o selecionado (sempre pede confirmação) |
| F1 a F4 | Troca de aba |
| F5 | Recarrega as listas |
| Ctrl + / Ctrl − | Aumenta / diminui a letra (fica salvo) |
| Dentro da OS: Ctrl+S, Ins, Del, Esc | Salvar, adicionar do catálogo, remover item, fechar |

- Botão direito em qualquer lista mostra as ações disponíveis para a linha.
- Botões que precisam de uma linha selecionada ficam apagados até você selecionar.
- Clique no título de uma coluna para ordenar.
- Status das OS têm cores, e os contadores acima da lista (Aberta, Em andamento…) filtram com um clique.
- Ao fechar uma OS com alterações não salvas, o sistema pergunta se quer salvar.
- Campos com problema ficam destacados em vermelho e recebem o foco.
- CPF/CNPJ e telefones são formatados automaticamente; a placa é digitada sempre em maiúsculas.
- Digitar o nome de um cliente que não existe na OS oferece cadastrá-lo na hora.
- A janela lembra o tamanho, a posição e a última aba usada.
- A aba Configurações avisa quando o último backup tem mais de 7 dias.

## Como rodar (Windows)

1. Instale o Python 3.10 ou mais novo (python.org), marcando **"Add Python to PATH"**.
2. Nesta pasta, rode uma vez: `pip install -r requirements.txt` (é o único passo que precisa de internet).
3. Dê dois cliques em `executar.bat` (ou rode `python main.py`).

Para instalar no computador da oficina **sem Python**, baixe o `OsMaker.exe` da página de Releases do GitHub
(ou gere com `gerar_exe.bat`). Coloque-o numa pasta do usuário, por exemplo `C:\OsMaker\`, e abra. **Não use
`C:\Arquivos de Programas`**: ali o Windows não deixa o programa se atualizar. O banco fica em `C:\OsMaker\dados\`.

## Atalho com a logo

Na primeira vez que o OsMaker.exe abre, ele pergunta se deve criar o atalho "OsMaker" na área de trabalho e no
Menu Iniciar (pergunta uma vez só). Para criar de novo: Configurações → *Criar atalho*. O atalho usa a logo salva em
`dados\OsMaker.ico`, então continua com a logo certa depois das atualizações.

## Atualizações

### Como o sistema se atualiza
1. Ao abrir, o OsMaker.exe consulta a última Release do GitHub (limite de 3 segundos, em segundo plano).
2. Se houver versão mais nova, aparece uma janela com as novidades e os botões **Atualizar agora** e **Depois**.
3. Ao aceitar, ele baixa o novo `.exe`, **confere o SHA-256** (se não bater, nada é alterado), faz uma **cópia do banco**
   em `dados\backups\` e troca o programa: o atual vira `OsMaker_antigo.exe`, o novo assume o nome e é reaberto.
   O antigo é apagado na abertura seguinte.
4. Sem internet a verificação falha em silêncio.

**Pelo pendrive:** copie `OsMaker.exe` **e** `OsMaker.exe.sha256` para o pendrive. No computador da oficina, vá em
Configurações → Atualizações → *Atualizar a partir de arquivo* e escolha o `.exe` do pendrive.

**Importante:** a consulta usa a API pública do GitHub, então o **repositório precisa ser público** (ou as Releases
precisam estar num repositório público). Em repositório privado a verificação sempre volta "sem atualização".

### Como publicar uma nova versão
1. Altere o número em `osmaker/__init__.py` (ex.: `__version__ = "2.3"`).
2. Escreva as novidades em `NOVIDADES.md` (é o texto que aparece na janela de atualização).
3. Faça o commit e crie a tag com o **mesmo número**:
   ```
   git commit -am "Versão 2.3"
   git tag v2.3
   git push
   git push origin v2.3
   ```
4. O GitHub Actions (`.github/workflows/publicar-versao.yml`) gera o `OsMaker.exe` no Windows, calcula o SHA-256 e
   cria a Release. Leva uns 5 minutos; acompanhe na aba **Actions** do repositório.
   Se a tag não bater com `__version__`, a publicação para com erro de propósito.

Sem GitHub Actions, dá para publicar à mão: rode `gerar_exe.bat`, crie a Release em GitHub → Releases → *Draft a new
release* com a tag `v2.3` e anexe `dist\OsMaker.exe` e `dist\OsMaker.exe.sha256`.

## Vindo da versão anterior

Se o arquivo `os_sqlite.db` da versão antiga estiver na mesma pasta que o `main.py`, na primeira execução ele é copiado para
`dados/osmaker.db` e as OS antigas são importadas (clientes e veículos são criados a partir delas). O arquivo antigo não é alterado.
Na versão antiga o valor digitado em cada linha era o total da linha; na importação ele vira valor unitário (total ÷ quantidade).

## Estrutura

```
main.py                 inicia o programa
osmaker/database.py     banco SQLite (tabelas, regras e migração)
osmaker/pdf_generator.py  layout do PDF
osmaker/main_window.py  janela principal e abas
osmaker/dialogs.py      telas de cadastro (cliente, veículo, item, OS)
osmaker/util.py         funções auxiliares
osmaker/atualizacao.py  busca, download, conferência e troca do .exe
osmaker/ui_atualizacao.py  janelas da atualização
```

Tabelas: `clientes`, `veiculos`, `itens_catalogo`, `ordens`, `ordem_itens`, `config`.

## Backup

Aba **Configurações → Fazer cópia de segurança**. Para restaurar, feche o programa e substitua `dados/osmaker.db` pela cópia.
