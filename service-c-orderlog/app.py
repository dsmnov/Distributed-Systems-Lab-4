from flask import Flask, jsonify, request
from datetime import datetime

app = Flask(__name__)

# In memory db
OUTSTANDING_RETURNS = []

# Route to process log entries
@app.route('/log-order', methods=['POST'])
def logging_service():
  data = request.get_json(silent=True) or {}
  title = data.get('title')
  library_id = data.get('library_id')
  user_id = data.get('user_id')

  entry = {
    'title': title,
    'library_id': library_id,
    'user_id': user_id,
    'timestamp': datetime.now().isoformat()
  } 

  OUTSTANDING_RETURNS.append(entry)

  print(f'[DEBUG] Current outstanding returns: {OUTSTANDING_RETURNS}')

  return jsonify({'logged': True}), 200

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=51204, debug=True, use_reloader=False)