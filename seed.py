# seed.py (VERSÃO CORRIGIDA)
from app import app, db
from models.admin_user import AdminUser

with app.app_context():
    print("Iniciando o script para popular o banco de dados...")

    # Verifica se o superadmin já existe
    existing_user = db.session.execute(db.select(AdminUser).filter_by(username='superadmin')).scalar_one_or_none()

    if existing_user:
        print("Usuário 'superadmin' já existe. Vamos resetar a senha para garantir consistência.")
        # Usa o método do próprio modelo para definir a senha
        existing_user.set_password('radioatividade2025')
        print("Senha do 'superadmin' resetada com sucesso.")
    else:
        print("Usuário 'superadmin' não encontrado. Criando...")
        # Cria a nova instância do usuário
        new_superadmin = AdminUser(
            username='superadmin',
            email='superadmin@example.com', # Adicionando um email de placeholder
            full_name='Super Admin' # Adicionando um nome de placeholder
        )
        # Usa o método do próprio modelo para definir a senha
        new_superadmin.set_password('radioatividade2025')
        
        # Adiciona ao banco de dados
        db.session.add(new_superadmin)
        print("Usuário 'superadmin' criado com sucesso.")

    # Salva as alterações no banco de dados
    db.session.commit()
    print("Alterações salvas no banco de dados.")

print("Script finalizado.")
