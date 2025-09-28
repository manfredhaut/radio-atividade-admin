# seed.py (VERSÃO FINAL E ROBUSTA)
from __init__ import create_app, db
from models.admin_user import AdminUser

# Cria uma instância da aplicação para ter o contexto do banco de dados
app = create_app()

with app.app_context():
    print("Iniciando o script para popular o banco de dados...")

    # Verifica se o superadmin já existe
    existing_user = db.session.execute(db.select(AdminUser).filter_by(username='superadmin')).scalar_one_or_none()

    if existing_user:
        print("Usuário 'superadmin' já existe. Resetando a senha para garantir consistência.")
        existing_user.set_password('radioatividade2025')
        print("Senha do 'superadmin' resetada com sucesso.")
    else:
        print("Usuário 'superadmin' não encontrado. Criando...")
        new_superadmin = AdminUser(
            username='superadmin',
            email='superadmin@example.com',
            full_name='Super Admin'
        )
        new_superadmin.set_password('radioatividade2025')
        db.session.add(new_superadmin)
        print("Usuário 'superadmin' criado com sucesso.")

    db.session.commit()
    print("Alterações salvas no banco de dados.")

print("Script finalizado.")
