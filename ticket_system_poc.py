from flask import Flask, request, jsonify
import threading
import time
import random
from datetime import datetime, timedelta

app = Flask(__name__)

class RedisCache:
    def __init__(self):
        self.cache = {}
        
    def get(self, key):
        return self.cache.get(key)
    
    def set(self, key, value, ex=None):
        self.cache[key] = value
    
    def delete(self, key):
        if key in self.cache:
            del self.cache[key]

class PostgreSQLMock:
    def __init__(self):
        self.events = [
            {'id': 1, 'name': 'Concierto Rock', 'available_tickets': 100, 'price': 50.0, 'date': '2025-12-20'},
            {'id': 2, 'name': 'Obra de Teatro', 'available_tickets': 50, 'price': 30.0, 'date': '2025-12-15'},
            {'id': 3, 'name': 'Festival Jazz', 'available_tickets': 200, 'price': 75.0, 'date': '2025-12-25'}
        ]
        self.reservations = []
        self.payments = []
        self.users = [
            {'id': 1, 'name': 'Juan Pérez', 'email': 'juan@email.com', 'created_at': datetime.now().isoformat()},
            {'id': 2, 'name': 'María García', 'email': 'maria@email.com', 'created_at': datetime.now().isoformat()}
        ]
        self.lock = threading.Lock()
        self.notification_queue = []
    
    def get_events(self):
        return self.events
    
    def get_event(self, event_id):
        for event in self.events:
            if event['id'] == event_id:
                return event
        return None
    
    def create_event(self, event_data):
        with self.lock:
            new_event = {
                'id': max([e['id'] for e in self.events]) + 1 if self.events else 1,
                'name': event_data['name'],
                'available_tickets': event_data['available_tickets'],
                'price': event_data['price'],
                'date': event_data['date']
            }
            self.events.append(new_event)
            return new_event
    
    def update_event(self, event_id, event_data):
        with self.lock:
            for event in self.events:
                if event['id'] == event_id:
                    event.update(event_data)
                    return event
            return None
    
    def delete_event(self, event_id):
        with self.lock:
            self.events = [e for e in self.events if e['id'] != event_id]
            return True
    
    def reserve_tickets(self, event_id, quantity, user_id):
        with self.lock:
            event = self.get_event(event_id)
            if not event:
                return {'success': False, 'message': 'Evento no encontrado'}
            
            if event['available_tickets'] < quantity:
                return {'success': False, 'message': 'No hay suficientes tickets disponibles'}
            
            event['available_tickets'] -= quantity
            
            reservation = {
                'id': len(self.reservations) + 1,
                'event_id': event_id,
                'user_id': user_id,
                'quantity': quantity,
                'total_amount': event['price'] * quantity,
                'status': 'reserved',
                'created_at': datetime.now().isoformat(),
                'expires_at': (datetime.now() + timedelta(minutes=15)).timestamp()
            }
            
            self.reservations.append(reservation)
            return {'success': True, 'reservation': reservation}
    
    def process_payment(self, reservation_id, payment_data):
        with self.lock:
            reservation = next((r for r in self.reservations if r['id'] == reservation_id), None)
            
            if not reservation:
                return {'success': False, 'message': 'Reserva no encontrada'}
            
            if reservation['status'] != 'reserved':
                return {'success': False, 'message': 'Reserva no válida'}
            
            if time.time() > reservation['expires_at']:
                return {'success': False, 'message': 'Reserva expirada'}
            
            time.sleep(random.uniform(0.2, 0.8))
            
            payment = {
                'id': len(self.payments) + 1,
                'reservation_id': reservation_id,
                'amount': reservation['total_amount'],
                'method': payment_data.get('method', 'credit_card'),
                'status': 'completed',
                'processed_at': datetime.now().isoformat()
            }
            
            self.payments.append(payment)
            reservation['status'] = 'paid'
            
            self.notification_queue.append({
                'user_id': reservation['user_id'],
                'message': f'Pago confirmado para {reservation["quantity"]} tickets',
                'type': 'payment_success'
            })
            
            return {'success': True, 'payment': payment}
    
    def get_notifications(self, user_id):
        return [n for n in self.notification_queue if n['user_id'] == user_id]
    
    def add_notification(self, user_id, message, notification_type='info'):
        self.notification_queue.append({
            'user_id': user_id,
            'message': message,
            'type': notification_type,
            'created_at': datetime.now().isoformat()
        })

db = PostgreSQLMock()
cache = RedisCache()

@app.route('/events', methods=['GET'])
def get_events():
    cached_events = cache.get('events')
    if cached_events:
        return jsonify(cached_events)
    
    events = db.get_events()
    cache.set('events', events, ex=300)
    return jsonify(events)

@app.route('/events/<int:event_id>', methods=['GET'])
def get_event(event_id):
    cache_key = f'event_{event_id}'
    cached_event = cache.get(cache_key)
    
    if cached_event:
        return jsonify(cached_event)
    
    event = db.get_event(event_id)
    if not event:
        return jsonify({'error': 'Evento no encontrado'}), 404
    
    cache.set(cache_key, event, ex=300)
    return jsonify(event)

@app.route('/events', methods=['POST'])
def create_event():
    data = request.get_json()
    required_fields = ['name', 'available_tickets', 'price', 'date']
    
    if not all(field in data for field in required_fields):
        return jsonify({'error': 'Datos incompletos'}), 400
    
    new_event = db.create_event(data)
    cache.delete('events')
    return jsonify(new_event), 201

@app.route('/events/<int:event_id>', methods=['PUT'])
def update_event(event_id):
    data = request.get_json()
    updated_event = db.update_event(event_id, data)
    
    if not updated_event:
        return jsonify({'error': 'Evento no encontrado'}), 404
    
    cache.delete('events')
    cache.delete(f'event_{event_id}')
    
    return jsonify(updated_event)

@app.route('/events/<int:event_id>', methods=['DELETE'])
def delete_event(event_id):
    if not db.get_event(event_id):
        return jsonify({'error': 'Evento no encontrado'}), 404
    
    db.delete_event(event_id)
    cache.delete('events')
    cache.delete(f'event_{event_id}')
    
    return jsonify({'message': 'Evento eliminado exitosamente'})

@app.route('/reserve', methods=['POST'])
def reserve_tickets():
    data = request.get_json()
    event_id = data.get('event_id')
    quantity = data.get('quantity', 1)
    user_id = data.get('user_id')
    
    if not all([event_id, user_id]):
        return jsonify({'error': 'Datos incompletos'}), 400
    
    result = db.reserve_tickets(event_id, quantity, user_id)
    
    if result['success']:
        cache.delete(f'event_{event_id}')
        cache.delete('events')
        return jsonify(result['reservation']), 201
    else:
        return jsonify({'error': result['message']}), 400

@app.route('/reservations/<int:user_id>', methods=['GET'])
def get_user_reservations(user_id):
    reservations = [r for r in db.reservations if r['user_id'] == user_id]
    return jsonify(reservations)

@app.route('/payment', methods=['POST'])
def process_payment():
    data = request.get_json()
    reservation_id = data.get('reservation_id')
    payment_method = data.get('payment_method', 'credit_card')
    
    if not reservation_id:
        return jsonify({'error': 'ID de reserva requerido'}), 400
    
    payment_data = {'method': payment_method}
    result = db.process_payment(reservation_id, payment_data)
    
    if result['success']:
        return jsonify(result['payment']), 201
    else:
        return jsonify({'error': result['message']}), 400

@app.route('/payments/history/<int:user_id>', methods=['GET'])
def get_payment_history(user_id):
    user_reservations = [r for r in db.reservations if r['user_id'] == user_id]
    user_payments = []
    
    for reservation in user_reservations:
        payments = [p for p in db.payments if p['reservation_id'] == reservation['id']]
        for payment in payments:
            payment['event_name'] = next(e['name'] for e in db.events if e['id'] == reservation['event_id'])
        user_payments.extend(payments)
    
    return jsonify(user_payments)

@app.route('/notifications/<int:user_id>', methods=['GET'])
def get_notifications(user_id):
    notifications = db.get_notifications(user_id)
    return jsonify(notifications)

@app.route('/notifications', methods=['POST'])
def send_notification():
    data = request.get_json()
    user_id = data.get('user_id')
    message = data.get('message')
    notification_type = data.get('type', 'info')
    
    if not all([user_id, message]):
        return jsonify({'error': 'User ID y mensaje son requeridos'}), 400
    
    db.add_notification(user_id, message, notification_type)
    return jsonify({'message': 'Notificación enviada'}), 201

@app.route('/reports/sales', methods=['GET'])
def sales_report():
    total_sales = sum(p['amount'] for p in db.payments)
    total_tickets_sold = sum(r['quantity'] for r in db.reservations if r['status'] == 'paid')
    
    event_sales = {}
    for reservation in db.reservations:
        if reservation['status'] == 'paid':
            event_name = next(e['name'] for e in db.events if e['id'] == reservation['event_id'])
            if event_name not in event_sales:
                event_sales[event_name] = {'tickets': 0, 'revenue': 0}
            event_sales[event_name]['tickets'] += reservation['quantity']
            event_sales[event_name]['revenue'] += reservation['total_amount']
    
    report = {
        'summary': {
            'total_revenue': total_sales,
            'total_tickets_sold': total_tickets_sold,
            'total_events': len(db.events),
            'total_reservations': len(db.reservations)
        },
        'by_event': event_sales,
        'generated_at': datetime.now().isoformat()
    }
    
    return jsonify(report)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)