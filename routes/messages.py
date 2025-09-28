from flask import Blueprint, request, jsonify, make_response
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
import json
import csv
import io
from src.models import db
from src.models.admin_user import AdminUser, AuditLog
from src.models.company_hierarchy import CompanyHierarchy, Message

messages_bp = Blueprint('messages', __name__)

def check_permission(current_user, required_role='viewer'):
    """Verifica se o usuário tem permissão para a ação"""
    role_hierarchy = {'viewer': 0, 'admin': 1, 'super_admin': 2}
    current_level = role_hierarchy.get(current_user.role, 0)
    required_level = role_hierarchy.get(required_role, 0)
    return current_level >= required_level

@messages_bp.route('/messages', methods=['GET'])
@jwt_required()
def list_messages():
    """Listar mensagens com filtros avançados"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Parâmetros de paginação e filtros
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        category = request.args.get('category', '')
        status = request.args.get('status', '')
        priority = request.args.get('priority', '')
        company_id = request.args.get('company_id', type=int)
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        is_anonymous = request.args.get('is_anonymous', '')
        
        # Query base
        query = Message.query
        
        # Aplicar filtros
        if search:
            query = query.filter(
                (Message.content.contains(search)) |
                (Message.sender_name.contains(search)) |
                (Message.sender_email.contains(search))
            )
        
        if category:
            query = query.filter(Message.category == category)
        
        if status:
            query = query.filter(Message.status == status)
        
        if priority:
            query = query.filter(Message.priority == priority)
        
        if company_id:
            query = query.filter(Message.company_id == company_id)
        
        if date_from:
            try:
                date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Message.created_at >= date_from_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_from'}), 400
        
        if date_to:
            try:
                date_to_obj = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
                query = query.filter(Message.created_at < date_to_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_to'}), 400
        
        if is_anonymous:
            is_anon = is_anonymous.lower() == 'true'
            query = query.filter(Message.is_anonymous == is_anon)
        
        # Ordenação
        sort_by = request.args.get('sort_by', 'created_at')
        sort_order = request.args.get('sort_order', 'desc')
        
        if hasattr(Message, sort_by):
            if sort_order == 'asc':
                query = query.order_by(getattr(Message, sort_by).asc())
            else:
                query = query.order_by(getattr(Message, sort_by).desc())
        else:
            query = query.order_by(Message.created_at.desc())
        
        # Paginação
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        messages = [message.to_dict() for message in pagination.items]
        
        return jsonify({
            'messages': messages,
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


@messages_bp.route('/messages/<int:message_id>', methods=['GET'])
@jwt_required()
def get_message(message_id):
    """Obter detalhes completos de uma mensagem"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        message = Message.query.get(message_id)
        if not message:
            return jsonify({'error': 'Mensagem não encontrada'}), 404
        
        return jsonify({'message': message.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@messages_bp.route('/messages/<int:message_id>/status', methods=['PUT'])
@jwt_required()
def update_message_status(message_id):
    """Atualizar status de uma mensagem"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        message = Message.query.get(message_id)
        if not message:
            return jsonify({'error': 'Mensagem não encontrada'}), 404
        
        data = request.get_json()
        old_values = message.to_dict()
        
        # Validar status
        valid_statuses = ['pending', 'in_progress', 'resolved', 'closed']
        if 'status' in data and data['status'] not in valid_statuses:
            return jsonify({'error': 'Status inválido'}), 400
        
        # Validar prioridade
        valid_priorities = ['low', 'normal', 'high', 'urgent']
        if 'priority' in data and data['priority'] not in valid_priorities:
            return jsonify({'error': 'Prioridade inválida'}), 400
        
        # Atualizar campos
        if 'status' in data:
            message.status = data['status']
            if data['status'] == 'resolved':
                message.resolved_at = datetime.utcnow()
        
        if 'priority' in data:
            message.priority = data['priority']
        
        if 'assigned_to' in data:
            if data['assigned_to']:
                assigned_user = AdminUser.query.get(data['assigned_to'])
                if not assigned_user:
                    return jsonify({'error': 'Usuário para atribuição não encontrado'}), 404
            message.assigned_to = data['assigned_to']
        
        if 'admin_notes' in data:
            message.admin_notes = data['admin_notes']
        
        message.updated_at = datetime.utcnow()
        
        # Log de auditoria
        audit_log = AuditLog(
            admin_user_id=current_user_id,
            action='UPDATE',
            table_name='message',
            record_id=message.id,
            old_values=json.dumps(old_values),
            new_values=json.dumps(data),
            ip_address=request.remote_addr
        )
        
        db.session.add(audit_log)
        db.session.commit()
        
        return jsonify({
            'message': 'Mensagem atualizada com sucesso',
            'data': message.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@messages_bp.route('/messages/export', methods=['POST'])
@jwt_required()
def export_messages():
    """Exportar mensagens em formato CSV"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        data = request.get_json()
        export_format = data.get('format', 'csv')
        filters = data.get('filters', {})
        
        # Aplicar os mesmos filtros da listagem
        query = Message.query
        
        if filters.get('search'):
            search = filters['search']
            query = query.filter(
                (Message.content.contains(search)) |
                (Message.sender_name.contains(search)) |
                (Message.sender_email.contains(search))
            )
        
        if filters.get('category'):
            query = query.filter(Message.category == filters['category'])
        
        if filters.get('status'):
            query = query.filter(Message.status == filters['status'])
        
        if filters.get('priority'):
            query = query.filter(Message.priority == filters['priority'])
        
        if filters.get('company_id'):
            query = query.filter(Message.company_id == filters['company_id'])
        
        if filters.get('date_from'):
            try:
                date_from_obj = datetime.strptime(filters['date_from'], '%Y-%m-%d')
                query = query.filter(Message.created_at >= date_from_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_from'}), 400
        
        if filters.get('date_to'):
            try:
                date_to_obj = datetime.strptime(filters['date_to'], '%Y-%m-%d') + timedelta(days=1)
                query = query.filter(Message.created_at < date_to_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_to'}), 400
        
        if filters.get('is_anonymous') is not None:
            query = query.filter(Message.is_anonymous == filters['is_anonymous'])
        
        # Ordenar por data de criação
        query = query.order_by(Message.created_at.desc())
        
        # Limitar exportação a 10000 registros
        messages = query.limit(10000).all()
        
        if export_format == 'csv':
            # Criar CSV
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Cabeçalho
            headers = [
                'ID', 'Conteúdo', 'Categoria', 'Status', 'Prioridade',
                'É Anônimo', 'Nome do Remetente', 'Email do Remetente',
                'Telefone do Remetente', 'Empresa', 'Data de Criação',
                'Data de Atualização', 'Data de Resolução', 'Notas Administrativas'
            ]
            writer.writerow(headers)
            
            # Dados
            for message in messages:
                row = [
                    message.id,
                    message.content,
                    message.get_category_display(),
                    message.status,
                    message.priority,
                    'Sim' if message.is_anonymous else 'Não',
                    message.sender_name if not message.is_anonymous else 'Anônimo',
                    message.sender_email if not message.is_anonymous else '',
                    message.sender_phone if not message.is_anonymous else '',
                    message.company.company_name if message.company else '',
                    message.created_at.strftime('%d/%m/%Y %H:%M:%S') if message.created_at else '',
                    message.updated_at.strftime('%d/%m/%Y %H:%M:%S') if message.updated_at else '',
                    message.resolved_at.strftime('%d/%m/%Y %H:%M:%S') if message.resolved_at else '',
                    message.admin_notes or ''
                ]
                writer.writerow(row)
            
            # Log de auditoria
            audit_log = AuditLog(
                admin_user_id=current_user_id,
                action='EXPORT',
                table_name='message',
                new_values=json.dumps({
                    'format': export_format,
                    'total_records': len(messages),
                    'filters': filters
                }),
                ip_address=request.remote_addr
            )
            
            db.session.add(audit_log)
            db.session.commit()
            
            # Preparar resposta
            output.seek(0)
            response = make_response(output.getvalue())
            response.headers['Content-Type'] = 'text/csv; charset=utf-8'
            response.headers['Content-Disposition'] = f'attachment; filename=mensagens_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
            
            return response
        
        else:
            return jsonify({'error': 'Formato de exportação não suportado'}), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@messages_bp.route('/messages/stats', methods=['GET'])
@jwt_required()
def get_message_stats():
    """Obter estatísticas das mensagens"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Estatísticas gerais
        total_messages = Message.query.count()
        pending_messages = Message.query.filter_by(status='pending').count()
        in_progress_messages = Message.query.filter_by(status='in_progress').count()
        resolved_messages = Message.query.filter_by(status='resolved').count()
        
        # Mensagens por categoria
        categories_stats = db.session.query(
            Message.category,
            db.func.count(Message.id).label('count')
        ).group_by(Message.category).all()
        
        # Mensagens por prioridade
        priority_stats = db.session.query(
            Message.priority,
            db.func.count(Message.id).label('count')
        ).group_by(Message.priority).all()
        
        # Mensagens por empresa
        company_stats = db.session.query(
            CompanyHierarchy.company_name,
            db.func.count(Message.id).label('count')
        ).join(Message, CompanyHierarchy.id == Message.company_id)\
         .group_by(CompanyHierarchy.company_name)\
         .order_by(db.func.count(Message.id).desc())\
         .limit(10).all()
        
        # Mensagens dos últimos 30 dias
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        recent_messages = Message.query.filter(Message.created_at >= thirty_days_ago).count()
        
        # Mensagens anônimas vs identificadas
        anonymous_messages = Message.query.filter_by(is_anonymous=True).count()
        identified_messages = Message.query.filter_by(is_anonymous=False).count()
        
        return jsonify({
            'general': {
                'total': total_messages,
                'pending': pending_messages,
                'in_progress': in_progress_messages,
                'resolved': resolved_messages,
                'recent_30_days': recent_messages
            },
            'by_category': [
                {'category': cat, 'count': count} 
                for cat, count in categories_stats
            ],
            'by_priority': [
                {'priority': priority, 'count': count} 
                for priority, count in priority_stats
            ],
            'by_company': [
                {'company': company, 'count': count} 
                for company, count in company_stats
            ],
            'anonymity': {
                'anonymous': anonymous_messages,
                'identified': identified_messages
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500

