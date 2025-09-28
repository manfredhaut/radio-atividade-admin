from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from sqlalchemy import func, extract
from src.models import db
from src.models.admin_user import AdminUser, AuditLog
from src.models.company_hierarchy import CompanyHierarchy, Message

reports_bp = Blueprint('reports', __name__)

def check_permission(current_user, required_role='viewer'):
    """Verifica se o usuário tem permissão para a ação"""
    role_hierarchy = {'viewer': 0, 'admin': 1, 'super_admin': 2}
    current_level = role_hierarchy.get(current_user.role, 0)
    required_level = role_hierarchy.get(required_role, 0)
    return current_level >= required_level

@reports_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_dashboard_data():
    """Obter dados para o dashboard principal"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Estatísticas gerais
        total_messages = Message.query.count()
        total_companies = CompanyHierarchy.query.filter_by(is_active=True).count()
        total_admin_users = AdminUser.query.filter_by(is_active=True).count()
        
        # Mensagens por status
        pending_messages = Message.query.filter_by(status='pending').count()
        in_progress_messages = Message.query.filter_by(status='in_progress').count()
        resolved_messages = Message.query.filter_by(status='resolved').count()
        closed_messages = Message.query.filter_by(status='closed').count()
        
        # Mensagens dos últimos 7 dias
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        recent_messages = Message.query.filter(Message.created_at >= seven_days_ago).count()
        
        # Mensagens por categoria (últimos 30 dias)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        category_stats = db.session.query(
            Message.category,
            func.count(Message.id).label('count')
        ).filter(Message.created_at >= thirty_days_ago)\
         .group_by(Message.category).all()
        
        # Mensagens por prioridade (últimos 30 dias)
        priority_stats = db.session.query(
            Message.priority,
            func.count(Message.id).label('count')
        ).filter(Message.created_at >= thirty_days_ago)\
         .group_by(Message.priority).all()
        
        # Top 5 empresas com mais mensagens
        top_companies = db.session.query(
            CompanyHierarchy.company_name,
            func.count(Message.id).label('count')
        ).join(Message, CompanyHierarchy.id == Message.company_id)\
         .group_by(CompanyHierarchy.company_name)\
         .order_by(func.count(Message.id).desc())\
         .limit(5).all()
        
        # Mensagens recentes (últimas 10)
        recent_messages_list = Message.query.order_by(Message.created_at.desc()).limit(10).all()
        
        return jsonify({
            'summary': {
                'total_messages': total_messages,
                'total_companies': total_companies,
                'total_admin_users': total_admin_users,
                'recent_messages_7_days': recent_messages
            },
            'message_status': {
                'pending': pending_messages,
                'in_progress': in_progress_messages,
                'resolved': resolved_messages,
                'closed': closed_messages
            },
            'category_stats': [
                {'category': cat, 'count': count} 
                for cat, count in category_stats
            ],
            'priority_stats': [
                {'priority': priority, 'count': count} 
                for priority, count in priority_stats
            ],
            'top_companies': [
                {'company': company, 'count': count} 
                for company, count in top_companies
            ],
            'recent_messages': [
                {
                    'id': msg.id,
                    'category': msg.category,
                    'status': msg.status,
                    'priority': msg.priority,
                    'created_at': msg.created_at.isoformat() if msg.created_at else None,
                    'company': msg.company.company_name if msg.company else None
                }
                for msg in recent_messages_list
            ]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@reports_bp.route('/messages-by-period', methods=['GET'])
@jwt_required()
def get_messages_by_period():
    """Relatório de mensagens por período"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Parâmetros
        period = request.args.get('period', 'month')  # 'day', 'week', 'month', 'year'
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        
        # Definir período padrão se não fornecido
        if not date_from or not date_to:
            if period == 'day':
                date_from = (datetime.utcnow() - timedelta(days=30)).strftime('%Y-%m-%d')
            elif period == 'week':
                date_from = (datetime.utcnow() - timedelta(weeks=12)).strftime('%Y-%m-%d')
            elif period == 'month':
                date_from = (datetime.utcnow() - timedelta(days=365)).strftime('%Y-%m-%d')
            else:  # year
                date_from = (datetime.utcnow() - timedelta(days=1095)).strftime('%Y-%m-%d')  # 3 anos
            
            date_to = datetime.utcnow().strftime('%Y-%m-%d')
        
        # Converter strings para datetime
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
        except ValueError:
            return jsonify({'error': 'Formato de data inválido'}), 400
        
        # Query base
        query = Message.query.filter(
            Message.created_at >= date_from_obj,
            Message.created_at < date_to_obj
        )
        
        # Agrupar por período
        if period == 'day':
            results = db.session.query(
                func.date(Message.created_at).label('period'),
                func.count(Message.id).label('count')
            ).filter(
                Message.created_at >= date_from_obj,
                Message.created_at < date_to_obj
            ).group_by(func.date(Message.created_at))\
             .order_by(func.date(Message.created_at)).all()
        
        elif period == 'week':
            results = db.session.query(
                func.strftime('%Y-%W', Message.created_at).label('period'),
                func.count(Message.id).label('count')
            ).filter(
                Message.created_at >= date_from_obj,
                Message.created_at < date_to_obj
            ).group_by(func.strftime('%Y-%W', Message.created_at))\
             .order_by(func.strftime('%Y-%W', Message.created_at)).all()
        
        elif period == 'month':
            results = db.session.query(
                func.strftime('%Y-%m', Message.created_at).label('period'),
                func.count(Message.id).label('count')
            ).filter(
                Message.created_at >= date_from_obj,
                Message.created_at < date_to_obj
            ).group_by(func.strftime('%Y-%m', Message.created_at))\
             .order_by(func.strftime('%Y-%m', Message.created_at)).all()
        
        else:  # year
            results = db.session.query(
                extract('year', Message.created_at).label('period'),
                func.count(Message.id).label('count')
            ).filter(
                Message.created_at >= date_from_obj,
                Message.created_at < date_to_obj
            ).group_by(extract('year', Message.created_at))\
             .order_by(extract('year', Message.created_at)).all()
        
        return jsonify({
            'period': period,
            'date_from': date_from,
            'date_to': date_to,
            'data': [
                {'period': str(period), 'count': count} 
                for period, count in results
            ]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@reports_bp.route('/messages-by-category', methods=['GET'])
@jwt_required()
def get_messages_by_category():
    """Relatório de mensagens por categoria"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        # Parâmetros
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        company_id = request.args.get('company_id', type=int)
        
        # Query base
        query = Message.query
        
        # Aplicar filtros de data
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
        
        # Filtrar por empresa
        if company_id:
            query = query.filter(Message.company_id == company_id)
        
        # Agrupar por categoria
        category_results = db.session.query(
            Message.category,
            func.count(Message.id).label('total'),
            func.sum(func.case([(Message.status == 'pending', 1)], else_=0)).label('pending'),
            func.sum(func.case([(Message.status == 'in_progress', 1)], else_=0)).label('in_progress'),
            func.sum(func.case([(Message.status == 'resolved', 1)], else_=0)).label('resolved'),
            func.sum(func.case([(Message.status == 'closed', 1)], else_=0)).label('closed')
        ).filter(query.whereclause if query.whereclause is not None else True)\
         .group_by(Message.category)\
         .order_by(func.count(Message.id).desc()).all()
        
        # Agrupar por prioridade dentro de cada categoria
        priority_results = db.session.query(
            Message.category,
            Message.priority,
            func.count(Message.id).label('count')
        ).filter(query.whereclause if query.whereclause is not None else True)\
         .group_by(Message.category, Message.priority)\
         .order_by(Message.category, Message.priority).all()
        
        # Organizar dados de prioridade por categoria
        priority_by_category = {}
        for cat, priority, count in priority_results:
            if cat not in priority_by_category:
                priority_by_category[cat] = {}
            priority_by_category[cat][priority] = count
        
        # Preparar resultado
        data = []
        for result in category_results:
            category_data = {
                'category': result.category,
                'total': result.total,
                'status_breakdown': {
                    'pending': result.pending or 0,
                    'in_progress': result.in_progress or 0,
                    'resolved': result.resolved or 0,
                    'closed': result.closed or 0
                },
                'priority_breakdown': priority_by_category.get(result.category, {})
            }
            data.append(category_data)
        
        return jsonify({
            'date_from': date_from,
            'date_to': date_to,
            'company_id': company_id,
            'data': data
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno do servidor: {str(e)}'}), 500


@reports_bp.route('/audit-logs', methods=['GET'])
@jwt_required()
def get_audit_logs():
    """Listar logs de auditoria"""
    try:
        current_user_id = get_jwt_identity()
        current_user = AdminUser.query.get(current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Usuário não autorizado'}), 401
        
        if not check_permission(current_user, 'admin'):
            return jsonify({'error': 'Permissão insuficiente'}), 403
        
        # Parâmetros de paginação e filtros
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        action = request.args.get('action', '')
        table_name = request.args.get('table_name', '')
        admin_user_id = request.args.get('admin_user_id', type=int)
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        
        # Query base
        query = AuditLog.query
        
        # Aplicar filtros
        if action:
            query = query.filter(AuditLog.action == action)
        
        if table_name:
            query = query.filter(AuditLog.table_name == table_name)
        
        if admin_user_id:
            query = query.filter(AuditLog.admin_user_id == admin_user_id)
        
        if date_from:
            try:
                date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(AuditLog.created_at >= date_from_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_from'}), 400
        
        if date_to:
            try:
                date_to_obj = datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1)
                query = query.filter(AuditLog.created_at < date_to_obj)
            except ValueError:
                return jsonify({'error': 'Formato de data inválido para date_to'}), 400
        
        # Ordenação
        query = query.order_by(AuditLog.created_at.desc())
        
        # Paginação
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        # Incluir informações do usuário
        logs = []
        for log in pagination.items:
            log_dict = log.to_dict()
            if log.admin_user:
                log_dict['admin_user'] = {
                    'id': log.admin_user.id,
                    'username': log.admin_user.username,
                    'full_name': log.admin_user.full_name
                }
            logs.append(log_dict)
        
        return jsonify({
            'logs': logs,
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

