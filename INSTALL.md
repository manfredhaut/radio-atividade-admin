# Guia de Instalação - Painel Administrativo Rádio Atividade

## Pré-requisitos

- Python 3.8 ou superior
- pip (gerenciador de pacotes Python)

## Instalação Passo a Passo

### 1. Preparação do Ambiente

```bash
# Navegue até o diretório do projeto
cd radio-atividade-admin

# Ative o ambiente virtual (já criado)
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows
```

### 2. Verificação das Dependências

As dependências já estão instaladas no ambiente virtual. Para verificar:

```bash
pip list
```

### 3. Execução da Aplicação

```bash
# Execute o servidor
python src/main.py
```

Você verá uma saída similar a:
```
Tabelas criadas com sucesso.
Empresa padrão criada.
Super administrador criado com sucesso.
Username: superadmin
Password: radioatividade2025
 * Running on http://127.0.0.1:5000
```

### 4. Acesso ao Sistema

1. Abra seu navegador
2. Acesse: `http://localhost:5000`
3. Use as credenciais:
   - **Usuário:** superadmin
   - **Senha:** radioatividade2025

## Configuração de Produção

### Usando Gunicorn (Recomendado)

```bash
# Instalar Gunicorn
pip install gunicorn

# Executar em produção
gunicorn -w 4 -b 0.0.0.0:5000 src.main:app
```

### Configuração com Nginx (Opcional)

```nginx
server {
    listen 80;
    server_name seu-dominio.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Variáveis de Ambiente

Crie um arquivo `.env`:

```env
SECRET_KEY=sua_chave_secreta_forte
JWT_SECRET_KEY=sua_chave_jwt_secreta
FLASK_ENV=production
```

## Troubleshooting

### Problema: Erro de permissão no banco de dados
**Solução:** Verifique se o diretório `src/database/` tem permissões de escrita.

### Problema: Porta 5000 já em uso
**Solução:** Altere a porta no arquivo `src/main.py` ou pare o processo que está usando a porta.

### Problema: Módulos não encontrados
**Solução:** Certifique-se de que o ambiente virtual está ativado e as dependências instaladas.

## Backup

### Backup do Banco de Dados
```bash
cp src/database/app.db backup/app_$(date +%Y%m%d_%H%M%S).db
```

### Backup Completo
```bash
tar -czf backup_painel_$(date +%Y%m%d_%H%M%S).tar.gz radio-atividade-admin/
```

## Suporte

Para problemas ou dúvidas:
1. Verifique os logs da aplicação
2. Consulte a documentação completa
3. Verifique as configurações de rede e firewall

---

**Sistema pronto para uso!** 🎉

