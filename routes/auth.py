from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, get_jwt
from datetime import datetime, timedelta
import json
from src.models import db
from src.models.admin_user import AdminUser, AdminSession, AuditLog

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['POST'])
def login():
    """Login do usuário administrativo"""
    try:
        data = request.get_json()
        
        if not data or not data.get('username') or not data.get('password'):
            return jsonify({'error': 'Username e password são obrigatórios'}), 400
        
        username = data.get('username')
        password = data.get('password')
        
        # Buscar usuário
        user = AdminUser.query.filter_by(username=username, is_active=True).first()
        
        if not user or not user.check_password(password):
            return jsonify({'error': 'Credenciais inválidas'}), 401
        
        # Atualizar último login
        user.last_login = datetime.utcnow()
        
        # Criar token JWT
        access_token = create_access_token(
            identity=user.id,
            expires_delta=timedelta(hours=8)
        )
        
        # Criar sessão
        session = AdminSession(
            admin_user_id=user.id,
            session_token=access_token,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            expires_at=datetime.utcnow() + timedelta(hours=8)
        )
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=user.id,
            action='LOGIN',
            ip_address=request.remote_addr
        )
        
        db.session.add(session)
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Login realizado com sucesso',
            'access_token': access_token,
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Logout do usuário administrativo"""
    try:
        user_id = get_jwt_identity()
        token = get_jwt()
        
        # Desativar sessão
        session = AdminSession.query.filter_by(
            admin_user_id=user_id,
            is_active=True
        ).first()
        
        if session:
            session.is_active = False
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=user_id,
            action='LOGOUT',
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({'message': 'Logout realizado com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Obter perfil do usuário logado"""
    try:
        user_id = get_jwt_identity()
        user = AdminUser.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        return jsonify({'user': user.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@auth_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Atualizar perfil do usuário logado"""
    try:
        user_id = get_jwt_identity()
        user = AdminUser.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        data = request.get_json()
        
        # Campos que podem ser atualizados
        if 'full_name' in data:
            user.full_name = data['full_name']
        
        if 'email' in data:
            # Verificar se email já existe
            existing_user = AdminUser.query.filter_by(email=data['email']).first()
            if existing_user and existing_user.id != user.id:
                return jsonify({'error': 'Email já está em uso'}), 400
            user.email = data['email']
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=user_id,
            action='UPDATE',
            table_name='admin_user',
            record_id=user.id,
            new_values=json.dumps(data),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Perfil atualizado com sucesso',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """Alterar senha do usuário logado"""
    try:
        user_id = get_jwt_identity()
        user = AdminUser.query.get(user_id)
        
        if not user or not user.is_active:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        data = request.get_json()
        
        if not data or not data.get('current_password') or not data.get('new_password'):
            return jsonify({'error': 'Senha atual e nova senha são obrigatórias'}), 400
        
        # Verificar senha atual
        if not user.check_password(data['current_password']):
            return jsonify({'error': 'Senha atual incorreta'}), 400
        
        # Validar nova senha
        if len(data['new_password']) < 6:
            return jsonify({'error': 'Nova senha deve ter pelo menos 6 caracteres'}), 400
        
        # Atualizar senha
        user.set_password(data['new_password'])
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=user_id,
            action='UPDATE',
            table_name='admin_user',
            record_id=user.id,
            new_values=json.dumps({'action': 'password_change'}),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({'message': 'Senha alterada com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500

