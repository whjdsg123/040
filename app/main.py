from flask import Blueprint, render_template, current_app, send_from_directory, g
import os

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    return render_template('index.html')

@main_bp.route('/search')
def search_page():
    return render_template('search.html')

@main_bp.route('/compare')
def compare_page():
    return render_template('compare.html')

@main_bp.route('/watchlist')
def watchlist_page():
    return render_template('watchlist.html')

@main_bp.route('/login')
def login_page():
    return render_template('login.html')

@main_bp.route('/register')
def register_page():
    return render_template('register.html')

@main_bp.route('/static/<path:filename>')
def serve_static(filename):
    static_folder = current_app.config.get('STATIC_FOLDER', 'static')
    if not os.path.isabs(static_folder):
        static_folder = os.path.join(current_app.root_path, '..', static_folder)
    return send_from_directory(static_folder, filename)
