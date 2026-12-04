from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
import secrets
from functools import wraps
import config  # Importa as configurações do cliente

app = Flask(__name__)

# ==============================================================================
# GERENCIAMENTO AUTOMÁTICO DA CHAVE DE CRIPTOGRAFIA (SECRET_KEY)
# ==============================================================================
def obter_chave_seguranca():
    chave_cfg = getattr(config, "CHAVE_SEGURANCA", "AUTO")
    if chave_cfg and chave_cfg not in ("AUTO", "chave-secreta-unica-desta-loja-2026"):
        return chave_cfg

    arquivo_chave = ".secret_key"
    if os.path.exists(arquivo_chave):
        with open(arquivo_chave, "r", encoding="utf-8") as f:
            chave_salva = f.read().strip()
            if chave_salva:
                return chave_salva

    nova_chave = secrets.token_hex(32)
    with open(arquivo_chave, "w", encoding="utf-8") as f:
        f.write(nova_chave)
    return nova_chave

app.secret_key = obter_chave_seguranca()

# ==============================================================================
# INJEÇÃO AUTOMÁTICA DAS CONFIGURAÇÕES EM TODOS OS TEMPLATES HTML
# ==============================================================================
@app.context_processor
def injetar_configuracoes():
    return dict(cfg=config)

# ==============================================================================
# CONEXÃO COM O BANCO DE DADOS E INICIALIZAÇÃO AUTOMÁTICA
# ==============================================================================
def get_db():
    conn = sqlite3.connect(config.NOME_BANCO_DADOS)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente TEXT NOT NULL,
                whatsapp TEXT,
                produto TEXT NOT NULL,
                valor_total REAL NOT NULL,
                valor_pago REAL DEFAULT 0,
                data_entrega TEXT NOT NULL,
                urgente INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Aguardando Pagamento',
                observacoes TEXT
            )
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS estoque (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item TEXT NOT NULL,
                quantidade INTEGER NOT NULL,
                minimo INTEGER DEFAULT 5,
                custo_unitario REAL DEFAULT 0
            )
        ''')

# Garante que o banco e as tabelas existam mesmo rodando via WSGI/Gunicorn
init_db()

# ==============================================================================
# PROTEÇÃO DE LOGIN (USA USUÁRIO E SENHA DO CONFIG.PY)
# ==============================================================================
def login_obrigatorio(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logado'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==============================================================================
# PÁGINA INICIAL (INDEX)
# ==============================================================================
@app.route('/')
def index():
    if session.get('logado'):
        return redirect(url_for('painel'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logado'):
        return redirect(url_for('painel'))
    if request.method == 'POST':
        usuario = request.form.get('usuario')
        senha = request.form.get('senha')
        if usuario == config.USUARIO_ADMIN and senha == config.SENHA_ADMIN:
            session['logado'] = True
            return redirect(url_for('painel'))
        else:
            flash('Usuário ou senha incorretos.', 'erro')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ==============================================================================
# ROTAS DO SISTEMA (PEDIDOS)
# ==============================================================================
@app.route('/painel')
@login_obrigatorio
def painel():
    db = get_db()
    pedidos = db.execute('SELECT * FROM pedidos ORDER BY data_entrega ASC').fetchall()
    return render_template('painel.html', pedidos=pedidos)

@app.route('/novo_pedido', methods=['POST'])
@login_obrigatorio
def novo_pedido():
    cliente = request.form['cliente']
    whatsapp = request.form['whatsapp']
    produto = request.form['produto']
    valor_base = float(request.form['valor_total'])
    urgente = 1 if request.form.get('urgente') else 0

    if urgente:
        valor_total = valor_base * (1 + (config.TAXA_URGENCIA_PERCENTUAL / 100))
    else:
        valor_total = valor_base

    valor_pago = float(request.form.get('valor_pago', 0))
    data_entrega = request.form['data_entrega']
    observacoes = request.form.get('observacoes', '')

    db = get_db()
    db.execute('''
        INSERT INTO pedidos (cliente, whatsapp, produto, valor_total, valor_pago, data_entrega, urgente, observacoes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (cliente, whatsapp, produto, valor_total, valor_pago, data_entrega, urgente, observacoes))
    db.commit()
    return redirect(url_for('painel'))

@app.route('/atualizar_status/<int:id>', methods=['POST'])
@login_obrigatorio
def atualizar_status(id):
    novo_status = request.form['status']
    db = get_db()
    db.execute('UPDATE pedidos SET status = ? WHERE id = ?', (novo_status, id))
    db.commit()
    return redirect(url_for('painel'))

@app.route('/quitar_pedido/<int:id>', methods=['POST'])
@login_obrigatorio
def quitar_pedido(id):
    db = get_db()
    db.execute('UPDATE pedidos SET valor_pago = valor_total WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('painel'))

@app.route('/excluir_pedido/<int:id>', methods=['POST'])
@login_obrigatorio
def excluir_pedido(id):
    db = get_db()
    db.execute('DELETE FROM pedidos WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('painel'))

# ==============================================================================
# ROTAS DE ESTOQUE & COMPRAS
# ==============================================================================
@app.route('/estoque')
@login_obrigatorio
def estoque():
    db = get_db()
    itens = db.execute('SELECT * FROM estoque ORDER BY item ASC').fetchall()
    return render_template('estoque.html', itens=itens)

@app.route('/novo_item_estoque', methods=['POST'])
@login_obrigatorio
def novo_item_estoque():
    item = request.form['item']
    quantidade = int(request.form['quantidade'])
    minimo = int(request.form.get('minimo', 5))
    custo_unitario = float(request.form.get('custo_unitario', 0))

    db = get_db()
    db.execute('''
        INSERT INTO estoque (item, quantidade, minimo, custo_unitario)
        VALUES (?, ?, ?, ?)
    ''', (item, quantidade, minimo, custo_unitario))
    db.commit()
    return redirect(url_for('estoque'))

@app.route('/ajustar_estoque/<int:id>/<acao>', methods=['POST'])
@login_obrigatorio
def ajustar_estoque(id, acao):
    db = get_db()
    if acao == 'mais':
        db.execute('UPDATE estoque SET quantidade = quantidade + 1 WHERE id = ?', (id,))
    elif acao == 'menos':
        db.execute('UPDATE estoque SET quantidade = MAX(0, quantidade - 1) WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('estoque'))

@app.route('/excluir_estoque/<int:id>', methods=['POST'])
@login_obrigatorio
def excluir_estoque(id):
    db = get_db()
    db.execute('DELETE FROM estoque WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('estoque'))

if __name__ == '__main__':
    app.run(debug=True)
