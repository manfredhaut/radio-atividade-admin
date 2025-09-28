from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
import json
from src.models import db
from src.models.admin_user import AdminUser, AuditLog

admin_users_bp = Blueprint('admin_users', __name__)

def check_permission(current_user, required_role='admin'):
    """Verifica se o usuário tem permissão para a ação"""
    role_hierarchy = {'viewer': 0, 'admin': 1, 'super_admin': 2}
    current_level = role_hierarchy.get(current_user.role, 0)
    required_level = role_hierarchy.get(required_role, 1)
    return current_level >= required_level

@admin_users_bp.route('/users', methods=['GET'])
@jwt_required()
def list_users():
    """Listar usuários administrativos"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Parâmetros de paginação e filtros
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        search = request.args.get('search', '')
        role_filter = request.args.get('role', '')
        is_active_filter = request.args.get('is_active', '')
        
        # Query base
        query = AdminUser.query
        
        # Aplicar filtros
        if search:
            query = query.filter(
                (AdminUser.username.contains(search)) |
                (AdminUser.full_name.contains(search)) |
                (AdminUser.email.contains(search))
            )
        
        if role_filter:
            query = query.filter(AdminUser.role == role_filter)
        
        if is_active_filter:
            is_active = is_active_filter.lower() == 'true'
            query = query.filter(AdminUser.is_active == is_active)
        
        # Ordenação
        query = query.order_by(AdminUser.created_at.desc())
        
        # Paginação
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        users = [user.to_dict() for user in pagination.items]
        
        return jsonify({
            'users': users,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@admin_users_bp.route('/users', methods=['POST'])
@jwt_required()
def create_user():
    """Criar novo usuário administrativo"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        data = request.get_json()
        
        # Validações
        required_fields = ['username', 'email', 'password', 'full_name']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Verificar se username já existe
        if AdminUser.query.filter_by(username=data['username']).first():
            return jsonify({'error': 'Username já existe'}), 400
        
        # Verificar se email já existe
        if AdminUser.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email já existe'}), 400
        
        # Validar role
        valid_roles = ['viewer', 'admin', 'super_admin']
        role = data.get('role', 'admin')
        if role not in valid_roles:
            return jsonify({'error': 'Role inválido'}), 400
        
        # Super admin só pode ser criado por outro super admin
        if role == 'super_admin' and current_user.role != 'super_admin':
            return jsonify({'error': 'Apenas super admins podem criar outros super admins'}), 403
        
        # Criar usuário
        user = AdminUser(
            username=data['username'],
            email=data['email'],
            full_name=data['full_name'],
            role=role,
            created_by=current_user_id
        )
        user.set_password(data['password'])
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='CREATE',
            table_name='admin_user',
            new_values=json.dumps({
                'username': data['username'],
                'email': data['email'],
                'full_name': data['full_name'],
                'role': role
            }),
            ip_address=request.remote_addr
        )
        
        db.session.add(user)
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Usuário criado com sucesso',
            'user': user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@admin_users_bp.route('/users/<int:user_id>', methods=['GET'])
@jwt_required()
def get_user(user_id):
    """Obter detalhes de um usuário específico"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        user = AdminUser.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        return jsonify({'user': user.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@admin_users_bp.route('/users/<int:user_id>', methods=['PUT'])
@jwt_required()
def update_user(user_id):
    """Atualizar usuário administrativo"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        user = AdminUser.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        # Não pode editar super admin se não for super admin
        if user.role == 'super_admin' and current_user.role != 'super_admin':
            return jsonify({'error': 'Apenas super admins podem editar outros super admins'}), 403
        
        data = request.get_json()
        old_values = user.to_dict()
        
        # Campos que podem ser atualizados
        if 'full_name' in data:
            user.full_name = data['full_name']
        
        if 'email' in data:
            # Verificar se email já existe
            existing_user = AdminUser.query.filter_by(email=data['email']).first()
            if existing_user and existing_user.id != user.id:
                return jsonify({'error': 'Email já está em uso'}), 400
            user.email = data['email']
        
        if 'role' in data:
            valid_roles = ['viewer', 'admin', 'super_admin']
            if data['role'] not in valid_roles:
                return jsonify({'error': 'Role inválido'}), 400
            
            # Super admin só pode ser definido por outro super admin
            if data['role'] == 'super_admin' and current_user.role != 'super_admin':
                return jsonify({'error': 'Apenas super admins podem definir outros super admins'}), 403
            
            user.role = data['role']
        
        if 'is_active' in data:
            user.is_active = data['is_active']
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='UPDATE',
            table_name='admin_user',
            record_id=user.id,
            old_values=json.dumps(old_values),
            new_values=json.dumps(data),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Usuário atualizado com sucesso',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@admin_users_bp.route('/users/<int:user_id>', methods=['DELETE'])
@jwt_required()
def delete_user(user_id):
    """Desativar usuário administrativo"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        user = AdminUser.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        # Não pode deletar a si mesmo
        if user.id == current_user_id:
            return jsonify({'error': 'Não é possível desativar sua própria conta'}), 400
        
        # Não pode deletar super admin se não for super admin
        if user.role == 'super_admin' and current_user.role != 'super_admin':
            return jsonify({'error': 'Apenas super admins podem desativar outros super admins'}), 403
        
        # Desativar ao invés de deletar
        user.is_active = False
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='DELETE',
            table_name='admin_user',
            record_id=user.id,
            old_values=json.dumps(user.to_dict()),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({'message': 'Usuário desativado com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@admin_users_bp.route('/users/<int:user_id>/reset-password', methods=['POST'])
@jwt_required()
def reset_password(user_id):
    """Resetar senha de usuário"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        user = AdminUser.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        data = request.get_json()
        new_password = data.get('new_password')
        
        if not new_password:
            return jsonify({'error': 'Nova senha é obrigatória'}), 400
        
        if len(new_password) < 6:
            return jsonify({'error': 'Nova senha deve ter pelo menos 6 caracteres'}), 400
        
        # Atualizar senha
        user.set_password(new_password)
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='UPDATE',
            table_name='admin_user',
            record_id=user.id,
            new_values=json.dumps({'action': 'password_reset'}),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({'message': 'Senha resetada com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500

