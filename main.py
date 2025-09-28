import os
import sys
# DON'T CHANGE THIS !!!
# A linha abaixo foi removida pois não é mais necessária com a estrutura plana
# sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from datetime import timedelta

# Importar modelos
from models import db
from models.admin_user import AdminUser
from models.company_hierarchy import CompanyHierarchy, Message

# Importar blueprints
from routes.auth import auth_bp
from routes.admin_users import admin_users_bp
from routes.companies import companies_bp
from routes.messages import messages_bp
from routes.reports import reports_bp
from routes.frontend import frontend_bp

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), 'static'))

# Configurações
app.config['SECRET_KEY'] = 'radio-atividade-admin-secret-key-2025'
app.config['JWT_SECRET_KEY'] = 'jwt-secret-string-radio-atividade-2025'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=8)

# ALTERAÇÃO 1: Lógica para usar o banco de dados do Heroku ou o local.
# --------------------------------------------------------------------
# Configuração do banco de dados
DATABASE_URL = os.environ.get('DATABASE_URL')
# Correção para compatibilidade do Heroku Postgres com SQLAlchemy
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# Usa a DATABASE_URL do ambiente (Heroku) se existir, senão, usa o sqlite local.
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL or f"sqlite:///{os.path.join(os.path.dirname(__file__), 'database', 'app.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# --------------------------------------------------------------------

# Inicializar extensões
db.init_app(app)
jwt = JWTManager(app)
CORS(app)

# Registrar blueprints
app.register_blueprint(auth_bp, url_prefix='/admin/api')
app.register_blueprint(admin_users_bp, url_prefix='/admin/api')
app.register_blueprint(companies_bp, url_prefix='/admin/api')
app.register_blueprint(messages_bp, url_prefix='/admin/api')
app.register_blueprint(reports_bp, url_prefix='/admin/api')
app.register_blueprint(frontend_bp)  # Frontend sem prefixo

def init_database():
    """Inicializa o banco de dados com dados padrão"""
    try:
        # Criar todas as tabelas
        db.create_all()
        print("Tabelas criadas com sucesso.")
        
        # Criar empresa padrão se não existir
        if not CompanyHierarchy.query.first():
            default_company = CompanyHierarchy(
                company_name="Empresa Padrão",
                company_code="EMP001",
                address="Endereço da Empresa Padrão",
                phone="(11) 1234-5678",
                email="contato@empresapadrao.com"
            )
            db.session.add(default_company)
            print("Empresa padrão criada.")
        else:
            print("Empresa padrão já existe.")
        
        # Criar usuário super admin se não existir
        super_admin = AdminUser.query.filter_by(username='superadmin').first()
        if not super_admin:
            super_admin = AdminUser(
                username='superadmin',
                email='admin@radioatividade.com',
                full_name='Super Administrador',
                role='super_admin'
            )
            super_admin.set_password('radioatividade2025')
            db.session.add(super_admin)
            print("Super administrador criado com sucesso.")
            print("Username: superadmin")
            print("Password: radioatividade2025")
        else:
            print("Super administrador já existe.")
        
        # Criar algumas mensagens de exemplo se não existirem
        if Message.query.count() == 0:
            company = CompanyHierarchy.query.first()
            if company:
                sample_messages = [
                    Message(
                        content="Esta é uma reclamação de exemplo sobre o atendimento.",
                        category="reclamacao",
                        is_anonymous=True,
                        company_id=company.id,
                        status="pending",
                        priority="normal"
                    ),
                    Message(
                        content="Sugestão para melhorar o processo de comunicação interna.",
                        category="sugestao",
                        is_anonymous=False,
                        sender_name="João Silva",
                        sender_email="joao@empresa.com",
                        company_id=company.id,
                        status="in_progress",
                        priority="high"
                    ),
                    Message(
                        content="Comentário sobre a nova política da empresa.",
                        category="comentario",
                        is_anonymous=True,
                        company_id=company.id,
                        status="resolved",
                        priority="low"
                    ),
                    Message(
                        content="Questão de segurança identificada no setor de produção.",
                        category="seguranca",
                        is_anonymous=False,
                        sender_name="Maria Santos",
                        sender_email="maria@empresa.com",
                        sender_phone="(11) 9876-5432",
                        company_id=company.id,
                        status="pending",
                        priority="urgent"
                    )
                ]
                
                for msg in sample_messages:
                    db.session.add(msg)
                
                print("Mensagens de exemplo criadas.")
        
        db.session.commit()
        
    except Exception as e:
        print(f"Erro durante a inicialização do banco de dados: {e}")
        db.session.rollback()
        raise

# ALTERAÇÃO 2: A inicialização automática do banco de dados foi comentada.
# Vamos executá-la manualmente uma vez pelo Heroku CLI.
# --------------------------------------------------------------------
# # Inicializar banco de dados
# with app.app_context():
#     init_database()
# --------------------------------------------------------------------


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    static_folder_path = app.static_folder
    if static_folder_path is None:
            return "Static folder not configured", 404

    if path != "" and os.path.exists(os.path.join(static_folder_path, path)):
        return send_from_directory(static_folder_path, path)
    else:
        index_path = os.path.join(static_folder_path, 'index.html')
        if os.path.exists(index_path):
            return send_from_directory(static_folder_path, 'index.html')
        else:
            return "index.html not found", 404

# ALTERAÇÃO 3: A execução local foi comentada para produção no Heroku.
# --------------------------------------------------------------------
# if __name__ == '__main__':
#     app.run(host='0.0.0.0', port=5000, debug=True)
# --------------------------------------------------------------------
