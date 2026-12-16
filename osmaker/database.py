"""
Camada de banco de dados (SQLite) do OsMaker.

Tudo fica em um único arquivo .db local, sem qualquer acesso à rede.
"""

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

STATUS_OS = ["Orçamento", "Aberta", "Em andamento", "Aguardando peças", "Concluída", "Entregue", "Cancelada"]
TIPOS_ITEM = {"servico": "Serviço", "produto": "Produto"}

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS config (
    chave TEXT PRIMARY KEY,
    valor TEXT
);

CREATE TABLE IF NOT EXISTS clientes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT NOT NULL,
    cpf_cnpj    TEXT,
    rg          TEXT,
    telefone    TEXT,
    celular     TEXT,
    email       TEXT,
    nascimento  TEXT,
    endereco    TEXT,
    cidade      TEXT,
    uf          TEXT,
    cep         TEXT,
    observacoes TEXT,
    criado_em   TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS veiculos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id  INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    placa       TEXT,
    marca       TEXT,
    modelo      TEXT,
    tipo        TEXT,
    ano         TEXT,
    cor         TEXT,
    chassi      TEXT,
    motor       TEXT,
    observacoes TEXT,
    criado_em   TEXT DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_veiculos_cliente ON veiculos(cliente_id);
CREATE INDEX IF NOT EXISTS idx_veiculos_placa ON veiculos(placa);

CREATE TABLE IF NOT EXISTS itens_catalogo (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo        TEXT NOT NULL CHECK (tipo IN ('servico','produto')),
    codigo      TEXT,
    descricao   TEXT NOT NULL,
    unidade     TEXT DEFAULT 'UN',
    preco       REAL NOT NULL DEFAULT 0,
    ativo       INTEGER NOT NULL DEFAULT 1,
    observacoes TEXT
);

CREATE TABLE IF NOT EXISTS ordens (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    numero           TEXT NOT NULL UNIQUE,
    cliente_id       INTEGER NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    veiculo_id       INTEGER REFERENCES veiculos(id) ON DELETE RESTRICT,
    data_abertura    TEXT NOT NULL,
    data_conclusao   TEXT,
    status           TEXT NOT NULL DEFAULT 'Aberta',
    km               TEXT,
    defeito_relatado TEXT,
    observacoes      TEXT,
    desconto         REAL NOT NULL DEFAULT 0,
    total_servicos   REAL NOT NULL DEFAULT 0,
    total_produtos   REAL NOT NULL DEFAULT 0,
    total_geral      REAL NOT NULL DEFAULT 0,
    -- cópia dos dados de cliente/veículo no momento da OS (histórico fiel)
    snapshot_json    TEXT,
    criado_em        TEXT DEFAULT (datetime('now','localtime')),
    atualizado_em    TEXT
);
CREATE INDEX IF NOT EXISTS idx_ordens_cliente ON ordens(cliente_id);
CREATE INDEX IF NOT EXISTS idx_ordens_veiculo ON ordens(veiculo_id);

CREATE TABLE IF NOT EXISTS ordem_itens (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ordem_id       INTEGER NOT NULL REFERENCES ordens(id) ON DELETE CASCADE,
    tipo           TEXT NOT NULL CHECK (tipo IN ('servico','produto')),
    item_id        INTEGER REFERENCES itens_catalogo(id) ON DELETE SET NULL,
    codigo         TEXT,
    descricao      TEXT NOT NULL,
    quantidade     REAL NOT NULL DEFAULT 1,
    valor_unitario REAL NOT NULL DEFAULT 0,
    valor_total    REAL NOT NULL DEFAULT 0,
    posicao        INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_ordem_itens_ordem ON ordem_itens(ordem_id);
"""

CONFIG_PADRAO = {
    "oficina_nome": "Minha Oficina",
    "oficina_cnpj": "",
    "oficina_endereco": "",
    "oficina_cidade": "",
    "oficina_telefone": "",
    "oficina_email": "",
    "pdf_pasta": "",
    "pdf_texto_rodape": "Garantia de 90 dias para serviços executados, conforme Código de Defesa do Consumidor.",
    "assinatura_oficina": "RESPONSÁVEL PELA OFICINA",
    "assinatura_cliente": "DE ACORDO / PROPRIETÁRIO",
    "verificar_atualizacoes": "1",
}


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, caminho):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.caminho))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        for k, v in CONFIG_PADRAO.items():
            self.conn.execute("INSERT OR IGNORE INTO config(chave, valor) VALUES (?, ?)", (k, v))
        self.conn.commit()
        self._migrar_tabela_antiga()

    def fechar(self):
        self.conn.close()

    # ------------------------------------------------------------ util
    def _q(self, sql, params=()):
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def _q1(self, sql, params=()):
        r = self.conn.execute(sql, params).fetchone()
        return dict(r) if r else None

    def backup(self, destino):
        """Copia o banco inteiro (consistente) para outro arquivo."""
        dst = sqlite3.connect(str(destino))
        with dst:
            self.conn.backup(dst)
        dst.close()

    # ------------------------------------------------------------ config
    def get_config(self):
        return {r["chave"]: r["valor"] or "" for r in self._q("SELECT chave, valor FROM config")}

    def set_config(self, valores: dict):
        with self.conn:
            for k, v in valores.items():
                self.conn.execute(
                    "INSERT INTO config(chave, valor) VALUES (?, ?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (k, v))

    # ------------------------------------------------------------ clientes
    CAMPOS_CLIENTE = ["nome", "cpf_cnpj", "rg", "telefone", "celular", "email", "nascimento",
                      "endereco", "cidade", "uf", "cep", "observacoes"]

    def listar_clientes(self, busca=""):
        busca = f"%{busca.strip()}%"
        return self._q(
            """
            SELECT c.*,
                   (SELECT COUNT(*) FROM veiculos v WHERE v.cliente_id = c.id) AS qtd_veiculos,
                   (SELECT COUNT(*) FROM ordens o WHERE o.cliente_id = c.id)   AS qtd_ordens,
                   (SELECT group_concat(v.placa, ', ') FROM veiculos v WHERE v.cliente_id = c.id) AS placas
            FROM clientes c
            WHERE c.nome LIKE ? OR IFNULL(c.cpf_cnpj,'') LIKE ? OR IFNULL(c.telefone,'') LIKE ?
               OR IFNULL(c.celular,'') LIKE ?
               OR EXISTS (SELECT 1 FROM veiculos v WHERE v.cliente_id = c.id AND v.placa LIKE ?)
            ORDER BY c.nome COLLATE NOCASE
            """, (busca, busca, busca, busca, busca))

    def obter_cliente(self, cliente_id):
        return self._q1("SELECT * FROM clientes WHERE id=?", (cliente_id,))

    def salvar_cliente(self, dados: dict, cliente_id=None):
        if not (dados.get("nome") or "").strip():
            raise ValueError("O nome do cliente é obrigatório.")
        valores = [(dados.get(c) or "").strip() if isinstance(dados.get(c), str) else dados.get(c)
                   for c in self.CAMPOS_CLIENTE]
        with self.conn:
            if cliente_id:
                sets = ", ".join(f"{c}=?" for c in self.CAMPOS_CLIENTE)
                self.conn.execute(f"UPDATE clientes SET {sets} WHERE id=?", valores + [cliente_id])
                return cliente_id
            cols = ", ".join(self.CAMPOS_CLIENTE)
            ph = ", ".join("?" for _ in self.CAMPOS_CLIENTE)
            return self.conn.execute(f"INSERT INTO clientes ({cols}) VALUES ({ph})", valores).lastrowid

    def excluir_cliente(self, cliente_id):
        n = self._q1("SELECT COUNT(*) n FROM ordens WHERE cliente_id=?", (cliente_id,))["n"]
        if n:
            raise ValueError(f"Este cliente possui {n} ordem(ns) de serviço e não pode ser excluído.")
        with self.conn:
            self.conn.execute("DELETE FROM veiculos WHERE cliente_id=?", (cliente_id,))
            self.conn.execute("DELETE FROM clientes WHERE id=?", (cliente_id,))

    # ------------------------------------------------------------ veículos
    CAMPOS_VEICULO = ["cliente_id", "placa", "marca", "modelo", "tipo", "ano", "cor", "chassi",
                      "motor", "observacoes"]

    def listar_veiculos(self, cliente_id=None, busca=""):
        sql = """
            SELECT v.*, c.nome AS cliente_nome,
                   (SELECT COUNT(*) FROM ordens o WHERE o.veiculo_id = v.id) AS qtd_ordens
            FROM veiculos v JOIN clientes c ON c.id = v.cliente_id
            WHERE 1=1"""
        params = []
        if cliente_id:
            sql += " AND v.cliente_id = ?"
            params.append(cliente_id)
        if busca.strip():
            b = f"%{busca.strip()}%"
            sql += " AND (v.placa LIKE ? OR v.modelo LIKE ? OR v.marca LIKE ? OR c.nome LIKE ?)"
            params += [b, b, b, b]
        sql += " ORDER BY v.placa"
        return self._q(sql, params)

    def obter_veiculo(self, veiculo_id):
        return self._q1("SELECT * FROM veiculos WHERE id=?", (veiculo_id,))

    @staticmethod
    def normalizar_placa(placa):
        return "".join(ch for ch in (placa or "").upper() if ch.isalnum())

    def salvar_veiculo(self, dados: dict, veiculo_id=None):
        if not dados.get("cliente_id"):
            raise ValueError("Selecione o cliente dono do veículo.")
        dados = dict(dados)
        dados["placa"] = self.normalizar_placa(dados.get("placa"))
        if dados["placa"]:
            dup = self._q1("SELECT v.id, c.nome FROM veiculos v JOIN clientes c ON c.id=v.cliente_id "
                           "WHERE v.placa=? AND v.id<>?", (dados["placa"], veiculo_id or 0))
            if dup:
                raise ValueError(f"A placa {dados['placa']} já está cadastrada para {dup['nome']}.")
        valores = [dados.get(c) for c in self.CAMPOS_VEICULO]
        with self.conn:
            if veiculo_id:
                sets = ", ".join(f"{c}=?" for c in self.CAMPOS_VEICULO)
                self.conn.execute(f"UPDATE veiculos SET {sets} WHERE id=?", valores + [veiculo_id])
                return veiculo_id
            cols = ", ".join(self.CAMPOS_VEICULO)
            ph = ", ".join("?" for _ in self.CAMPOS_VEICULO)
            return self.conn.execute(f"INSERT INTO veiculos ({cols}) VALUES ({ph})", valores).lastrowid

    def excluir_veiculo(self, veiculo_id):
        n = self._q1("SELECT COUNT(*) n FROM ordens WHERE veiculo_id=?", (veiculo_id,))["n"]
        if n:
            raise ValueError(f"Este veículo possui {n} ordem(ns) de serviço e não pode ser excluído.")
        with self.conn:
            self.conn.execute("DELETE FROM veiculos WHERE id=?", (veiculo_id,))

    # ------------------------------------------------------------ catálogo
    def listar_itens(self, tipo=None, busca="", somente_ativos=False):
        sql = "SELECT * FROM itens_catalogo WHERE 1=1"
        params = []
        if tipo:
            sql += " AND tipo=?"
            params.append(tipo)
        if somente_ativos:
            sql += " AND ativo=1"
        if busca.strip():
            b = f"%{busca.strip()}%"
            sql += " AND (descricao LIKE ? OR IFNULL(codigo,'') LIKE ?)"
            params += [b, b]
        sql += " ORDER BY tipo DESC, descricao COLLATE NOCASE"
        return self._q(sql, params)

    def obter_item(self, item_id):
        return self._q1("SELECT * FROM itens_catalogo WHERE id=?", (item_id,))

    def salvar_item(self, dados: dict, item_id=None):
        if dados.get("tipo") not in TIPOS_ITEM:
            raise ValueError("Tipo inválido (use serviço ou produto).")
        if not (dados.get("descricao") or "").strip():
            raise ValueError("A descrição é obrigatória.")
        campos = ["tipo", "codigo", "descricao", "unidade", "preco", "ativo", "observacoes"]
        valores = [dados.get(c) for c in campos]
        with self.conn:
            if item_id:
                sets = ", ".join(f"{c}=?" for c in campos)
                self.conn.execute(f"UPDATE itens_catalogo SET {sets} WHERE id=?", valores + [item_id])
                return item_id
            return self.conn.execute(
                f"INSERT INTO itens_catalogo ({', '.join(campos)}) VALUES ({', '.join('?' for _ in campos)})",
                valores).lastrowid

    def excluir_item(self, item_id):
        # As OS guardam cópia de descrição/preço, então excluir do catálogo não afeta o histórico.
        with self.conn:
            self.conn.execute("DELETE FROM itens_catalogo WHERE id=?", (item_id,))

    # ------------------------------------------------------------ ordens
    def proximo_numero(self):
        r = self._q1("SELECT MAX(CAST(numero AS INTEGER)) m FROM ordens WHERE numero GLOB '[0-9]*'")
        return f"{(r['m'] or 0) + 1:06d}"

    def listar_ordens(self, busca="", status=None, data_ini=None, data_fim=None,
                      cliente_id=None, veiculo_id=None):
        sql = """
            SELECT o.id, o.numero, o.data_abertura, o.data_conclusao, o.status, o.total_geral,
                   o.cliente_id, o.veiculo_id, c.nome AS cliente_nome,
                   v.placa, v.marca, v.modelo
            FROM ordens o
            JOIN clientes c ON c.id = o.cliente_id
            LEFT JOIN veiculos v ON v.id = o.veiculo_id
            WHERE 1=1"""
        params = []
        if busca.strip():
            b = f"%{busca.strip()}%"
            sql += (" AND (o.numero LIKE ? OR c.nome LIKE ? OR IFNULL(v.placa,'') LIKE ? "
                    "OR IFNULL(v.modelo,'') LIKE ? OR IFNULL(o.defeito_relatado,'') LIKE ?)")
            params += [b, b, b, b, b]
        if status:
            sql += " AND o.status = ?"
            params.append(status)
        if data_ini:
            sql += " AND date(o.data_abertura) >= date(?)"
            params.append(data_ini)
        if data_fim:
            sql += " AND date(o.data_abertura) <= date(?)"
            params.append(data_fim)
        if cliente_id:
            sql += " AND o.cliente_id = ?"
            params.append(cliente_id)
        if veiculo_id:
            sql += " AND o.veiculo_id = ?"
            params.append(veiculo_id)
        sql += " ORDER BY date(o.data_abertura) DESC, o.id DESC"
        return self._q(sql, params)

    def obter_ordem(self, ordem_id):
        """Retorna a OS completa: dados, itens, cliente e veículo."""
        o = self._q1("SELECT * FROM ordens WHERE id=?", (ordem_id,))
        if not o:
            return None
        o["itens"] = self._q("SELECT * FROM ordem_itens WHERE ordem_id=? ORDER BY tipo DESC, posicao, id",
                             (ordem_id,))
        o["cliente"] = self.obter_cliente(o["cliente_id"]) or {}
        o["veiculo"] = self.obter_veiculo(o["veiculo_id"]) if o["veiculo_id"] else {}
        try:
            o["snapshot"] = json.loads(o.get("snapshot_json") or "{}")
        except ValueError:
            o["snapshot"] = {}
        return o

    @staticmethod
    def calcular_totais(itens, desconto=0.0):
        serv = round(sum(float(i["quantidade"]) * float(i["valor_unitario"])
                         for i in itens if i["tipo"] == "servico"), 2)
        prod = round(sum(float(i["quantidade"]) * float(i["valor_unitario"])
                         for i in itens if i["tipo"] == "produto"), 2)
        return serv, prod, round(serv + prod - float(desconto or 0), 2)

    def salvar_ordem(self, dados: dict, itens: list, ordem_id=None):
        """
        dados: numero, cliente_id, veiculo_id, data_abertura, data_conclusao, status, km,
               defeito_relatado, observacoes, desconto
        itens: lista de dicts com tipo, item_id, codigo, descricao, quantidade, valor_unitario
        """
        if not dados.get("cliente_id"):
            raise ValueError("Selecione o cliente da OS.")
        numero = (dados.get("numero") or "").strip() or self.proximo_numero()
        dup = self._q1("SELECT id FROM ordens WHERE numero=? AND id<>?", (numero, ordem_id or 0))
        if dup:
            raise ValueError(f"Já existe uma OS com o número {numero}.")
        for i in itens:
            if not (i.get("descricao") or "").strip():
                raise ValueError("Todos os itens precisam de descrição.")
            if float(i.get("quantidade") or 0) <= 0:
                raise ValueError(f"Quantidade inválida no item \"{i['descricao']}\".")
        desconto = float(dados.get("desconto") or 0)
        ts, tp, tg = self.calcular_totais(itens, desconto)
        snapshot = json.dumps({
            "cliente": self.obter_cliente(dados["cliente_id"]) or {},
            "veiculo": self.obter_veiculo(dados["veiculo_id"]) if dados.get("veiculo_id") else {},
        }, ensure_ascii=False)
        campos = {
            "numero": numero,
            "cliente_id": dados["cliente_id"],
            "veiculo_id": dados.get("veiculo_id") or None,
            "data_abertura": dados.get("data_abertura") or date.today().isoformat(),
            "data_conclusao": dados.get("data_conclusao") or None,
            "status": dados.get("status") or "Aberta",
            "km": dados.get("km") or "",
            "defeito_relatado": dados.get("defeito_relatado") or "",
            "observacoes": dados.get("observacoes") or "",
            "desconto": desconto,
            "total_servicos": ts,
            "total_produtos": tp,
            "total_geral": tg,
            "snapshot_json": snapshot,
            "atualizado_em": _agora(),
        }
        with self.conn:
            if ordem_id:
                sets = ", ".join(f"{k}=?" for k in campos)
                self.conn.execute(f"UPDATE ordens SET {sets} WHERE id=?", list(campos.values()) + [ordem_id])
                self.conn.execute("DELETE FROM ordem_itens WHERE ordem_id=?", (ordem_id,))
            else:
                ordem_id = self.conn.execute(
                    f"INSERT INTO ordens ({', '.join(campos)}) VALUES ({', '.join('?' for _ in campos)})",
                    list(campos.values())).lastrowid
            for pos, i in enumerate(itens):
                q = float(i.get("quantidade") or 0)
                vu = float(i.get("valor_unitario") or 0)
                self.conn.execute(
                    """INSERT INTO ordem_itens (ordem_id, tipo, item_id, codigo, descricao, quantidade,
                                                valor_unitario, valor_total, posicao)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (ordem_id, i["tipo"], i.get("item_id"), i.get("codigo") or "", i["descricao"].strip(),
                     q, vu, round(q * vu, 2), pos))
        return ordem_id

    def excluir_ordem(self, ordem_id):
        with self.conn:
            self.conn.execute("DELETE FROM ordens WHERE id=?", (ordem_id,))

    def resumo(self):
        return self._q1("""
            SELECT (SELECT COUNT(*) FROM clientes) clientes,
                   (SELECT COUNT(*) FROM veiculos) veiculos,
                   (SELECT COUNT(*) FROM ordens) ordens,
                   (SELECT COUNT(*) FROM ordens WHERE status IN ('Aberta','Em andamento','Aguardando peças')) abertas
        """)

    # ------------------------------------------------------------ migração da versão anterior
    def _migrar_tabela_antiga(self):
        """Importa a tabela 'ordens_servico' da versão 1 (arquivo único), se existir e ainda não migrada."""
        existe = self._q1("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ordens_servico'")
        if not existe or self.get_config().get("migracao_v1") == "ok":
            return
        antigas = self._q("SELECT * FROM ordens_servico ORDER BY id")
        status_map = {"Em Andamento": "Em andamento"}
        for a in antigas:
            nome = (a.get("cliente") or "").strip() or "Cliente sem nome"
            cli = self._q1("SELECT id FROM clientes WHERE nome=?", (nome,))
            cliente_id = cli["id"] if cli else self.salvar_cliente({
                "nome": nome, "rg": a.get("rg"), "cpf_cnpj": a.get("cnpj"), "telefone": a.get("tel"),
                "celular": a.get("cel"), "nascimento": a.get("nasc"), "endereco": a.get("endereco"),
                "cidade": a.get("cidade"), "uf": a.get("uf"), "cep": a.get("cep")})
            veiculo_id = None
            if any(a.get(k) for k in ("placa", "marca", "modelo")):
                placa = self.normalizar_placa(a.get("placa"))
                v = self._q1("SELECT id FROM veiculos WHERE placa=? AND cliente_id=?", (placa, cliente_id)) \
                    if placa else None
                if v:
                    veiculo_id = v["id"]
                else:
                    try:
                        veiculo_id = self.salvar_veiculo({
                            "cliente_id": cliente_id, "placa": placa, "marca": a.get("marca"),
                            "modelo": a.get("modelo"), "tipo": a.get("tipo")})
                    except ValueError:  # placa já existe com outro cliente
                        veiculo_id = self._q1("SELECT id FROM veiculos WHERE placa=?", (placa,))["id"]
            itens = []
            for s in json.loads(a.get("servicos_json") or "[]"):
                s = list(s) + ["", "", "", 0]
                itens.append({"tipo": "servico", "codigo": str(s[1]), "descricao": str(s[2]) or "Serviço",
                              "quantidade": _num(s[0], 1), "valor_unitario": _num(s[3], 0)})
            for p in json.loads(a.get("produtos_json") or "[]"):
                p = list(p) + ["", "", 0]
                itens.append({"tipo": "produto", "codigo": "", "descricao": str(p[1]) or "Produto",
                              "quantidade": _num(p[0], 1), "valor_unitario": _num(p[2], 0)})
            # Na v1 o valor digitado era o total da linha; convertendo para valor unitário.
            for i in itens:
                if i["quantidade"]:
                    i["valor_unitario"] = round(i["valor_unitario"] / i["quantidade"], 4)
            numero = (a.get("os_num") or "").strip() or f"V1-{a['id']}"
            if self._q1("SELECT 1 FROM ordens WHERE numero=?", (numero,)):
                numero = f"{numero}-V1-{a['id']}"
            self.salvar_ordem({
                "numero": numero, "cliente_id": cliente_id, "veiculo_id": veiculo_id,
                "data_abertura": a.get("data"), "status": status_map.get(a.get("status"), a.get("status")),
                "observacoes": a.get("descricao")}, itens)
        self.set_config({"migracao_v1": "ok"})


def _num(v, padrao):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return padrao
