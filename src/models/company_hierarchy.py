from src.models import db
from datetime import datetime

class CompanyHierarchy(db.Model):
    __tablename__ = 'company_hierarchy'
    
    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100), nullable=False)
    parent_company_id = db.Column(db.Integer, db.ForeignKey('company_hierarchy.id'))
    company_code = db.Column(db.String(20), unique=True)
    address = db.Column(db.Text)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('admin_user.id'))
    
    # Relacionamentos
    parent_company = db.relationship('CompanyHierarchy', remote_side=[id], backref='subsidiaries')
    
    def to_dict(self, include_children=False):
        """Converte o objeto para dicionário"""
        result = {
            'id': self.id,
            'company_name': self.company_name,
            'parent_company_id': self.parent_company_id,
            'company_code': self.company_code,
            'address': self.address,
            'phone': self.phone,
            'email': self.email,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'created_by': self.created_by
        }
        
        if include_children:
            result['subsidiaries'] = [child.to_dict() for child in self.subsidiaries if child.is_active]
        
        return result
    
    def get_all_descendants(self):
        """Retorna todos os descendentes (filiais e sub-filiais) desta empresa"""
        descendants = []
        for subsidiary in self.subsidiaries:
            if subsidiary.is_active:
                descendants.append(subsidiary)
                descendants.extend(subsidiary.get_all_descendants())
        return descendants
    
    def get_hierarchy_path(self):
        """Retorna o caminho hierárquico da empresa (ex: Matriz > Filial > Sub-filial)"""
        path = [self.company_name]
        current = self.parent_company
        while current:
            path.insert(0, current.company_name)
            current = current.parent_company
        return ' > '.join(path)
    
    def __repr__(self):
        return f'<CompanyHierarchy {self.company_name}>'


class Message(db.Model):
    """Modelo para as mensagens do sistema Rádio Atividade"""
    __tablename__ = 'message'
    
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)  # 'reclamacao', 'sugestao', 'comentario', 'seguranca'
    is_anonymous = db.Column(db.Boolean, default=True)
    sender_name = db.Column(db.String(100))
    sender_email = db.Column(db.String(120))
    sender_phone = db.Column(db.String(20))
    company_id = db.Column(db.Integer, db.ForeignKey('company_hierarchy.id'))
    status = db.Column(db.String(20), default='pending')  # 'pending', 'in_progress', 'resolved', 'closed'
    priority = db.Column(db.String(10), default='normal')  # 'low', 'normal', 'high', 'urgent'
    assigned_to = db.Column(db.Integer, db.ForeignKey('admin_user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    admin_notes = db.Column(db.Text)
    
    # Relacionamentos
    company = db.relationship('CompanyHierarchy', backref='messages')
    
    def to_dict(self, include_company=True):
        """Converte o objeto para dicionário"""
        result = {
            'id': self.id,
            'content': self.content,
            'category': self.category,
            'is_anonymous': self.is_anonymous,
            'sender_name': self.sender_name if not self.is_anonymous else None,
            'sender_email': self.sender_email if not self.is_anonymous else None,
            'sender_phone': self.sender_phone if not self.is_anonymous else None,
            'company_id': self.company_id,
            'status': self.status,
            'priority': self.priority,
            'assigned_to': self.assigned_to,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'admin_notes': self.admin_notes
        }
        
        if include_company and self.company:
            result['company'] = self.company.to_dict()
        
        return result
    
    def get_category_display(self):
        """Retorna o nome amigável da categoria"""
        categories = {
            'reclamacao': 'Reclamação',
            'sugestao': 'Sugestão',
            'comentario': 'Comentário',
            'seguranca': 'Questão de Segurança'
        }
        return categories.get(self.category, self.category.title())
    
    def __repr__(self):
        return f'<Message {self.id} - {self.category}>'

