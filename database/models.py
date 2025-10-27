from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Categoria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False, unique=True)
    produtos = db.relationship('Produto', backref='categoria', lazy=True)

    def __repr__(self):
        return f'<Categoria {self.nome}>'

class Produto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    descricao = db.Column(db.String(200), nullable=True)
    preco = db.Column(db.Float, nullable=False)
    categoria_id = db.Column(db.Integer, db.ForeignKey('categoria.id'), nullable=False)

    def __repr__(self):
        return f'<Produto {self.nome}>'

class SessaoCaixa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data_abertura = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    data_fechamento = db.Column(db.DateTime, nullable=True)
    valor_inicial_caixa = db.Column(db.Float, nullable=False)
    valor_inicial_banco = db.Column(db.Float, nullable=False)
    valor_final_caixa = db.Column(db.Float, nullable=True)
    valor_final_banco = db.Column(db.Float, nullable=True)
    vendas = db.relationship('Venda', backref='sessao_caixa', lazy=True)

    def __repr__(self):
        return f'<SessaoCaixa {self.id}>'

class Venda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    data = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    taxa_entrega = db.Column(db.Float, nullable=False, default=0.0)
    total = db.Column(db.Float, nullable=False, default=0.0)
    sessao_caixa_id = db.Column(db.Integer, db.ForeignKey('sessao_caixa.id'), nullable=False)
    itens = db.relationship('ItemVenda', backref='venda', lazy=True, cascade="all, delete-orphan")

    def __repr__(self):
        return f'<Venda {self.id}>'

class ItemVenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venda_id = db.Column(db.Integer, db.ForeignKey('venda.id'), nullable=False)
    produto_id = db.Column(db.Integer, db.ForeignKey('produto.id'), nullable=False)
    quantidade = db.Column(db.Integer, nullable=False, default=1)
    preco_unitario = db.Column(db.Float, nullable=False)
    produto = db.relationship('Produto')

    def __repr__(self):
        return f'<ItemVenda Venda:{self.venda_id} Produto:{self.produto_id}>'
