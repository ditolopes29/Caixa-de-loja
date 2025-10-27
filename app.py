from flask import Flask, render_template, request, redirect, url_for, flash
import os
from datetime import datetime
from database.models import db, Categoria, Produto, SessaoCaixa, Venda, ItemVenda

# Configuração do aplicativo Flask
app = Flask(__name__)
app.config['SECRET_KEY'] = 'uma-chave-secreta-muito-segura'

# Configuração do banco de dados SQLite
base_dir = os.path.abspath(os.path.dirname(__file__))
database_path = os.path.join(base_dir, 'database')
if not os.path.exists(database_path):
    os.makedirs(database_path)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(database_path, 'caixa.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Inicializa o DB com o app
db.init_app(app)

# Rota principal
@app.route('/')
def index():
    sessao_aberta = SessaoCaixa.query.filter_by(data_fechamento=None).first()
    if not sessao_aberta:
        return redirect(url_for('abrir_caixa'))

    # Lógica da página de vendas
    produtos = Produto.query.order_by(Produto.nome).all()
    venda_ativa = Venda.query.filter_by(sessao_caixa_id=sessao_aberta.id, total=0).first() # Supõe que venda com total 0 está em andamento

    return render_template('index.html', sessao=sessao_aberta, produtos=produtos, venda_ativa=venda_ativa)

@app.route('/vendas/nova', methods=['POST'])
def nova_venda():
    sessao_aberta = SessaoCaixa.query.filter_by(data_fechamento=None).first()
    if not sessao_aberta:
        flash('Nenhuma sessão de caixa aberta. Abra o caixa primeiro.', 'danger')
        return redirect(url_for('abrir_caixa'))

    # Verifica se já existe uma venda "aberta" (total 0) para evitar duplicatas
    venda_existente = Venda.query.filter_by(sessao_caixa_id=sessao_aberta.id, total=0).first()
    if not venda_existente:
        nova_venda = Venda(sessao_caixa_id=sessao_aberta.id)
        db.session.add(nova_venda)
        db.session.commit()

    return redirect(url_for('index'))

@app.route('/vendas/adicionar-item', methods=['POST'])
def adicionar_item_venda():
    sessao_aberta = SessaoCaixa.query.filter_by(data_fechamento=None).first()
    venda_ativa = Venda.query.filter_by(sessao_caixa_id=sessao_aberta.id, total=0).first()

    if not venda_ativa:
        flash('Inicie uma nova venda primeiro.', 'warning')
        return redirect(url_for('index'))

    produto_id = int(request.form['produto_id'])
    quantidade = int(request.form['quantidade'])

    produto = Produto.query.get(produto_id)

    # Verifica se o item já está na venda
    item_existente = ItemVenda.query.filter_by(venda_id=venda_ativa.id, produto_id=produto.id).first()
    if item_existente:
        item_existente.quantidade += quantidade
    else:
        novo_item = ItemVenda(
            venda_id=venda_ativa.id,
            produto_id=produto.id,
            quantidade=quantidade,
            preco_unitario=produto.preco
        )
        db.session.add(novo_item)

    db.session.commit()
    return redirect(url_for('index'))


@app.route('/vendas/finalizar', methods=['POST'])
def finalizar_venda():
    sessao_aberta = SessaoCaixa.query.filter_by(data_fechamento=None).first()
    venda_ativa = Venda.query.filter_by(sessao_caixa_id=sessao_aberta.id, total=0).first()

    if not venda_ativa or not venda_ativa.itens:
        flash('Não há itens na venda para finalizar.', 'warning')
        return redirect(url_for('index'))

    taxa_entrega = float(request.form.get('taxa_entrega', 0.0))

    total_venda = sum(item.preco_unitario * item.quantidade for item in venda_ativa.itens)
    venda_ativa.total = total_venda + taxa_entrega
    venda_ativa.taxa_entrega = taxa_entrega

    db.session.commit()
    flash(f'Venda finalizada com sucesso! Total: R$ {venda_ativa.total:.2f}', 'success')
    return redirect(url_for('index'))

# Rota para fechar o caixa
@app.route('/fechar-caixa', methods=['GET', 'POST'])
def fechar_caixa():
    sessao_aberta = SessaoCaixa.query.filter_by(data_fechamento=None).first()
    if not sessao_aberta:
        flash('Nenhum caixa aberto para fechar.', 'warning')
        return redirect(url_for('index'))

    if request.method == 'POST':
        sessao_aberta.valor_final_caixa = float(request.form['valor_final_caixa'])
        sessao_aberta.valor_final_banco = float(request.form['valor_final_banco'])
        sessao_aberta.data_fechamento = datetime.utcnow()
        db.session.commit()
        flash('Caixa fechado com sucesso!', 'success')
        return redirect(url_for('relatorio_fechamento', id=sessao_aberta.id))

    # Calcula os totais para exibir no formulário de fechamento
    vendas_sessao = sessao_aberta.vendas
    total_vendas = sum(v.total for v in vendas_sessao)
    total_entregas = sum(v.taxa_entrega for v in vendas_sessao)

    return render_template('fechar_caixa.html', sessao=sessao_aberta, total_vendas=total_vendas, total_entregas=total_entregas)

# Rota para abrir o caixa
@app.route('/abrir-caixa', methods=['GET', 'POST'])
def abrir_caixa():
    if request.method == 'POST':
        valor_caixa = float(request.form['valor_caixa'])
        valor_banco = float(request.form['valor_banco'])

        sessao_existente = SessaoCaixa.query.filter_by(data_fechamento=None).first()
        if sessao_existente:
            flash('Já existe uma sessão de caixa aberta.', 'warning')
            return redirect(url_for('index'))

        nova_sessao = SessaoCaixa(valor_inicial_caixa=valor_caixa, valor_inicial_banco=valor_banco)
        db.session.add(nova_sessao)
        db.session.commit()
        flash('Caixa aberto com sucesso!', 'success')
        return redirect(url_for('index'))

    return render_template('abrir_caixa.html')

# Rotas para Categorias
@app.route('/categorias', methods=['GET', 'POST'])
def gerenciar_categorias():
    if request.method == 'POST':
        nome_categoria = request.form['nome']
        if nome_categoria:
            nova_categoria = Categoria(nome=nome_categoria)
            db.session.add(nova_categoria)
            db.session.commit()
            flash('Categoria adicionada com sucesso!', 'success')
        else:
            flash('O nome da categoria é obrigatório.', 'danger')
        return redirect(url_for('gerenciar_categorias'))

    categorias = Categoria.query.all()
    return render_template('categorias.html', categorias=categorias)

@app.route('/categorias/editar/<int:id>', methods=['POST'])
def editar_categoria(id):
    categoria = Categoria.query.get_or_404(id)
    novo_nome = request.form['nome']
    if novo_nome:
        categoria.nome = novo_nome
        db.session.commit()
        flash('Categoria atualizada com sucesso!', 'success')
    else:
        flash('O nome da categoria é obrigatório.', 'danger')
    return redirect(url_for('gerenciar_categorias'))

@app.route('/categorias/deletar/<int:id>', methods=['POST'])
def deletar_categoria(id):
    categoria = Categoria.query.get_or_404(id)
    # Verifica se a categoria tem produtos associados
    if categoria.produtos:
        flash('Não é possível deletar uma categoria que contém produtos.', 'danger')
    else:
        db.session.delete(categoria)
        db.session.commit()
        flash('Categoria deletada com sucesso!', 'success')
    return redirect(url_for('gerenciar_categorias'))

# Rotas para Produtos
@app.route('/produtos', methods=['GET', 'POST'])
def gerenciar_produtos():
    if request.method == 'POST':
        nome = request.form['nome']
        descricao = request.form['descricao']
        preco = float(request.form['preco'])
        categoria_id = int(request.form['categoria_id'])

        novo_produto = Produto(nome=nome, descricao=descricao, preco=preco, categoria_id=categoria_id)
        db.session.add(novo_produto)
        db.session.commit()
        flash('Produto adicionado com sucesso!', 'success')
        return redirect(url_for('gerenciar_produtos'))

    produtos = Produto.query.all()
    categorias = Categoria.query.all()
    return render_template('produtos.html', produtos=produtos, categorias=categorias)

@app.route('/produtos/editar/<int:id>', methods=['POST'])
def editar_produto(id):
    produto = Produto.query.get_or_404(id)
    produto.nome = request.form['nome']
    produto.descricao = request.form['descricao']
    produto.preco = float(request.form['preco'])
    produto.categoria_id = int(request.form['categoria_id'])
    db.session.commit()
    flash('Produto atualizado com sucesso!', 'success')
    return redirect(url_for('gerenciar_produtos'))

@app.route('/produtos/deletar/<int:id>', methods=['POST'])
def deletar_produto(id):
    produto = Produto.query.get_or_404(id)
    db.session.delete(produto)
    db.session.commit()
    flash('Produto deletado com sucesso!', 'success')
    return redirect(url_for('gerenciar_produtos'))

# Rotas para Relatórios
@app.route('/relatorio/fechamento/<int:id>')
def relatorio_fechamento(id):
    sessao = SessaoCaixa.query.get_or_404(id)
    vendas = Venda.query.filter_by(sessao_caixa_id=id).all()
    total_vendas = sum(v.total for v in vendas)
    total_entregas = sum(v.taxa_entrega for v in vendas)

    return render_template('relatorio_fechamento.html',
                           sessao=sessao,
                           vendas=vendas,
                           total_vendas=total_vendas,
                           total_entregas=total_entregas)

@app.route('/relatorios', methods=['GET'])
def relatorios():
    data_inicio_str = request.args.get('data_inicio')
    data_fim_str = request.args.get('data_fim')

    vendas_filtradas = []
    total_geral = 0
    total_entregas_geral = 0

    if data_inicio_str and data_fim_str:
        data_inicio = datetime.strptime(data_inicio_str, '%Y-%m-%d')
        data_fim = datetime.strptime(data_fim_str, '%Y-%m-%d')

        vendas_filtradas = Venda.query.filter(Venda.data.between(data_inicio, data_fim)).order_by(Venda.data.desc()).all()
        total_geral = sum(v.total for v in vendas_filtradas)
        total_entregas_geral = sum(v.taxa_entrega for v in vendas_filtradas)

    return render_template('relatorios.html',
                           vendas=vendas_filtradas,
                           total_geral=total_geral,
                           total_entregas_geral=total_entregas_geral,
                           data_inicio=data_inicio_str,
                           data_fim=data_fim_str)


if __name__ == '__main__':
    with app.app_context():
        # Cria as tabelas do banco de dados se não existirem
        db.create_all()
    app.run(debug=True)
