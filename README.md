# OsMaker 2.1 — Ordens de Serviço para oficina mecânica

Sistema de mesa (desktop) que roda **100% offline**: nenhum acesso à internet ou rede.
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

Para instalar no computador da oficina **sem Python e sem internet**, rode `gerar_exe.bat` em um computador com internet;
ele cria a pasta `dist\OsMaker`. Copie essa pasta para o computador da oficina e abra `OsMaker.exe`.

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
```

Tabelas: `clientes`, `veiculos`, `itens_catalogo`, `ordens`, `ordem_itens`, `config`.

## Backup

Aba **Configurações → Fazer cópia de segurança**. Para restaurar, feche o programa e substitua `dados/osmaker.db` pela cópia.
