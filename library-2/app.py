from flask import Flask, jsonify, request

app = Flask(__name__)

# In memory db for Library 2
BOOKS = [
  {'title': 'The Hobbit', 'copies': 1},
  {'title': '1984', 'copies': 1},
  {'title': 'Frankenstein', 'copies': 1},
]

# Simple Service that acts as a pseudo-subscriber, replies to publisher (Orchestrator) with stock of request book
@app.route('/request', methods=['GET'])
def request_book():
  title = request.args.get('title')

  # If title query is not provided, return error
  if not title:
    return jsonify({'error': 'title is required'}), 400

  # Loop to find books from in-memory database
  for book in BOOKS:
    if title.lower() == book['title'].lower():
      quantity = book['copies']

      if quantity > 0:
        return jsonify({'in_stock': True, 'quantity': quantity}), 200
      else:
        return jsonify({'error': f'{title} not in stock'}), 409

  # If title is provided but book is not in memory also respond with not in stock
  return jsonify({'error': f'Library_2: does not stock "{title}"'}), 404

# If book is found to be in stock, Orchestrator can use this method to reserve a book
@app.route('/reserve', methods=['POST'])
def reserve_book():
  # Parse data or create empty dictionary without throwing error
  data = request.get_json(silent=True) or {}
  title = data.get('title')

  # If title query is not provided, return error
  if not title:
    return jsonify({'error': 'title is required'}), 400

  # Loop to find books from in-memory database
  for book in BOOKS:
    if title.lower() == book['title'].lower():
      if book['copies'] > 0:
        book['copies'] -= 1
        return jsonify({'title': title, 'library_id': 2}), 200
      else:
        # Handle distributed race case where on request the book was available and has since been out of stock
        return jsonify({'error': f'Library_2: "{title}" not in stock anymore'}), 409
  
  # Error when a title was correctly requested but the reserve request was incorrect
  return jsonify({'error': 'Library_2: Reserve book does not match requested book'}), 404

if __name__ == '__main__':
  app.run(host='0.0.0.0', port=51201, debug=True, use_reloader=False)