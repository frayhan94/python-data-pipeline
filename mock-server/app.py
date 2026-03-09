from flask import Flask, jsonify, request
from flask_cors import CORS
import json
import os
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Load customer data from JSON file
def load_customers():
    data_file = os.path.join(os.path.dirname(__file__), 'data', 'customers.json')
    with open(data_file, 'r') as f:
        return json.load(f)

customers = load_customers()

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'total_customers': len(customers)
    })

@app.route('/api/customers', methods=['GET'])
def get_customers():
    # Get pagination parameters
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 10))
    
    # Validate parameters
    if page < 1:
        page = 1
    if limit < 1:
        limit = 10
    if limit > 100:  # Cap at 100 for performance
        limit = 100
    
    # Calculate pagination
    start = (page - 1) * limit
    end = start + limit
    
    # Get paginated data
    paginated_customers = customers[start:end]
    
    return jsonify({
        'data': paginated_customers,
        'total': len(customers),
        'page': page,
        'limit': limit,
        'pages': (len(customers) + limit - 1) // limit
    })

@app.route('/api/customers/<customer_id>', methods=['GET'])
def get_customer(customer_id):
    # Find customer by ID
    customer = next((c for c in customers if c['customer_id'] == customer_id), None)
    
    if customer is None:
        return jsonify({'error': 'Customer not found'}), 404
    
    return jsonify(customer)

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)
