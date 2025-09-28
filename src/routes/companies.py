from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
import json
from src.models import db
from src.models.admin_user import AdminUser, AuditLog
from src.models.company_hierarchy import CompanyHierarchy

companies_bp = Blueprint('companies', __name__)

def check_permission(current_user, required_role='admin'):
    """Verifica se o usuário tem permissão para a ação"""
    role_hierarchy = {'viewer': 0, 'admin': 1, 'super_admin': 2}
    current_level = role_hierarchy.get(current_user.role, 0)
    required_level = role_hierarchy.get(required_role, 1)
    return current_level >= required_level

@companies_bp.route('/companies', methods=['GET'])
@jwt_required()
def list_companies():
    """Listar empresas e filiais"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Parâmetros de consulta
        hierarchical = request.args.get('hierarchical', 'false').lower() == 'true'
        search = request.args.get('search', '')
        is_active_filter = request.args.get('is_active', 'true')
        
        # Query base
        query = CompanyHierarchy.query
        
        # Aplicar filtros
        if search:
            query = query.filter(
                (CompanyHierarchy.company_name.contains(search)) |
                (CompanyHierarchy.company_code.contains(search))
            )
        
        if is_active_filter:
            is_active = is_active_filter.lower() == 'true'
            query = query.filter(CompanyHierarchy.is_active == is_active)
        
        if hierarchical:
            # Retornar apenas empresas matriz (sem parent)
            companies = query.filter(CompanyHierarchy.parent_company_id.is_(None)).order_by(CompanyHierarchy.company_name).all()
            result = [company.to_dict(include_children=True) for company in companies]
        else:
            # Retornar todas as empresas em lista plana
            companies = query.order_by(CompanyHierarchy.company_name).all()
            result = [company.to_dict() for company in companies]
        
        return jsonify({'companies': result}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@companies_bp.route('/companies', methods=['POST'])
@jwt_required()
def create_company():
    """Criar nova empresa ou filial"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        data = request.get_json()
        
        # Validações
        if not data.get('company_name'):
            return jsonify({'error': 'Nome da empresa é obrigatório'}), 400
        
        # Verificar se código da empresa já existe (se fornecido)
        if data.get('company_code'):
            existing_company = CompanyHierarchy.query.filter_by(company_code=data['company_code']).first()
            if existing_company:
                return jsonify({'error': 'Código da empresa já existe'}), 400
        
        # Verificar se empresa pai existe (se fornecido)
        parent_company = None
        if data.get('parent_company_id'):
            parent_company = CompanyHierarchy.query.get(data['parent_company_id'])
            if not parent_company:
                return jsonify({'error': 'Empresa pai não encontrada'}), 404
        
        # Criar empresa
        company = CompanyHierarchy(
            company_name=data['company_name'],
            parent_company_id=data.get('parent_company_id'),
            company_code=data.get('company_code'),
            address=data.get('address'),
            phone=data.get('phone'),
            email=data.get('email'),
            created_by=current_user_id
        )
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='CREATE',
            table_name='company_hierarchy',
            new_values=json.dumps(data),
            ip_address=request.remote_addr
        )
        
        db.session.add(company)
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Empresa criada com sucesso',
            'company': company.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@companies_bp.route('/companies/<int:company_id>', methods=['GET'])
@jwt_required()
def get_company(company_id):
    """Obter detalhes de uma empresa específica"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        company = CompanyHierarchy.query.get(company_id)
        if not company:
            return jsonify({'error': 'Empresa não encontrada'}), 404
        
        # Incluir informações adicionais
        result = company.to_dict(include_children=True)
        result['hierarchy_path'] = company.get_hierarchy_path()
        result['total_messages'] = len(company.messages)
        
        return jsonify({'company': result}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@companies_bp.route('/companies/<int:company_id>', methods=['PUT'])
@jwt_required()
def update_company(company_id):
    """Atualizar empresa ou filial"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        company = CompanyHierarchy.query.get(company_id)
        if not company:
            return jsonify({'error': 'Empresa não encontrada'}), 404
        
        data = request.get_json()
        old_values = company.to_dict()
        
        # Verificar se código da empresa já existe (se alterado)
        if data.get('company_code') and data['company_code'] != company.company_code:
            existing_company = CompanyHierarchy.query.filter_by(company_code=data['company_code']).first()
            if existing_company:
                return jsonify({'error': 'Código da empresa já existe'}), 400
        
        # Verificar se empresa pai existe (se alterado)
        if 'parent_company_id' in data and data['parent_company_id'] != company.parent_company_id:
            if data['parent_company_id']:
                parent_company = CompanyHierarchy.query.get(data['parent_company_id'])
                if not parent_company:
                    return jsonify({'error': 'Empresa pai não encontrada'}), 404
                
                # Verificar se não está criando um loop hierárquico
                if data['parent_company_id'] == company.id:
                    return jsonify({'error': 'Uma empresa não pode ser filial de si mesma'}), 400
                
                # Verificar se a nova empresa pai não é uma filial da empresa atual
                descendants = company.get_all_descendants()
                if any(desc.id == data['parent_company_id'] for desc in descendants):
                    return jsonify({'error': 'Não é possível criar um loop hierárquico'}), 400
        
        # Atualizar campos
        if 'company_name' in data:
            company.company_name = data['company_name']
        
        if 'parent_company_id' in data:
            company.parent_company_id = data['parent_company_id']
        
        if 'company_code' in data:
            company.company_code = data['company_code']
        
        if 'address' in data:
            company.address = data['address']
        
        if 'phone' in data:
            company.phone = data['phone']
        
        if 'email' in data:
            company.email = data['email']
        
        if 'is_active' in data:
            company.is_active = data['is_active']
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='UPDATE',
            table_name='company_hierarchy',
            record_id=company.id,
            old_values=json.dumps(old_values),
            new_values=json.dumps(data),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Empresa atualizada com sucesso',
            'company': company.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@companies_bp.route('/companies/<int:company_id>', methods=['DELETE'])
@jwt_required()
def delete_company(company_id):
    """Desativar empresa ou filial"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        company = CompanyHierarchy.query.get(company_id)
        if not company:
            return jsonify({'error': 'Empresa não encontrada'}), 404
        
        # Verificar se tem filiais ativas
        active_subsidiaries = CompanyHierarchy.query.filter_by(
            parent_company_id=company.id,
            is_active=True
        ).count()
        
        if active_subsidiaries > 0:
            return jsonify({
                'error': 'Não é possível desativar empresa que possui filiais ativas'
            }), 400
        
        # Desativar ao invés de deletar
        company.is_active = False
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='DELETE',
            table_name='company_hierarchy',
            record_id=company.id,
            old_values=json.dumps(company.to_dict()),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({'message': 'Empresa desativada com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@companies_bp.route('/companies/<int:company_id>/children', methods=['GET'])
@jwt_required()
def get_company_children(company_id):
    """Obter filiais de uma empresa"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        company = CompanyHierarchy.query.get(company_id)
        if not company:
            return jsonify({'error': 'Empresa não encontrada'}), 404
        
        # Obter filiais diretas
        children = CompanyHierarchy.query.filter_by(
            parent_company_id=company.id,
            is_active=True
        ).order_by(CompanyHierarchy.company_name).all()
        
        result = [child.to_dict() for child in children]
        
        return jsonify({'children': result}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500

