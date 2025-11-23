from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

SUBSCRIBERS = {
  1: {'id': 1, 'host': 'library-1', 'port': 51200},
  2: {'id': 2, 'host': 'library-2', 'port': 51201},
}

LOG_SERVICE_URL = 'http://service-c-orderlog:51204/log-order'

@app.route('/orchestrate-reservation', methods=['POST'])
def orchestrate_reservation():
  data = request.get_json(silent=True) or {}
  title = data.get('title')
  user_id = data.get('user_id')

  # If title query is not provided, return error
  if not title:
    return jsonify({'error': 'title is required'}), 400
  
  # Setup a stock map based on responses that have book in stock
  stock_map = {}
  # Status_code tracking for unanimous failures (Bad title causes all libraries to return 404)
  status_codes = {}
  # Error count tracking for unanimous failures (Orchestrator cannot connect to any library)
  error_count = 0
  for idx, subscriber_info in SUBSCRIBERS.items():
    host = subscriber_info['host']
    port = subscriber_info['port']
    url = f'http://{host}:{port}/request'

    # Output errors for debugging but allow function to gracefully continue to working libraries
    try:
      response = requests.get(url, params={'title': title}, timeout=1)  
    except requests.exceptions.RequestException as e:
      print(f'[DEBUG] Error requesting from subscriber with id-{subscriber_info["id"]}: {e}')
      error_count += 1
      continue

    if error_count == len(SUBSCRIBERS):
      return jsonify({'error': f'Orchestrator: Cannot connect to any library'}), 502

    # Count status code response for more detailed error handling
    code = response.status_code
    status_codes[code] = status_codes.get(code, 0) + 1

    # Populate stock map based on successful and in stock data
    if response.status_code == 200:
      data = response.json()
      if data.get('in_stock'):
        stock_map[subscriber_info['id']] = {'id': subscriber_info['id'], 'quantity': data.get('quantity')}

    # Debug print for unsuccessful requests
    if response.status_code != 200:
      data = response.json()
      error = data.get('error')
      print(f'[DEBUG] Error requesting from subscriber with id-{subscriber_info["id"]}: {error}')

  # Explicit handling of 404 errors from all subscribers indicating book does not exist
  if status_codes.get(404, 0) == len(SUBSCRIBERS):
    return jsonify({'error': f'Orchestrator: {title} is not known to any library'}), 404

  # Created a sorted list based on descending stock amount
  sorted_stock = sorted(
    stock_map.values(),
    key=lambda x: x['quantity'],
    reverse=True
  )

  # Early exit in the event of no stock at any libraries
  if not sorted_stock:
    return jsonify({'error': f'Orchestrator: {title} is not in stock at any library'}), 409

  # Go through library and attempt to reserve
  status_codes = {}
  for library in sorted_stock:
    host = SUBSCRIBERS[library['id']]['host']
    port = SUBSCRIBERS[library['id']]['port']
    url = f'http://{host}:{port}/reserve'

    # Attempt to reserve item, allow graceful failure and continuation to next library
    try:
      response = requests.post(url, json={'title': title}, timeout=1)
    except requests.exceptions.RequestException as e:
      print(f'[DEBUG] Error reserving from subscriber with id-{library["id"]}: {e}')
      continue

    # Count status code response for more detailed error handling
    code = response.status_code
    status_codes[code] = status_codes.get(code, 0) + 1

    # Send response to client
    if response.status_code == 200:
      data = response.json()

      # Attempt to log but allow graceful failure as receipt is sent to user
      try:
        requests.post(LOG_SERVICE_URL, json={'title': title, 'library_id': library['id'], 'user_id': user_id}, timeout=1)
      except requests.exceptions.RequestException as e:
        print(f'[DEBUG] Error logging order: {e}')

      return jsonify({
        'message': f'{title} has been reserved',
        'library_id': data.get('library_id')
      }), 200
    
    # Debug print for unsuccessful requests
    if response.status_code != 200:
      data = response.json()
      error = data.get('error')
      print(f'[DEBUG] Error reserving from library with id-{library["id"]}: {error}')

  # Explicit handling of 404 errors from all subscribers indicating title was corrupted between request and reserve
  if status_codes.get(404, 0) == len(sorted_stock):
    return jsonify({'error': f'Orchestrator: {title} is not known to any library'}), 404
  
  # Explicit handling of 409 errors indicating stock was present but was grabbed before reservation could complete
  if status_codes.get(409, 0) == len(sorted_stock):
    return jsonify({'error': f'Orchestrator: {title} is out of stock'}), 409
  
  # Generic reservation failure code for other errors
  return jsonify({'error': f'Orchestrator: Failed to reserve {title}'}), 500

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=51202, debug=True, use_reloader=False)