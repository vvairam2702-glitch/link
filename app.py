from flask import Flask, request, jsonify, send_from_directory, render_template, redirect, url_for, session
import os
import string
import random
import datetime
import json

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # Change this in production
import os
# Returns the value if the key exists, otherwise returns None
api_key = os.environ.get("API_SECRET_KEY")

# You can also specify a default value if the key is missing
database_url = os.environ.get("DATABASE_URL", "sqlite:///site.db")


# File-based storage for URLs and files (Netlify suitable)
DATA_FILE = 'data.json'
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, 'w') as f:
        json.dump({'urls': {}, 'files': {}}, f)

def load_data():
    with open(DATA_FILE, 'r') as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f)

data = load_data()
url_store = data['urls']
file_store = data['files']

# Directory for uploaded files
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def generate_short_code(length=6):
    """Generate a random short code."""
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

@app.route('/')
def index():
    # Serve the index.html file
    with open('index.html', 'r') as f:
        return f.read()

@app.route('/shorten', methods=['POST'])
def shorten():
    data = request.form
    file = request.files.get('file')

    long_url = data.get('url', '').strip()
    custom_alias = data.get('custom_alias', '').strip()
    expiry_days = data.get('expiry_days', '').strip()
    password = data.get('password', '').strip()
    track_clicks = data.get('trackClicks') == 'true'
    generate_qr = data.get('generateQR') == 'true'

    if not long_url and not file:
        return jsonify({'error': 'Please provide either a URL or upload a file.'}), 400

    # Generate short code
    short_code = custom_alias if custom_alias else generate_short_code()
    while short_code in url_store or short_code in file_store:
        short_code = generate_short_code()

    # Calculate expiry
    expiry_date = None
    if expiry_days:
        try:
            days = int(expiry_days)
            expiry_date = (datetime.datetime.now() + datetime.timedelta(days=days)).strftime('%Y-%m-%d')
        except ValueError:
            pass

    response_data = {
        'short_url': f'http://localhost:5000/{short_code}',
        'expiry_date': expiry_date
    }

    if file:
        # Handle file upload
        filename = file.filename
        filepath = os.path.join(UPLOAD_FOLDER, f'{short_code}_{filename}')
        file.save(filepath)
        file_store[short_code] = {
            'filepath': filepath,
            'filename': filename,
            'password': password,
            'track_clicks': track_clicks,
            'expiry_date': expiry_date
        }
        response_data['file_name'] = filename
    else:
        # Handle URL shortening
        url_store[short_code] = {
            'long_url': long_url,
            'password': password,
            'track_clicks': track_clicks,
            'expiry_date': expiry_date,
            'clicks': 0
        }
        response_data['long_url'] = long_url

    # Save the updated data to file
    save_data(data)

    return jsonify(response_data)

@app.route('/<short_code>', methods=['GET', 'POST'])
def access_short_code(short_code):
    if short_code in url_store:
        url_data = url_store[short_code]
        # Check expiry
        if url_data['expiry_date']:
            if datetime.datetime.now().strftime('%Y-%m-%d') > url_data['expiry_date']:
                return 'Link expired', 410
        if url_data['password']:
            if request.method == 'POST':
                entered_password = request.form.get('password')
                if entered_password == url_data['password']:
                    if url_data['track_clicks']:
                        url_data['clicks'] += 1
                        save_data(data)
                    return redirect(url_data['long_url'])
                else:
                    return render_template('password.html', error='Incorrect password. Try again.')
            else:
                return render_template('password.html')
        else:
            if url_data['track_clicks']:
                url_data['clicks'] += 1
                save_data(data)
            return redirect(url_data['long_url'])
    elif short_code in file_store:
        file_data = file_store[short_code]
        # Check expiry
        if file_data['expiry_date']:
            if datetime.datetime.now().strftime('%Y-%m-%d') > file_data['expiry_date']:
                return 'File expired', 410
        if file_data['password']:
            if request.method == 'POST':
                entered_password = request.form.get('password')
                if entered_password == file_data['password']:
                    if file_data['track_clicks']:
                        # Track clicks if needed
                        pass
                    return send_from_directory(UPLOAD_FOLDER, os.path.basename(file_data['filepath']))
                else:
                    return render_template('password.html', error='Incorrect password. Try again.')
            else:
                return render_template('password.html')
        else:
            if file_data['track_clicks']:
                # Track clicks if needed
                pass
            return send_from_directory(UPLOAD_FOLDER, os.path.basename(file_data['filepath']))
    else:
        return 'Not found', 404

if __name__ == '__main__':
    app.run(debug=True)

