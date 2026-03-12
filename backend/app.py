import threading

from flask import Flask, Response, request, jsonify, redirect
from flask_cors import CORS
import cloudinary.uploader
import psycopg2
import uuid
import time
from datetime import datetime, timedelta
import logging

import requests

app = Flask(__name__)
CORS(app)

# Enable logging
logging.basicConfig(level=logging.DEBUG)

# Configure Cloudinary (replace with your actual credentials)
cloudinary.config(
    cloud_name = "dnagqarr0",
    api_key = "761897743326444",
    api_secret = "btN54rUb04j46zHgz8by6lbaizg"
)

connection = psycopg2.connect(
    host="localhost",
    database="file_sharing",
    user="postgres",
    password="1233",
    port="5432"
)

@app.route('/upload', methods=["POST"])
def upload():

    file = request.files["file"]
    expiry = int(request.form["expiry"])

    file_name = file.filename
    file_size = request.content_length

    upload_result = cloudinary.uploader.upload(file)

    file_url = upload_result["secure_url"]

    expiry_time = datetime.now() + timedelta(minutes=expiry)

    file_id = str(uuid.uuid4())

    cur = connection.cursor()

    cur.execute(
        "INSERT INTO files (id, file_url, expiry_time, file_name, file_size) VALUES (%s, %s, %s, %s, %s)",
        (file_id, file_url, expiry_time, file_name, file_size)
    )

    connection.commit()

    return jsonify({
        "download_link": f"http://localhost:4200/f/{file_id}"
    })

from flask import redirect, request, jsonify, Response
import requests
from datetime import datetime

@app.route('/f/<file_id>', methods=["GET"])
def download(file_id):

    cur = connection.cursor()

    cur.execute(
        "SELECT file_url, expiry_time, download_count, file_name FROM files WHERE id = %s",
        (file_id,)
    )

    data = cur.fetchone()

    if not data:
        return "Invalid link", 404
    
    file_url, expiry_time, _, file_name = data

    if datetime.now() > expiry_time:
        return "Link has expired", 410

    # increase download count
    cur.execute(
        "UPDATE files SET download_count = download_count + 1 WHERE id = %s",
        (file_id,)
    )
    connection.commit()

    # fetch file from cloudinary
    r = requests.get(file_url)

    return Response(
        r.content,
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"'
        },
        content_type=r.headers.get("Content-Type")
    )

@app.route('/file_info/<file_id>')
def file_info(file_id):

    cur = connection.cursor()

    cur.execute(
        "SELECT expiry_time, download_count FROM files WHERE id = %s",
        (file_id,)
    )

    data = cur.fetchone()
    print(data)

    if not data:
        return jsonify({"error": "Invalid file ID"}), 404
    
    expiry_time, downloads = data

    remaining = expiry_time - datetime.now()

    return jsonify({
        "download_link": f"http://localhost:5000/f/{file_id}",
        "remaining_time": str(remaining),
        "expires_in_seconds": int(remaining.total_seconds()),
        "downloads": downloads
    })

def delete_expired_files():

    cur = connection.cursor()

    cur.execute(
        "DELETE FROM files WHERE expiry_time < NOW()"
    )

    connection.commit()

def schedule_cleanup():
    while True:
        delete_expired_files()
        time.sleep(60) 

threading.Thread(target=schedule_cleanup, daemon=True).start()


app.run()


