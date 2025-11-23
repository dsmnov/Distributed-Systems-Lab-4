from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

ORCHESTRATOR_URL = 'http://service-b-orchestrator:51202/orchestrate-reservation'

@app.route('/order', methods=['POST'])
def order_service():
  data = request.get_json(silent=True) or {}
  title = data.get('title')
  user_id = data.get('user_id')

  # If title query is not provided, return error
  if not title:
    return jsonify({'error': 'title is required'}), 400

  # Send request to orchestrator
  try:
    response = requests.post(ORCHESTRATOR_URL, json={'title': title, 'user_id': user_id}, timeout=1)
  except requests.exceptions.RequestException as e:
    print(f'[DEBUG] Error reaching Orchestrator: {e}')
    return jsonify({'error': 'Reserve service unreachable'}), 502

  # If reservation is success, relay from which library the book has been reserved
  if response.status_code == 200:
    data = response.json()
    return jsonify({
      'message': f'Ordered {title} from library: {data.get("library_id")}',
      'library_id': data.get("library_id"),
      }), 200
  
  # Handle error 404
  if response.status_code == 404:
    data = response.json()
    error = data.get('error')
    print(f'[DEBUG] {error}')
    return jsonify({'error': f'{title} is not known to any library'}), 404
  
  # Handle error 409
  if response.status_code == 409:
    data = response.json()
    error = data.get('error')
    print(f'[DEBUG] {error}')
    return jsonify({'error': f'{title} is not in stock at any library'}), 409
  
  # Handle error 500 and 502
  if response.status_code == 500 or response.status_code == 502:
    data = response.json()
    error = data.get('error')
    print(f'[DEBUG] {error}')
    return jsonify({'error': 'Reserve service failed'}), 500

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=51203, debug=True, use_reloader=False)