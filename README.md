# Painel Administrativo - Rádio Atividade

Sistema completo de administração para o Rádio Atividade com gestão de usuários, empresas, mensagens e relatórios.

## 🚀 Início Rápido

### Instalação

1. **Ative o ambiente virtual:**
```bash
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows
```

2. **Execute a aplicação:**
```bash
python src/main.py
```

3. **Acesse o painel:**
Abra o navegador em: `http://localhost:5000`

### Credenciais Padrão
- **Usuário:** superadmin
- **Senha:** radioatividade2025

## 📋 Funcionalidades

- ✅ Sistema de autenticação com JWT
- ✅ Gestão de usuários administrativos
- ✅ Gestão de empresas e filiais
- ✅ Visualização e gestão de mensagens
- ✅ Dashboard com estatísticas
- ✅ Exportação de relatórios
- ✅ Sistema de auditoria
- ✅ Interface responsiva

## 🛠️ Tecnologias

**Backend:** Flask, SQLAlchemy, JWT  
**Frontend:** React, Tailwind CSS, Recharts  
**Banco:** SQLite (configurável para PostgreSQL/MySQL)

## 📖 Documentação

Consulte o arquivo `PAINEL_ADMINISTRATIVO_RADIO_ATIVIDADE.md` para documentação completa.

## 🔧 Configuração de Produção

```bash
# Instalar Gunicorn
pip install gunicorn

# Executar em produção
gunicorn -w 4 -b 0.0.0.0:5000 src.main:app
```

## 📁 Estrutura

```
src/
├── models/          # Modelos de dados
├── routes/          # APIs REST
├── static/          # Frontend React
├── database/        # Banco SQLite
└── main.py         # Aplicação principal
```

## 🔐 Segurança

- Autenticação JWT
- Controle de acesso por roles
- Logs de auditoria
- Validação de entrada
- Proteção CORS

---

**Desenvolvido para Sistema Rádio Atividade**

