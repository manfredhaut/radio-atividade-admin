# setup_database.py

import sys

# Adiciona a pasta 'src' ao caminho de busca do Python
# para que possamos importar o pacote 'app'
sys.path.append('src')

try:
    # Tenta importar as variáveis necessárias de dentro do pacote 'app'
    from app import app, db
    print("Módulos 'app' e 'db' importados com sucesso de 'src/app'.")

    # Entra no contexto da aplicação e cria todas as tabelas
    with app.app_context():
        db.create_all()
    
    print("Comando db.create_all() executado.")
    print("Banco de dados configurado com sucesso!")

except ImportError as e:
    print(f"Erro de importação: {e}")
    print("Não foi possível encontrar o pacote 'app'. Verifique a estrutura do projeto.")
except Exception as e:
    print(f"Ocorreu um erro inesperado: {e}")

