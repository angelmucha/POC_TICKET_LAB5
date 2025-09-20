import requests
import json
import time
from datetime import datetime

BASE_URL = "http://localhost:5000"

def test_endpoint(url, method='GET', data=None, expected_status=200):
    try:
        if method == 'GET':
            response = requests.get(url)
        elif method == 'POST':
            response = requests.post(url, json=data)
        elif method == 'PUT':
            response = requests.put(url, json=data)
        elif method == 'DELETE':
            response = requests.delete(url)
        
        print(f"{method} {url} - Status: {response.status_code}")
        
        if response.headers.get('content-type', '').startswith('application/json'):
            return response.json()
        return None
        
    except Exception as e:
        print(f"Error: {e}")
        return None

def run_tests():
    print("Testing CONSULTAS")
    events = test_endpoint(f"{BASE_URL}/events", 'GET')
    if events:
        event_id = events[0]['id']
        test_endpoint(f"{BASE_URL}/events/{event_id}", 'GET')
    
    print("Testing CRUD")
    new_event = {
        "name": "Evento Test",
        "available_tickets": 25,
        "price": 40.0,
        "date": "2025-12-30"
    }
    created = test_endpoint(f"{BASE_URL}/events", 'POST', new_event, 201)
    
    if created:
        event_id = created['id']
        update_data = {"name": "Evento Updated", "price": 45.0}
        test_endpoint(f"{BASE_URL}/events/{event_id}", 'PUT', update_data)
        test_endpoint(f"{BASE_URL}/events/{event_id}", 'DELETE')
    
    print("Testing RESERVAS")
    reservation_data = {
        "event_id": 1,
        "quantity": 2,
        "user_id": 1
    }
    reservation = test_endpoint(f"{BASE_URL}/reserve", 'POST', reservation_data, 201)
    
    if reservation:
        user_id = reservation['user_id']
        test_endpoint(f"{BASE_URL}/reservations/{user_id}", 'GET')
    
    print("Testing PAGOS")
    if reservation:
        payment_data = {
            "reservation_id": reservation['id'],
            "payment_method": "credit_card"
        }
        payment = test_endpoint(f"{BASE_URL}/payment", 'POST', payment_data, 201)
        
        if payment:
            user_id = 1
            test_endpoint(f"{BASE_URL}/payments/history/{user_id}", 'GET')
    
    print("Testing NOTIFICACIONES")
    notification_data = {
        "user_id": 1,
        "message": "Test notification",
        "type": "test"
    }
    test_endpoint(f"{BASE_URL}/notifications", 'POST', notification_data, 201)
    test_endpoint(f"{BASE_URL}/notifications/1", 'GET')
    
    print("Testing REPORTES")
    test_endpoint(f"{BASE_URL}/reports/sales", 'GET')

def load_test():
    print("Load test iniciando")
    start_time = time.time()
    successful = 0
    failed = 0
    
    for i in range(50):
        try:
            response = requests.get(f"{BASE_URL}/events", timeout=5)
            if response.status_code == 200:
                successful += 1
            else:
                failed += 1
        except:
            failed += 1
    
    duration = time.time() - start_time
    rps = 50 / duration
    
    print(f"Exitosas: {successful}, Fallidas: {failed}")
    print(f"Duración: {duration:.2f}s, RPS: {rps:.2f}")

if __name__ == "__main__":
    for attempt in range(10):
        try:
            response = requests.get(f"{BASE_URL}/events", timeout=5)
            if response.status_code == 200:
                break
        except:
            time.sleep(2)
    
    run_tests()
    load_test()